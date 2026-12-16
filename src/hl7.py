"""Read UTF-8 HL7 v2 narrative exports from disk. No listener or acknowledgments."""
import re

from .hims import MAX_BYTES, clinical_row
from .scrubber import InputProblem

ESCAPES = {
    "F": "|", "S": "^", "R": "~", "T": "&", "E": "\\",
    "H": "", "N": "", ".br": "\n", ".sp": "\n", "X0D": "\n",
    "X0A": "\n", "X0D0A": "\n", "X09": "\t",
}


def unescape(value):
    parts = value.split("\\")
    if len(parts) % 2 == 0:
        raise InputProblem("Incomplete escape sequence in the HL7 export.")
    for i in range(1, len(parts), 2):
        if parts[i] not in ESCAPES:
            raise InputProblem("Unsupported HL7 escape sequence. Export the report as UTF-8 plain text.")
        parts[i] = ESCAPES[parts[i]]
    return "".join(parts)


def field(segment, index):
    return segment[index] if index < len(segment) else ""


def repetitions(segment, index):
    for value in field(segment, index).split("~"):
        if value and value != '""':
            yield [unescape(part).strip() for part in value.split("^")]


def demographics(pid):
    # Only a single unambiguous MRN or patient ID is a longitudinal key.
    identifiers = list(repetitions(pid, 3))
    mrns = {item[0] for item in identifiers if item[0] and field(item, 4) == "MR"}
    ids = {item[0] for item in identifiers if item[0]}
    if not ids:
        raise InputProblem("Each HL7 message needs a patient identifier in PID-3.")
    keys = mrns or ids
    patient_id = next(iter(keys)) if len(keys) == 1 else ""
    terms = {("UHID", identifier) for identifier in ids}
    for index in (2, 4, 18, 19):
        terms.update(("PRIVATE", item[0]) for item in repetitions(pid, index))
    birth = field(pid, 7)[:8]
    if birth.isdigit() and len(birth) == 8:
        terms.add(("PRIVATE", birth))
    name = ""
    for item in repetitions(pid, 5):
        family = item[0].split("&")[0]
        given = " ".join(v for v in item[1:3] if v)
        full = " ".join(filter(None, (given, family)))
        if full and (not name or field(item, 6) == "L"):
            name = full
        terms.add(("PERSON", full))
        terms.add(("PERSON", " ".join(filter(None, (family, given)))))
    for item in repetitions(pid, 11):
        terms.update(("ADDRESS", word) for word in item[:5] if len(word) >= 3)
    for index in (13, 14):
        for item in repetitions(pid, index):
            terms.add(("PHONE", item[0]))
            terms.add(("CONTACT", field(item, 3)))
            terms.add(("PHONE", "".join(item[4:7])))
            terms.add(("PHONE", field(item, 11)))
    return name, patient_id, terms


def message_row(segments):
    header = segments[0]
    # MSH-1 is the field separator itself, so subsequent indexes are offset.
    if field(header, 1) != "^~\\&" or not field(header, 11).startswith("2."):
        raise InputProblem("Use a standard pipe-delimited HL7 v2 export.")
    if field(header, 8).split("^")[:2] not in (["ORU", "R01"], ["MDM", "T02"]):
        raise InputProblem("Choose an ORU R01 or MDM T02 clinical text message.")
    if field(header, 17).upper() not in ("", "ASCII", "UNICODE UTF-8", "UTF-8"):
        raise InputProblem("Export HL7 messages using UTF-8.")
    identity = None
    paragraphs = []
    previous_heading = ""
    after_observation = False
    for segment in segments[1:]:
        kind = segment[0]
        if kind == "PID":
            if identity is not None:
                raise InputProblem("Split multi-patient HL7 messages before importing.")
            identity = demographics(segment)
        elif kind == "OBX":
            if identity is None:
                raise InputProblem("Expected a PID segment before clinical observations.")
            if field(segment, 2) not in ("TX", "FT", "ST"):
                raise InputProblem("The message contains a non-text OBX. Export its complete clinical narrative.")
            if field(segment, 11) not in ("F", "C"):
                raise InputProblem("Import only final or corrected HL7 observations.")
            values = [unescape(value).strip() for value in field(segment, 5).split("~")]
            if any(v in ("", '""') for v in values):
                raise InputProblem("An HL7 observation is missing its narrative.")
            heading = unescape(field(field(segment, 3).split("^"), 1)).strip()
            if heading and heading != previous_heading:
                paragraphs.append(heading)
            previous_heading = heading
            paragraphs.extend(values)
        elif kind == "NTE" and after_observation:
            paragraphs.extend(unescape(v) for v in field(segment, 3).split("~") if v)
        elif kind in ("DSC", "ADD") or not re.fullmatch(r"[A-Z][A-Z0-9]{2}", kind):
            raise InputProblem("Incomplete or unsupported HL7 export. Supply complete messages.")
        after_observation = kind == "OBX" or (kind == "NTE" and after_observation)
    if identity is None or not paragraphs:
        raise InputProblem("Each HL7 message requires one PID and at least one text OBX.")
    return clinical_row("\n".join(paragraphs), *identity)


def rows(raw):
    if len(raw) > MAX_BYTES:
        raise InputProblem("Split HL7 exports into files of up to 12 MiB.")
    try:
        source = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputProblem("Export HL7 messages using UTF-8.") from None
    segments = []
    for line in re.split(r"[\r\n]+", source):
        if not line:
            continue
        if line.startswith("MSH|") and segments:
            yield message_row(segments)
            segments = []
        if not segments and not line.startswith("MSH|"):
            raise InputProblem("The HL7 export must start with an MSH header.")
        segments.append(line.split("|"))
    if not segments:
        raise InputProblem("The HL7 export contains no messages.")
    yield message_row(segments)
