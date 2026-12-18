"""Find identifying age and employment details on the original character offsets."""
import re


LABEL = (r"(?:occupation(?:[ /]+profession)?|profession|job(?: title)?|employment(?: status)?|"
         r"vocation|पेशा|व्यवसाय|पेशे|தொழில்|profesión|ocupación|profissão|ocupação|beruf|職業|职业|المهنة|পেশা|pekerjaan|پیشہ)")
AGE_LABEL = r"(?:aged?|उम्र|आयु|年龄|年齡|edad|العمر|âge|বয়স|বয়স|idade|usia|umur|عمر)"
# A title can appear before or after an age, or on a different line. Keep
# these detectors independent so masking one cannot hide the other.
AGE = re.compile(
    r"\b(?:" + AGE_LABEL + r"[ \t]*[:：=-]?[ \t]*(\d{1,3})(?=\b|岁|歲)(?:[ \t]+(?:years?|yrs?)\b|岁|歲)?"
    r"|(\d{1,3})[ \t\-‐‑–]*(?:y(?:ea)?rs?[ \t\-‐‑–]*old\b|y/?o\b|yrs?\b|वर्ष(?:ीय)?)"
    r"|(\d{1,3})/?[mf]\b(?=[ \t,;/]))", re.I)
AGE_MASK = re.compile(r"(?:<AGE>|\|{5})[ \t\-‐‑–]*(?:y(?:ea)?rs?[ \t\-‐‑–]*old\b|y/?o\b|yrs?\b)", re.I)
SUBJECT = re.compile(
    r"[ \t,;:(\-–]*(?:(?:male|female|woman|man|lady|gentleman|patient|individual|adult|"
    r"child|boy|girl|infant|who|is|was|a|an|the|age|years?|old|m|f)\b[ \t,;:\-–]*)*", re.I)
PERSON_ROLE = re.compile(
    r"\b(?:(?:he|she|patient|woman|man)[ \t]+(?:is|was)|previously)[ \t]+(?:an?|the)[ \t]+", re.I)
BEFORE_AGE = re.compile(
    r"(?:^|[.!?]\s+)(?:(?:the|an?)[ \t]+)?([^.,:;|\n\d]{2,90}?),?[ \t]*\Z", re.I | re.M)
EMPLOYMENT = re.compile(
    r"\b(?:(?:work(?:s|ing|ed)?|employed|serv(?:es|ed|ing)|retired)[ \t]+as|"
    r"(?:job|occupation|profession)[ \t]+(?:is|was))[ \t]+(?:(?:an?|the)[ \t]+)?", re.I)
RETIRED = re.compile(r"\b(?:semi[- ]?)?retired\b", re.I)
UNIQUE = re.compile(r"\b(?:only|sole|last|first|former)\b", re.I)
# This list helps classify descriptions in context. A bare mention of a
# clinician in a care plan is not by itself a patient's occupation.
JOB = re.compile(
    r"\b(?:pilot|surgeon|keeper|mayor|teacher|schoolteacher|judge|artist|driver|engineer|"
    r"farmer|musician|biologist|operator|trainer|controller|maker|principal|professor|officer|"
    r"doctor|nurse|weaver|astronaut|carpenter|minister|captain|blacksmith|conductor|"
    r"priest|postmaster|president|director|scientist|worker|warden|lawyer|accountant|"
    r"architect|athlete|dancer|singer|diver|beekeeper|librarian|mechanic|veterinarian|"
    r"tuner|restorer|glassblower|ringer|photographer|curator|watchmaker|clockmaker)\b", re.I)
# Clinical predicates, temporal terms and field boundaries end a description.
# Scan tokens once, with no open-ended wildcard across sentences or columns.
GAP = re.compile(r"[ \t]+")
WRAP = re.compile(r"\r?\n[ \t]*")
CLINICAL_CLAUSE = re.compile(
    r"[ \t]+(?:present(?:ed|ing|s)|admitted|diagnosed|treated|prescribed|taking|takes|took|"
    r"report(?:ed|s)|denies|complained|receives|received|developed|"
    r"with[ \t]+(?:(?:severe|mild|acute|chronic)[ \t]+)?(?:fever|pain|cough|chest|diabetes))\b", re.I)
# The narrative grammar is English. In particular, do not split a word
# before a combining vowel sign in an Indic script. Fields use full values.
WORD = re.compile(r"[A-Za-z]+(?:[-'’‐‑][A-Za-z]+)*")
END = set("""
with without from in at for by on after before during since who whose living residing based
aged age years old presenting presented presents attended attends arrived visited returned
reported reports reporting came comes has had having complained complains complaining
developed develops underwent received receives denies denied was is and but now today
admitted diagnosed treated seen evaluated referred brought discharged taking takes took given
continued continue started stopped prescribed suffers experiencing tested found
review follow-up history symptom symptoms fever pain cough chest diabetes hypertension no dose medication
medications drug treatment diagnosis bp pulse remains stable recovering smoker non-smoker
works worked working employed being later admission visit test appointment day time
she he they her his this that
""".split())


def description_end(text, start, *, allow_wrap=True):
    """Read an English phrase up to a clinical cue or column boundary."""
    cursor = start
    end = start
    while (word := WORD.match(text, cursor)) and word[0].casefold() not in END:
        if text[word.end():word.end()+1] in (":", "：", "="):
            break
        end = word.end()
        gap = GAP.match(text, word.end())
        if not gap:
            # OCR can wrap a title across lines. Continue only if the next
            # line supplies a job noun before the next clinical boundary.
            if allow_wrap and text[end:end+1] in ("\r", "\n"):
                wrap = WRAP.match(text, end)
                if wrap:
                    next_end = description_end(text, wrap.end(), allow_wrap=False)
                    if JOB.search(text, wrap.end(), next_end):
                        end = next_end
            break
        cursor = gap.end()
    return end


def findings(text, fields, literal, *, structured_job=False):
    """Yield (start, end, category) for local review and the outgoing scan."""
    roles = {}
    for field in fields:
        if field[1].strip():
            clause = CLINICAL_CLAUSE.search(text, field.start(1), field.end(1))
            end = clause.start() if clause else field.start(1) + len(field[1].rstrip())
            end = max(end, description_end(text, field.start(1)))
            roles[field.start(1), end] = "OCCUPATION"
    ages = list(AGE.finditer(text))

    def add(start, *, explicit=False, contextual=False):
        end = description_end(text, start)
        if end == start:
            return
        value = text[start:end]
        if value.casefold() in ("only", "sole", "last", "first", "former", "patient", "smoker"):
            return
        if contextual and not JOB.search(value) and not ages:
            return
        if explicit or JOB.search(value) or RETIRED.match(value):
            roles[start, end] = "OCCUPATION"
        else:
            roles.setdefault((start, end), "DESCRIPTOR")

    for m in EMPLOYMENT.finditer(text):
        add(m.end(), explicit=True)
    for m in RETIRED.finditer(text):
        add(m.start(), explicit=True)
    for m in UNIQUE.finditer(text):
        add(m.start(), contextual=True)
    for m in PERSON_ROLE.finditer(text):
        add(m.end(), contextual=True)

    for m in ages + list(AGE_MASK.finditer(text)):
        add(SUBJECT.match(text, m.end()).end())
        left = text[max(0, m.start()-110):m.start()]
        before = BEFORE_AGE.search(left)
        if (before and (m[0].lower().startswith("aged") or JOB.search(before[1]))
                and not re.match(r"(?:patient|man|woman|male|female|he|she)\b", before[1], re.I)):
            add(m.start()-len(left)+before.start(1))

    for age in ages:
        if roles or structured_job or int(age[age.lastindex]) >= 90:
            yield (*age.span(age.lastindex), "AGE")

    # A repeated title can occur elsewhere without an employment cue.
    repeated = set()
    for (a, b), kind in roles.items():
        yield a, b, kind
        if kind == "OCCUPATION":
            title = re.sub(r"^(?:(?:retired|former|only|sole|first|last)[ \t]+)+", "", text[a:b], flags=re.I)
            if title.casefold() not in ("retired", "unknown", "none", "other"):
                repeated.add(" ".join(title.split()))
    for title in repeated:
        for m in literal(title).finditer(text):
            if m.span() not in roles:
                yield (*m.span(), "OCCUPATION")
