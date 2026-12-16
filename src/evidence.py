"""Exact evidence from reviewed notes for research tables and supervised extraction."""
import csv
import io
import re
import unicodedata

from .scrubber import InputProblem

CLINICAL = {
    "symptoms": "Symptoms",
    "diagnoses": "Diagnoses",
    "medications": "Medications",
    "investigations": "Investigations",
    "follow_up": "Follow-up",
}
PHARMA = {
    "medications": "Medication exposure",
    "regimens": "Dose, route and schedule",
    "indications": "Indications",
    "reported_events": "Reported events and tolerability",
    "treatment_changes": "Treatment changes and adherence",
    "outcomes": "Documented outcomes",
}
PROFILES = {"clinical": CLINICAL, "pharma": PHARMA}
TASKS = {"clinical": "clinical", "medications": "pharma", "pharma": "pharma"}

# These are retrieval cues for human review. A shared sentence can be proposed
# for several fields. Never turn co-occurrence into a drug–event relationship.
CUES = {
    "symptoms": r"symptoms?|complaints?|presented with|reports?|denies|fever|cough|fatigue|pain|nausea",
    "diagnoses": r"diagnos(?:is|es|ed)|assessment|history of|impression",
    "investigations": r"investigations?|tests?|labs?|blood count|ultrasound|scan|x-ray|ecg|hba1c",
    "follow_up": r"follow[ -]?up|return in|reassessment|review in|outpatient review",
    "medications": (r"medications?|medicines?|drugs?|(?:generic|brand) name|prescri(?:ption|bed)|administered|tablets?|capsules?|"
                    r"paracetamol|acetaminophen|ibuprofen|metformin|insulin|amlodipine|aspirin|amoxicillin|"
                    r"atorvastatin|salbutamol|losartan|omeprazole"),
    "regimens": (r"dos(?:e|es|age|ing)|regimen|orally|intravenous(?:ly)?|subcutaneous(?:ly)?|"
                 r"twice daily|once daily|every \d+ hours?|oral (?:tablet|capsule|solution)s?"),
    "indications": r"indications?|treatment of|to treat|prophylaxis|for management of",
    "reported_events": (r"adverse (?:events?|effects?|reactions?)|side[ -]effects?|reactions?|tolerat\w*|"
                        r"intoleran\w*|allerg\w*|rash|nausea|vomiting|dizziness|hypoglyc\w*"),
    "treatment_changes": (r"started|initiated|stopped|discontinued|switched|withheld|restarted|resumed|"
                          r"missed doses?|adherence|dose (?:was )?(?:increased|reduced|changed)"),
    "outcomes": r"outcomes?|response|responded|improved|resolved|recovered|worsened|unchanged|no improvement|persisted",
}
CUES = {key: re.compile(r"\b(?:" + pattern + r")\b", re.I) for key, pattern in CUES.items()}
DOSE = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:mg|mcg|µg|μg|g|iu|units?)\b(?!\s*/\s*(?:dl|l)\b)", re.I)
FOR_INDICATION = re.compile(
    r"\bfor\s+(?!(?:\d|(?:one|two|three|four|five|six|seven|eight|nine|ten|several|a few|"
    r"(?:a|an|the next)\s+(?:day|hour|week|month|year)|review|follow|up to|the past)\b))[a-z]", re.I
)


def profile_for(task):
    if not isinstance(task, str) or task not in TASKS:
        raise InputProblem("Choose a supported evidence task.")
    return TASKS[task]


def fields(profile):
    if not isinstance(profile, str) or profile not in PROFILES:
        raise InputProblem("Choose a supported extraction profile.")
    return PROFILES[profile]


BOUNDARY = re.compile(r"(?<=[.!?।。！？])(?:[ \t]+|\r?\n+)|\r?\n+")
ABBREVIATION = re.compile(r"(?:\b(?:dr|mr|mrs|ms|prof|vs|e\.g|i\.e|tab|cap|inj|no|approx)|\b[A-Z])\.$", re.I)
FIELD = re.compile(r"^[^\n:：]{1,50}[:：]\s*\S")
NEXT_SECTION = re.compile(r"^(?:follow[ -]?up|discharge plan|clinical course|assessment|review in)\b", re.I)
CONTINUATION = re.compile(r"^(?:however|but|although|except|unclear whether|causality|relationship to)\b", re.I)
UNFINISHED = re.compile(r"\b(?:no|not|without|denies|denied|negative for|no evidence of|history of|"
                        r"no signs of|uncertain whether|cannot exclude|absence of)\s*[:：]?$", re.I)


def passages(note):
    """Partition into verbatim units. Treat ordinary line wraps as whitespace."""
    start = 0
    for gap in BOUNDARY.finditer(note):
        left = note[start:gap.start()].strip()
        right = note[gap.end():gap.end()+100].lstrip()
        if not left or not right or CONTINUATION.match(right) or UNFINISHED.search(left):
            continue
        if left.endswith((".", "?", "!", "।", "。", "！", "？")):
            if ABBREVIATION.search(left):
                continue
        elif (left.endswith((":", "：")) or
              not (FIELD.match(right) or (FIELD.match(left) and (left.endswith(">") or NEXT_SECTION.match(right)))
                   or gap[0].count("\n") > 1 or right.startswith(("- ", "• ")))):
            continue
        yield left
        start = gap.end()
    remaining = note[start:].strip()
    if remaining:
        yield remaining


def suggest(note, profile):
    """Return complete passages so reviewers see uncertainty and negation."""
    result = {key: [] for key in fields(profile)}
    for quote in passages(note):
        if not quote or len(quote) > 1000:
            continue
        matches = {key for key in result if CUES[key].search(quote)}
        if DOSE.search(quote):
            matches.update(("medications", "regimens"))
        if "medications" in matches and re.search(r"\boral\b(?!\s+fluids?\b)", quote, re.I):
            matches.add("regimens")
        if "medications" in matches and FOR_INDICATION.search(quote):
            matches.add("indications")
        for key in result:
            if key in matches and quote not in result[key] and len(result[key]) < 100:
                result[key].append(quote)
    return result


def validate(facts, note, profile):
    schema = fields(profile)
    if not isinstance(facts, dict) or set(facts) != set(schema):
        raise InputProblem("The response must contain exactly the fields for this extraction task.")
    allowed = set(passages(note))
    for values in facts.values():
        if not isinstance(values, list) or len(values) > 100 or any(
            not isinstance(v, str) or v not in allowed for v in values
        ):
            raise InputProblem("Use complete sentences or field lines from the reviewed note, including their context.")
    return {key: list(dict.fromkeys(facts[key])) for key in schema}


def research_csv(record, facts):
    # CSV quoting alone does not prevent spreadsheet formula interpretation.
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    for key in PHARMA:
        for quote in facts[key]:
            if unicodedata.normalize("NFKC", quote).lstrip().startswith(("=", "+", "-", "@")):
                quote = "'" + quote
            writer.writerow((record, key, quote))
    return stream.getvalue()


CSV_HEADER = "record,field,evidence\r\n"
