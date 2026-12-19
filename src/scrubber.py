from dataclasses import dataclass
import re
from pathlib import Path
import sysconfig
import unicodedata

from . import occupations
from .surrogates import normalize, person_alias, shift_dates


class InputProblem(ValueError):
    """Public diagnostic that never contains patient data."""


@dataclass(frozen=True)
class Match:
    start: int
    end: int
    kind: str
    score: float


FIELD_START = r"(?<!\w)"
CLINICAL_TERMS = (r"(?:drug|medicine|medication|generic|brand|test|lab test|investigation|"
                  r"procedure|disease|diagnosis|analyte|vaccine|product|active ingredient)")
CLINICAL_NAME = re.compile(r"\b" + CLINICAL_TERMS + r"[ \t]+$", re.I)
CLINICAL_HEADER = re.compile(CLINICAL_TERMS + r" +name", re.I)
NATIONAL_LABEL = (r"(?:SSN|social security number|NHS (?:number|no\.?)|NHI(?: number)?|Medicare (?:number|ID)|"
                  r"health card (?:number|no\.?)|Emirates ID|Iqama(?: number)?|national ID(?: number)?|"
                  r"numéro de sécurité sociale|CPF|CNS|CURP|cédula(?: de identidad)?|DNI|NRIC|MyKad|"
                  r"رقم الهوية|رقم الإقامة|身份证号|身分證號|マイナンバー)")
# Printed UHID labels are often transcribed with a one or a lower-case L.
CHART_LABEL = (r"(?:UH[I1l]D|MRN|patient[ \t]*ID|hospital[ \t]*ID|"
               r"病历号|病歷號|住院号|患者编号|रोगी संख्या|मरीज संख्या|रोगी आईडी|"
               r"(?:número|nº|n°) de historia clínica|historia clínica|رقم الملف الطبي|رقم المريض|"
               r"numéro de dossier|n° de dossier|রোগীর নম্বর|রোগীর আইডি|número do prontuário|prontuário|"
               r"(?:nomor|no\.?) rekam medis|no\.? rm|مریض نمبر|مریض کا نمبر|فائل نمبر|"
               r"(?:IPD?|OPD?|CR|MR|hospital|medical[ \t]+record)[ \t]*(?:number|no\.?))")
VISIT_LABEL = r"(?:visit|encounter|admission|accession|lab|report|specimen|order)[ \t]+(?:id|number|no\.?)"
PHONE_LABEL = (r"(?:phone|mobile|contact|tel(?:ephone)?|मोबाइल|मोबाईल|தொலைபேசி|फोन|फ़ोन|"
               r"电话|手機|電話|手机号|teléfono|رقم الهاتف|الهاتف|téléphone|ফোন|মোবাইল|telefone|"
               r"(?:nomor )?telepon|ফোন নম্বর|فون نمبر|موبائل نمبر)"
               r"(?:[ \t]+(?:no\.?|number|नंबर|क्रमांक|எண்))?")
BIRTH_LABEL = (r"(?:DOB|D\.O\.B\.?|birth date|date of birth|जन्म तिथि|जन्मतारीख|fecha de nacimiento|date de naissance|出生日期|"
               r"تاريخ الميلاد|জন্ম তারিখ|জন্মতারিখ|data de nascimento|tanggal lahir|تاریخ پیدائش|تاریخِ پیدائش)")
ADDRESS_LABEL = (r"(?:address|residence|पता|पत्ता|முகவரி|village|taluka|ward|street|city|district|गाँव|गांव|"
                 r"dirección|domicilio|adresse|地址|住址|住所|العنوان|ঠিকানা|endereço|alamat|پتہ|پتا)")
PERSON_LABEL = (r"(?:patient(?:['’]s)?(?:[ \t]+name)?|name|नाम|(?:रोगी|मरीज|मरीज़) का नाम|"
               r"रुग्णाचे नाव|नाव|நோயாளியின் பெயர்|nombre del paciente|nome do paciente|nom du patient|"
                r"Patientenname|jina la mgonjwa|nama pasien|اسم المريض|اسم المريضة|الاسم|الإسم|患者姓名|患者氏名|姓名|"
                r"রোগীর নাম|مریض کا نام|مریضہ کا نام|nombre completo|nom et prénom|nome completo)")
RELATIVE_LABEL = (r"(?:(?:father|mother|parent|emergency contact|guardian|spouse|attendant|doctor|consultant|"
                  r"caregiver|डॉक्टर|अभिभावक)(?:['’]s)?(?:[ \t]+name)?|next of kin|पिता का नाम|पति का नाम|"
                  r"वडिलांचे नाव|தந்தையின் பெயர்|监护人姓名|nombre del tutor|اسم ولي الأمر|nom du tuteur|"
                  r"অভিভাবকের নাম|nome do responsável|nama wali|سرپرست کا نام)")
OTHER_ID_LABEL = r"(?:passport|voter id|beneficiary id|roll no)"
# Use the same labels to find a field and to stop its neighbour. A missing
# boundary can expose the name in the previous column or hide the next dose.
PRIVATE_LABEL = "(?:" + "|".join((
    NATIONAL_LABEL, CHART_LABEL, VISIT_LABEL, PHONE_LABEL, BIRTH_LABEL, ADDRESS_LABEL,
    PERSON_LABEL, RELATIVE_LABEL, occupations.LABEL, OTHER_ID_LABEL, r"(?:aadhaar|aadhar|abha|pan)(?: (?:id|number|no\.?))?",
)) + ")"
COLUMN = (r"(?:" + PRIVATE_LABEL + r"|" + occupations.AGE_LABEL + r"|gender|sex|dose|treatment|admission|rx|plan|bp|blood pressure|"
          r"药物|藥物|剂量|劑量|诊断|药名|दवा|औषध|खुराक|निदान|medicamento|dosis|diagnóstico|الدواء|الجرعة|التشخيص|"
          r"médicament|posologie|diagnostic|ওষুধ|মাত্রা|রোগ নির্ণয়|obat|dosis|diagnosis|دوا|خوراک|تشخیص|"
          r"pulse|weight|height|spo2|hr|rr|temperature|glucose|platelets?|hba1c|state|history|"
          r"clinical course|follow[ -]up|allergies|discharge plan|" + CLINICAL_TERMS + r"(?: +name)?) *[:：=#]")
WRAPPED = r"(?:(?:\r\n?|\n)[ \t]*)+(?=\S)(?!" + COLUMN + r")"
# A second, unknown label could be an empty field or the end of a name.
# Require a clearer layout instead of releasing the preceding words as prose.
UNCLEAR_COLUMN = re.compile(
    FIELD_START + PRIVATE_LABEL + r"[ \t]*[:：=#][ \t]*" + WRAPPED +
    r"(?=[^\r\n:：=|;,\t]{1,100}[:：=])(?![^\r\n:：=|;,\t]{1,99} " + COLUMN + r")", re.I)
AFTER_SEPARATOR = r"[ \t]*(?:" + WRAPPED + r")?"
SEPARATOR = r"[ \t]*[:：=]" + AFTER_SEPARATOR
FIELD_END = (r"(?=$|[\r\n;|\t]|(?:, *| +)" + COLUMN + r"|"
             r"(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\bMrs)(?<!\bSmt)(?<!\bShri)(?<!\bProf)(?<!\b[A-Z])\.[ ]+(?![ \d]))")
VALUE = SEPARATOR + r"([^\r\n;|\t]+?)" + FIELD_END
# Use a same-length search copy for identifiers only. Match offsets still index
# the exact source, including PDF glyphs, clinical minus signs and original units.
_ID_TRANSLATION = str.maketrans({
    # A PDF with a missing dash glyph may extract a middle dot instead.
    **dict.fromkeys("‐‑‒–—−﹣－·", "-"),
    **dict.fromkeys("\u00a0\u2007\u2009\u202f\u3000", " "),
    "／": "/", "＃": "#", "＋": "+", "［": "[", "（": "(", "］": "]", "）": ")",
})


def identifier_text(text):
    return text.translate(_ID_TRANSLATION)


ID_PREFIX = r"[\u200e\u200f\u061c\u200b]*(?:[#\[(][ \t]*)?"
# Python's \w excludes combining marks, including vowel signs and viramas.
ID_WORD = r"\w[\w\u0300-\u036f\u064b-\u065f\u0900-\u094f\u0951-\u0963\u0981-\u09e3\u0b82-\u0bcd]*"
ID_TOKEN = (ID_WORD + r"(?:(?:[./#\u200b\u00ad\u200e\u200f-]" + ID_WORD +
            r")|(?:(?: {1,4}[-/#] {0,4}|[-/#] {1,4})(?=\d)" + ID_WORD + r"))*")
CHART = (r"\b(?P<label>" + CHART_LABEL + r")"
         r"(?:[ \t]+(?:number|no\.?))?(?:[ \t]*[:：#=-]" + AFTER_SEPARATOR +
         r"|[ \t]+)" + ID_PREFIX + r"((?!(?:no|number)\b)" + ID_TOKEN + r")")
ID_CONTINUATION = re.compile(r" +((?=\d|[A-Z]{1,4}\d{2,})" + ID_TOKEN + r")")
# Mask a damaged suffix in typed input. OCR still requires a fully legible token.
ID_SUFFIX = re.compile(r"[^\w\s.,;|)\]。،؛]+" + ID_TOKEN)
OCR_CHART = re.compile(r"\b" + CHART_LABEL + r"(?:[ \t]+(?:number|no\.?))?[ \t]*[:：#=]"
                       + AFTER_SEPARATOR + r"([^\s|,;]*)", re.I)
VISIT = re.compile(r"\b" + VISIT_LABEL + SEPARATOR + ID_PREFIX + "(" + ID_TOKEN + ")", re.I)
NATIONAL = re.compile(FIELD_START + NATIONAL_LABEL + r"[ \t]*[:：=#]" + AFTER_SEPARATOR +
                      r"([^\r\n,;|\t]+?)(?=,|" + FIELD_END + r")", re.I | re.M)
PATTERNS = [
    ("ABHA", r"(?<!\d)\d{2}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)", .95),
    ("AADHAAR", r"(?<!\d)(?:\d{4}|x{4})[ -]?(?:\d{4}|x{4})[ -]?\d{4}(?!\d)", .95),
    ("PHONE", r"(?<!\d)(?:(?:\+?91|0)[ -]?)?(?:[6-9]\d{4}[ -]?\d{5}|[6-9]\d{2}[ -]\d{3}[ -]\d{4})(?!\d)", .9),
    ("PHONE", r"(?<!\w)\+[1-9](?:[ \t().-]{0,3}\d){7,14}(?!\d)", .9),
    ("PHONE", r"(?<!\d)\([2-9]\d{2}\)[ \t]?\d{3}[ .-]?\d{4}(?!\d)", .9),
    ("PHONE", PHONE_LABEL + SEPARATOR + r"([+()\d][()\d .-]{5,}\d(?:[ \t]*(?:ext(?:ension)?\.?|x)[ :]*\d{1,8})?)", .9),
    ("PRIVATE", r"(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])", .9),
    ("PAN", r"\b[A-Z]{5}\d{4}[A-Z]\b", .98),
    ("CONTACT", r"(?<![\w.+-])[\w.+-]+@[\w.-]+", .95),
    ("URL", r"https?://[^\s<>]+", .95),
    ("UHID", CHART, .98),
    ("DATE", r"(?<!\d)(?:\d{4}[-./](?:\d{1,2}|Jan\w*|Feb\w*|Mar\w*|Apr\w*|May|Jun\w*|Jul\w*|Aug\w*|Sep\w*|Oct\w*|Nov\w*|Dec\w*)[-./]\d{1,2}|\d{1,2}[-./]\d{1,2}[-./](?:\d{4}|\d{2})|"
             r"\d{1,2}(?:st|nd|rd|th)?[- ./]+(?:Jan\w*|Feb\w*|Mar\w*|Apr\w*|May|Jun\w*|Jul\w*|Aug\w*|Sep\w*|Oct\w*|Nov\w*|Dec\w*)[., /-]+\d{2,4})(?!\d)", .9),
    ("DATE", r"\b" + BIRTH_LABEL + VALUE, .95),
    ("DATE", r"\b(?:Jan\w*|Feb\w*|Mar\w*|Apr\w*|May|Jun\w*|Jul\w*|Aug\w*|Sep\w*|Oct\w*|Nov\w*|Dec\w*)[ \t]+\d{1,2}(?:st|nd|rd|th)?,?[ \t]+\d{4}\b", .9),
    ("ADDRESS", r"\b" + ADDRESS_LABEL + VALUE, .95),
    ("PRIVATE", FIELD_START + OTHER_ID_LABEL + VALUE, .95),
    ("PIN", r"(?<!\d)[1-9]\d{5}(?!\d)", .55),
]
PATTERNS = [(k, re.compile(p, re.I | re.M), s) for k, p, s in PATTERNS]
CALENDAR_DATES = tuple(p for k, p, _ in PATTERNS if k == "DATE")
# Named fields such as these occur in both printed forms and OCR text.
# Only the patient field supplies a UHID-based identity for pseudonymization.
FIELD_NAME = re.compile(FIELD_START + PERSON_LABEL + VALUE, re.I | re.M)
RELATIVE_NAME = re.compile(
    FIELD_START + r"(?:" + RELATIVE_LABEL + SEPARATOR +
    r"|[sdw]/o(?:" + SEPARATOR + r"|[ \t]+))([^\r\n;|\t]+?)" + FIELD_END, re.I | re.M)
PATIENT_STATEMENT = re.compile(
    r"patient\s*[:：=]\s*(?:stable|unstable|reports?|denies|complains|presented|admitted|"
    r"discharged|received|continued|has|is|was|afebrile|alert|improving|recovering)\b", re.I)

TITLE = re.compile(r"\b(?:Mr|Mrs|Ms|Shri|Smt|Dr)\.?[ \t]+([A-Z][a-zA-Z'-]*(?:[ \t]+[A-Z][a-zA-Z'-]*){0,3})")
POSSIBLE_NAME = re.compile(r"(?<!\w)[A-Z][a-z]{1,30}(?: +[A-Z][a-z]{1,30}){1,3}\b")
# These are review cues. They are deliberately narrower than a general
# language model. A reviewer must still compare every source and output.
UPPER_NAME = re.compile(r"(?<!\w)[A-Z]{2,}(?:[ \t]+[A-Z]{2,}){1,3}\b")
LOWER_NAME = re.compile(
    r"(?:(?<=^)|(?<=[.!?]\x20)|(?<=patient )|(?<=Patient )|(?<=Mr\. )|(?<=Ms\. )|(?<=Dr\. ))"
    r"[a-z]{2,}(?:[ \t]+[a-z]{2,}){1,2}?"
    r"(?=[ \t]*(?:$|,|(?:presented|attended|arrived|visited|returned|reported|was|is|"
    r"admitted|came|complained|underwent|received|aged|has|denies|had|developed|"
    r"continues|followed|went|lives|spoke|called|takes|requires|suffers|discharged)\b))", re.M)
DEVANAGARI_NAME = re.compile(r"(?:(?<=^)|(?<=[.।!?] )|(?<=मरीज )|(?<=रोगी ))[\u0900-\u0963]{2,}[ \t]+[\u0900-\u0963]{2,}", re.M)
OCCUPATION_FIELD = re.compile(
    FIELD_START + occupations.LABEL + r"[ \t]*[:：=\-–—]" + AFTER_SEPARATOR +
    r"([^\r\n;|\t]+?)" + FIELD_END, re.I | re.M)
HEADINGS = {"patient name", "patient id", "date of birth", "birth date", "father name", "mother name",
            "spouse name", "guardian name", "adverse reactions", "clinical course", "discharge plan",
            "review date", "blood pressure", "heart rate", "chief complaints", "medical history",
            "discharge summary", "follow up", "follow-up", "family history", "past medical history",
            "nursing note", "transfer note", "opd record", "adr report",
            "discharge date", "admission date", "date of discharge", "date of admission",
            "hospital no", "hospital number", "medical record number", "medical record no",
            "emergency contact", "emergency contact name", "parent name", "doctor name", "consultant name"}


def possible_names(text):
    for pattern in (POSSIBLE_NAME, UPPER_NAME, LOWER_NAME, DEVANAGARI_NAME):
        for m in pattern.finditer(text):
            if ((m[0].casefold() in HEADINGS or CLINICAL_HEADER.fullmatch(m[0])
                 or re.fullmatch(COLUMN, m[0] + ":", re.I))
                    and re.match(r"\.?[ \t]*(?:[:：=]|\r?\n|$)", text[m.end():m.end()+32])):
                continue
            if pattern is LOWER_NAME and m[0].split()[0] in ("the", "no", "a", "an", "this"):
                continue
            if pattern is DEVANAGARI_NAME and re.match(COLUMN, text[m.start():m.end()+50], re.I):
                continue
            yield m


CATEGORIES = {"LOCATION", "PERSON", "ORGANIZATION"}
NAME_LABELS = {"patient", "name", "mr", "mrs", "ms", "dr", "miss", "नाम", "नाव", "பெயர்",
               "nombre", "nome", "nom", "paciente", "jina", "mgonjwa", "nama", "pasien", "اسم", "المريض"}
DEFAULT_BLOCKLIST = Path(__file__).resolve().parents[1] / "custom_hospital_blocklist.txt"

if not DEFAULT_BLOCKLIST.is_file():
    DEFAULT_BLOCKLIST = Path(sysconfig.get_path("data")) / "share/india-hospital-deid/custom_hospital_blocklist.txt"


def check_ocr_charts(text):
    """A partial match on a damaged first token could leave a chart suffix exposed."""
    for field in OCR_CHART.finditer(identifier_text(text)):
        token = field[1].removesuffix(".")
        closing = {"[": "]", "(": ")"}.get(token[:1])
        complete = field[0].removesuffix(".")
        if closing and token.endswith(closing):
            complete = complete[:-1]
        if (closing and not token.endswith(closing)) or not re.fullmatch(CHART, complete, re.I):
            raise InputProblem("Unreadable chart number. Verify the scanned page and import corrected text locally.")


def spellings(value):
    # Match directly on the source so the offsets still address the original
    # PDF glyphs and browser text. Compatibility folding can change a dose.
    variants = {value, unicodedata.normalize("NFC", value), unicodedata.normalize("NFD", value)}
    return "(?:" + "|".join(re.escape(v) for v in sorted(variants, key=lambda v: (-len(v), v))) + ")"


def literal(value):
    # Han, kana and Thai names often touch neighboring words in a sentence.
    if re.fullmatch(r"[\u3040-\u30ff\u3400-\u9fff\u0e00-\u0e7f]{2,}", value):
        return re.compile(spellings(value))
    return re.compile(r"(?<!\w)" + spellings(value) + r"(?!\w)", re.I)


def identifier_literal(value):
    """Allow layout changes in a known alphanumeric chart number."""
    value = identifier_text(value)
    if len(value) < 4 or not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        return literal(value)
    parts = re.split(r"( *[-/#] *| +)", value)
    if len(parts) == 1 or not all(parts[::2]):
        return literal(value)
    pattern = spellings(parts[0])
    for separator, part in zip(parts[1::2], parts[2::2]):
        symbol = separator.strip()
        pattern += r"(?: +| *- *)" if symbol in ("", "-") else " *" + re.escape(symbol) + " *"
        pattern += spellings(part)
    return re.compile(r"(?<!\w)" + pattern + r"(?!\w)", re.I)


def name_parts(value):
    # Single initials and form labels are too ambiguous on their own.
    parts = set()
    for token in re.split(r"[\s,]+", value):
        word = token.strip(".")
        if len(word) < 2 or word.casefold() in NAME_LABELS:
            continue
        if all(c.isalpha() or unicodedata.category(c).startswith("M") for c in word):
            parts.add(word)
    return parts


def matching_terms(text, terms):
    """Keep only the structured values actually repeated in the narrative."""
    found = set()
    search = identifier_text(text)
    for kind, value in {tuple(pair) for pair in terms}:
        value = value.strip()
        if not value:
            continue
        digits = re.sub(r"\D", "", value) if kind == "PHONE" else ""
        if 7 <= len(digits) <= 15:
            pattern = re.compile(r"(?<!\d)\+?" + r"[ \t().-]{0,3}".join(digits) + r"(?!\d)")
        elif kind == "UHID":
            pattern = identifier_literal(value)
        else:
            pattern = literal(identifier_text(value) if kind == "PHONE" else value)
        haystack = search if kind in ("PHONE", "UHID") else text
        for m in pattern.finditer(haystack):
            found.add((kind, text[m.start():m.end()]))
    return sorted(found)


def scrub_record(scrubber, row, *, manual_terms=(), **options):
    identity = [row.get(k, "") for k in ("patient_id", "patient_name")]
    if not all(isinstance(value, str) for value in identity):
        raise InputProblem("Patient identity columns must contain text.")
    return scrubber.scrub(row["text"], *identity, manual_terms=manual_terms,
                          source_terms=row.get("source_terms", ()), **options)


def manual_spans(text, terms):
    # A lookahead also finds overlapping literal occurrences in the same word.
    for term in set(terms):
        pattern = re.compile("(?=(" + spellings(term) + "))", re.I)
        for match in pattern.finditer(text):
            yield match.span(1)


def load_blocklist(path):
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def local_analyzer(model, places):
    # Pre-load the installed spaCy package. Presidio's default loader can download
    # missing models, so use an engine whose load method always stays local.
    import spacy
    from presidio_analyzer import AnalyzerEngine, PatternRecognizer, RecognizerRegistry
    from presidio_analyzer.nlp_engine import SpacyNlpEngine
    from presidio_analyzer.predefined_recognizers import SpacyRecognizer

    class LocalEngine(SpacyNlpEngine):
        def load(self):
            try:
                self.nlp = {"en": spacy.load(model)}
            except OSError:
                raise InputProblem("Install the requested spaCy model locally before running the batch.") from None

    registry = RecognizerRegistry(recognizers=[SpacyRecognizer()])
    if places:
        registry.add_recognizer(PatternRecognizer(supported_entity="LOCATION", deny_list=places))
    return AnalyzerEngine(nlp_engine=LocalEngine(), registry=registry)


CLINICAL_UNIT = re.compile(
    r"^(?:[.,]\d+)?\s*(?:mg|g|kg|mcg|[µμ]g|ml|mmol|units?|iu|days?|weeks?|"
    r"months?|years?|hours?|mg/dl|cells?|bpm|mmhg|ملغ|مليغرام|मिलीग्राम|मिलिग्रॅम|মিলিগ্রাম|ملی گرام)\b|^%|^\s*毫克", re.I)
CLINICAL_NUMBER = re.compile(r"\d+(?:[.,/]\d+)?")
PHONE_SUFFIX = re.compile(r"[ \t]+(\d+(?:\.\d+)?)$")


def adjacent_measurement(search, start):
    # Read the number independently of identifier punctuation, even for
    # compact doses (500mg) or a slash outside the phone match (120/80).
    number = CLINICAL_NUMBER.match(search, start)
    if number and CLINICAL_UNIT.match(search[number.end():number.end()+32]):
        return number


def ambiguous(text, hit):
    """Only allow a clinical exception at a plausible clinical collision."""
    left = text[max(0, hit.start-48):hit.start]
    right = text[hit.end:hit.end+32]
    value = text[hit.start:hit.end]
    if hit.kind in ("AGE", "DESCRIPTOR", "OCCUPATION"):
        return True
    if hit.kind == "PIN":
        return not re.search(r"\b(?:pin(?: code)?|postal(?: code)?|zip)[ :#=-]*$", left, re.I)
    if hit.kind == "PHONE" and hit.score == .5:
        return True
    if hit.kind in ("UHID", "ADDRESS") and CLINICAL_NUMBER.fullmatch(value):
        return bool(CLINICAL_UNIT.match(right)
                    or re.search(r"\b(?:platelets?|glucose|pulse|dose|wbc|count|hba1c|hr|bp|剂量|劑量|खुराक|"
                                 r"dosis|الجرعة|posologie|মাত্রা|خوراک)[ :：=]*$", left, re.I))
    if hit.kind == "PERSON" and hit.score == .5:
        return True
    if hit.kind == "PERSON" and re.search(r"^(?:['’]s)?\s+(?:disease|syndrome|score)\b", right, re.I):
        return True
    if hit.kind == "PERSON" and hit.score <= .65:
        return value.casefold() in {"pain", "rose", "may", "stable", "blood", "heart"}
    return False


def chart_span(match, search, collisions):
    """Include grouped digits, but require review of an adjacent dose or interval."""
    start, end = match.span(match.lastindex)
    while True:
        while suffix := ID_SUFFIX.match(search, end):
            end = suffix.end()
        group = ID_CONTINUATION.match(search, end)
        # Calendar dates need their own match for consistent date shifting.
        if not group or any(pattern.match(search, group.start(1)) for pattern in CALENDAR_DATES):
            break
        if number := adjacent_measurement(search, group.start(1)):
            collisions.append(Match(*number.span(), "UHID", .99))
            break
        end = group.end()
    return start, end


class Scrubber:
    def __init__(self, places=(), key=None, surrogate=False, shift=False, analyzer=None):
        if (surrogate or shift) and (not key or len(key) < 32):
            raise InputProblem("Supply a private key of at least 32 bytes.")
        self.places = [literal(x) for x in places]
        self.key, self.surrogate, self.shift, self.analyzer = key, surrogate, shift, analyzer

    def scrub(self, text, patient_id="", patient_name="", *, manual_terms=(), source_terms=(),
              decisions=None, questions=None, exempt=None):
        if not isinstance(text, str) or any(unicodedata.category(c) == "Cs" for c in text):
            raise InputProblem("Invalid clinical text encoding.")
        if UNCLEAR_COLUMN.search(text):
            raise InputProblem("Unclear column after a wrapped field. Put each labelled value on its own line.")
        # "name" inside a relative's or clinician's label isn't a patient
        # identity and must never receive the patient's longitudinal alias.
        relatives_found = [m for m in RELATIVE_NAME.finditer(text) if m[1].strip()]
        related = {m.span(1) for m in relatives_found}
        names, matches = set(), []
        for field in FIELD_NAME.finditer(text):
            if not field[1].strip() or field.span(1) in related:
                continue
            if field[0][:4].lower() == "name" and CLINICAL_NAME.search(text[max(0, field.start()-40):field.start()]):
                continue
            statement = PATIENT_STATEMENT.match(field[0])
            if statement:
                # A decision about "stable" must never exempt the rest of
                # the sentence from masking, even if the text is one field.
                matches.append(Match(field.start(1), field.start() + statement.end(), "PERSON", .5))
                continue
            names.add(field[1].strip())
            matches.append(Match(*field.span(1), "PERSON", .99))
        if patient_name:
            names.add(patient_name)
        relatives = {m[1].strip() for m in relatives_found}
        matches.extend(Match(*field.span(1), "PERSON", .99) for field in relatives_found)
        charts, ids, collisions = {}, set(), []
        search = identifier_text(text)
        for kind, pattern, score in PATTERNS:
            for match in pattern.finditer(search if kind in {"UHID", "PHONE", "ABHA", "AADHAAR"} else text):
                start, end = match.span(match.lastindex or 0)
                if kind == "UHID":
                    start, end = chart_span(match, search, collisions)
                    ids.add(search[start:end])
                    label = re.sub(r"[\s.]", "", match["label"].casefold())
                    if label in ("uh1d", "uhld"):
                        label = "uhid"
                    if label in ("mrno", "mrnumber", "medicalrecordnumber", "medicalrecordno"):
                        label = "mrn"
                    if label in ("hospitalno", "hospitalnumber"):
                        label = "hospitalid"
                    # Multiple visit numbers may occur in one chart. Repeated patient
                    # ID fields in any language must still identify one patient.
                    if not re.fullmatch(r"(?:ipd?|opd?|cr)(?:no|number)", label):
                        value = normalize(search[start:end])
                        if charts.setdefault(label, value) != value:
                            raise InputProblem("Conflicting patient IDs. Split records by patient before importing.")
                elif kind == "PHONE":
                    # An adjacent dose may be swallowed by a permissive phone pattern.
                    # Never offer a clinical exception for the phone prefix itself.
                    suffix = PHONE_SUFFIX.search(search, start, end)
                    if suffix and sum(c.isdigit() for c in search[start:suffix.start()]) >= 7:
                        if number := adjacent_measurement(search, suffix.start(1)):
                            collisions.append(Match(*number.span(), "PHONE", .5))
                            end = suffix.start()
                matches.append(Match(start, end, kind, score))
        visits = set()
        for visit in VISIT.finditer(search):
            start, end = chart_span(visit, search, collisions)
            visits.add(search[start:end])
        # A potential dose is not an identity key and must never seed an alias.
        matches.extend(collisions)
        # If the reviewer masks one occurrence, a repeated dose still needs its
        # own decision. Do not silently exempt another occurrence of the number.
        for kind, value in {(m.kind, search[m.start:m.end]) for m in collisions}:
            for repeated in re.finditer(r"(?<!\w)" + re.escape(value), search):
                if CLINICAL_UNIT.match(search[repeated.end():repeated.end()+32]):
                    matches.append(Match(*repeated.span(), kind, .5))
        national_ids = set()
        for field in NATIONAL.finditer(text):
            if field[1].strip():
                national_ids.add(field[1].strip())
                matches.append(Match(*field.span(1), "PRIVATE", .99))
        if patient_id:
            ids.add(identifier_text(patient_id))
        if len({normalize(i) for i in ids}) > 1 and (self.shift or self.surrogate):
            raise InputProblem("Conflicting patient IDs in one record.")
        patient_id = identifier_text(patient_id) or next(iter(sorted(ids)), "")
        documented = {normalize(n) for n in names}
        canonical_name = patient_name or (next(iter(names)) if len(names) == 1 else "")
        partial_names = set()
        for kind, value in source_terms:
            if kind == "PERSON":
                names.add(value)
            elif kind == "PERSON_PART":
                partial_names.add(value)
            else:
                # Additional chart numbers are masks, never longitudinal keys.
                shadow = kind in ("UHID", "PHONE")
                pattern = identifier_literal(value) if kind == "UHID" else literal(
                    identifier_text(value) if shadow else value)
                matches.extend(Match(*m.span(), kind, .99) for m in pattern.finditer(search if shadow else text))
        partial_names.update(part for name in names for part in name_parts(name))
        parts = partial_names | {part for name in relatives for part in name_parts(name)}
        for kind, patterns, score in [
            ("PERSON", [literal(n) for n in names | relatives if n], .99),
            ("PERSON", [literal(n) for n in parts], .6),
            # A repeated number can instead be a dose. Treat it like other
            # secondary hospital identifiers so each such collision is reviewed.
            ("UHID", [identifier_literal(i) for i in ids | visits if i], .99),
            ("UHID", [literal(i) for i in national_ids if i.isdigit()], .95),
            ("PRIVATE", [literal(i) for i in national_ids if not i.isdigit()], .95),
            ("LOCATION", self.places, .9),
        ]:
            for pattern in patterns:
                matches.extend(Match(*m.span(), kind, score) for m in pattern.finditer(
                    search if kind == "UHID" else text))
        matches.extend(Match(start, end, "PRIVATE", 1.0) for start, end in manual_spans(text, manual_terms))
        matches.extend(Match(*m.span(1), "PERSON", .6) for m in TITLE.finditer(text))
        fields = OCCUPATION_FIELD.finditer(text)
        for start, end, kind in occupations.findings(
                text, fields, literal, structured_job=any(m.kind == "OCCUPATION" for m in matches)):
            matches.append(Match(start, end, kind, .65 if kind == "OCCUPATION" else .5))
        if self.analyzer:
            matches.extend(Match(m.start, m.end, m.entity_type, m.score) for m in
                           self.analyzer.analyze(text=text, entities=sorted(CATEGORIES), language="en"))
        if questions is not None:
            # Never extend a definite identifier into a clinical exception.
            # A second check independently catches residual capitalized names.
            definite = iter(sorted(matches, key=lambda hit: hit.start))
            hit = next(definite, None)
            for m in sorted(possible_names(text), key=lambda m: (m.start(), -m.end())):
                while hit and hit.end <= m.start():
                    hit = next(definite, None)
                if not hit or m.end() <= hit.start:
                    matches.append(Match(*m.span(), "PERSON", .5))
        # Union overlapping detections. Dropping a partially overlapping span
        # could expose the uncovered suffix of an identifier.
        merged = []
        for m in sorted(matches, key=lambda x: (x.start, -x.end, -x.score)):
            if merged and m.start < merged[-1].end:
                prev = merged[-1]
                if prev.kind == "DESCRIPTOR" and m.kind != "DESCRIPTOR":
                    # A broad description must never turn a nested identifier
                    # into a clinical exception.
                    kind = "OCCUPATION" if m.kind == "OCCUPATION" else "PRIVATE"
                    merged[-1] = Match(prev.start, max(prev.end, m.end), kind, m.score)
                elif m.end > prev.end:
                    merged[-1] = Match(prev.start, m.end, "PRIVATE", min(prev.score, m.score))
            else:
                merged.append(m)
        known = {unicodedata.normalize("NFC", normalize(n)) for n in names | partial_names}
        date_identity = patient_id or (next(iter(documented)) if len(documented) == 1 else "")
        decisions = {} if decisions is None else decisions
        if not isinstance(decisions, dict) or any(v not in ("clinical", "mask") for v in decisions.values()):
            raise InputProblem("Choose mask or confirm a clinical value for each flagged occurrence.")
        pending = set(decisions)
        chunks, applied = [], []
        end = 0
        offset = 0
        for m in merged:
            original = text[m.start:m.end]
            if ambiguous(text, m):
                code = f"{m.start}-{m.end}"
                pending.discard(code)
                choice = decisions.get(code)
                if questions is not None:
                    questions.append(dict(id=code, kind=m.kind, decision=choice, value=original,
                                          before=text[max(0, m.start-45):m.start], after=text[m.end:m.end+45]))
                if choice == "clinical" and m.kind == "OCCUPATION":
                    raise InputProblem("Mask the occupation separately or leave the record blocked.")
                if choice == "clinical":
                    if exempt is not None:
                        exempt.append([m.start + offset, m.end + offset])
                    continue
            replacement = f"<{m.kind}>"
            if m.kind == "PERSON" and self.surrogate:
                if unicodedata.normalize("NFC", normalize(original)) in known:
                    replacement = person_alias(self.key, canonical_name or original, patient_id)
                else:
                    replacement = person_alias(self.key, original)
            elif m.kind == "DATE" and self.shift:
                replacement = shift_dates(self.key, date_identity, original)
            if exempt is not None and replacement != f"<{m.kind}>":
                exempt.append([m.start + offset, m.start + offset + len(replacement)])
            applied.append(m)
            offset += len(replacement) - len(original)
            chunks.extend([text[end:m.start], replacement])
            end = m.end
        chunks.append(text[end:])
        if pending:
            raise InputProblem("The source changed. Resolve the current findings again.")
        return "".join(chunks), applied
