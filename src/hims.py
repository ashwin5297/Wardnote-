"""Local import adapters for hospital exports and clinical FHIR R4 resources."""
import base64
import binascii
import csv
from html.parser import HTMLParser
from io import StringIO
import re

from .json_input import read_json
from .scrubber import InputProblem, matching_terms, name_parts

MAX_BYTES = 12 * 1024 * 1024
MAX_CHARS = 1_000_000
MAX_ROWS = 250
CLINICAL_TYPES = ("DocumentReference", "Observation", "DiagnosticReport")
TYPES = (*CLINICAL_TYPES, "Bundle")
UNUSABLE_STATUSES = ("entered-in-error", "cancelled", "superseded")

# Preferred workflows are deployment-specific. The same file adapters are
# available to every system. Live reads require a configured R4 service.
SYSTEMS = {
    "openmrs": ("OpenMRS / KenyaEMR", "Observation", "Use a textual observation from a FHIR2-enabled deployment, or map a site export."),
    "epic": ("Epic", "DocumentReference", "Read a clinical document from the hospital’s approved Epic R4 endpoint."),
    "oracle": ("Oracle Health Millennium", "DocumentReference", "Read a clinical document and a supported attachment from the Millennium R4 endpoint."),
    "mv": ("MV / SOUL MV", "csv", "Map a hospital-generated clinical notes export from SOUL MV."),
    "dedalus": ("Dedalus", "csv", "Choose a clinical notes export from the installed Dedalus product."),
    "nic": ("e-Hospital@NIC / ABDM", "bundle", "Choose a locally exported ABDM document Bundle with clinical narrative in its Composition sections."),
    "openmrs-bd": ("OpenMRS+ Bangladesh", "csv", "Map a local clinical notes export from the public hospital’s OpenMRS+ deployment."),
    "bahmni": ("Bahmni", "csv", "Map a Bahmni clinical report, or read a text Observation if the site exposes OpenMRS FHIR2."),
    "hakeem": ("Hakeem / VistA", "csv", "Map a clinical notes export supplied by the Hakeem site."),
    "trak": ("InterSystems TrakCare", "csv", "Map a clinical notes export, or use a site-configured R4 gateway."),
    "akhil": ("Akhil Systems", "csv", "Map the note and patient columns in a clinical export from the installed Akhil system."),
    "aosta": ("Aosta", "csv", "Map a clinical report exported from the hospital’s Aosta system."),
    "iqvia": ("IQVIA", "csv", "Map a clinical notes export from the installed IQVIA hospital system."),
    "numih": ("Numih France", "csv", "Map a locally authorized export from the hospital’s Numih system."),
    "softway": ("Softway Medical", "csv", "Map a hospital-generated clinical notes report."),
    "cambio": ("Cambio", "csv", "Map a clinical notes report from the site’s Cambio system."),
    "meditech": ("MEDITECH", "DocumentReference", "Use a site-enabled R4 clinical document read, or map a clinical report from MEDITECH."),
    "ezcare": ("ezCaretech BESTCare", "csv", "Map the narrative and patient columns in a site-generated BESTCare export."),
    "orion": ("Orion Health", "csv", "Select a clinical notes export from the installed system."),
    "origin": ("Origin Integrated Studios", "csv", "Map a locally generated clinical notes report."),
    "other": ("Other hospital system", "csv", "Map an export from your system or use a compatible hospital FHIR R4 service."),
}
REGIONS = {
    "world": ("Worldwide · all systems", ["other", *SYSTEMS]),
    "afro": ("Africa", ["openmrs", "bahmni", "trak"]),
    "amro": ("Americas", ["epic", "mv", "oracle", "meditech", "trak", "openmrs"]),
    "emro": ("Eastern Mediterranean", ["iqvia", "hakeem", "oracle", "epic", "trak"]),
    "euro": ("Europe", ["dedalus", "numih", "softway", "cambio", "epic", "oracle", "trak"]),
    "searo": ("South-East Asia", ["nic", "openmrs-bd", "akhil", "aosta", "bahmni", "openmrs"]),
    "wpro": ("Western Pacific", ["meditech", "epic", "ezcare", "orion", "origin", "trak", "oracle", "openmrs"]),
    "in": ("India", ["nic", "akhil", "aosta", "bahmni", "openmrs"]),
}


REGION_EVIDENCE = {
    "afro": "The Kenya HMIS project reports 2,200+ active KenyaEMR sites. Coverage varies across African countries.",
    "amro": "Epic leads in Canada. KLAS identifies MV as the Latin American acute-care leader, with a large Brazilian footprint.",
    "emro": "KLAS reported multiple ministry cluster decisions in its Middle East/Africa survey for IQVIA in 2025. Hakeem is Jordan’s national public-sector program.",
    "euro": "KLAS reported major 2025 decisions for Numih France, Dedalus, Cambio and Softway Medical. Local procurement varies by country.",
    "searo": "KLAS identified Akhil Systems and Aosta as leaders in 2025 purchasing in India. Bangladesh uses OpenMRS+ in its public hospital program.",
    "wpro": "KLAS reported one Oceania contract in 2025, awarded to MEDITECH. Epic was selected for 191 NSW hospitals in 2023.",
    "in": "Public hospitals can use e-Hospital@NIC. Akhil Systems and Aosta led the Indian purchasing activity tracked by KLAS in 2025.",
}


def catalog(connected):
    return {
        "regions": [{"id": key, "name": name, "evidence": REGION_EVIDENCE.get(key, ""),
                     "systems": list(dict.fromkeys([*systems, "other"]))}
                    for key, (name, systems) in REGIONS.items()],
        "systems": {key: {"name": name, "preferred": preferred, "hint": hint}
                    for key, (name, preferred, hint) in SYSTEMS.items()},
        "configured": connected, "types": TYPES,
    }


def csv_reader(source):
    if not isinstance(source, str):
        raise InputProblem("Select a UTF-8 CSV file.")
    reader = csv.DictReader(StringIO(source.removeprefix("\ufeff"), newline=""), strict=True)
    names = reader.fieldnames
    if not names or len(names) > 250 or len(set(names)) != len(names) or any(
        not h.strip() or len(h) > 200 for h in names
    ):
        raise InputProblem("Use a CSV with unique, nonempty column headers.")
    return reader


def csv_rows(source, mapping):
    reader = csv_reader(source)
    if not isinstance(mapping, dict) or not mapping.get("text") or set(mapping) - {"text", "patient_id", "patient_name"}:
        raise InputProblem("Choose a clinical text column and optional patient columns.")
    if any(not isinstance(v, str) or v not in reader.fieldnames for v in mapping.values()) or len(
        set(mapping.values())
    ) != len(mapping):
        raise InputProblem("Choose a different existing column for each field.")
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise InputProblem("A CSV row has a different number of fields from its header.")
        yield {field: row[column] for field, column in mapping.items()}


class Narrative(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "head"}:
            self.hidden_depth += 1
        if not self.hidden_depth and tag in {"p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "head"}:
            self.hidden_depth = max(0, self.hidden_depth - 1)
        elif not self.hidden_depth and tag in {"p", "div", "li", "tr", "td", "th"}:
            self.parts.append("\n")

    def handle_data(self, text):
        if not self.hidden_depth:
            self.parts.append(text)


def narrative(markup):
    parser = Narrative()
    try:
        parser.feed(markup)
        parser.close()
    except (ValueError, AssertionError):
        raise InputProblem("The HTML narrative is malformed.") from None
    return "\n".join(s.strip() for s in "".join(parser.parts).splitlines() if s.strip())


def obj(value):
    if not isinstance(value, dict):
        raise InputProblem("Invalid FHIR resource structure.")
    return value


def objects(value):
    if not isinstance(value, list) or not all(isinstance(r, dict) for r in value):
        raise InputProblem("Invalid FHIR array.")
    return value


def string(value):
    if not isinstance(value, str):
        raise InputProblem("Invalid FHIR text field.")
    return value


def fhir_json(raw):
    if len(raw) > MAX_BYTES:
        raise InputProblem("The FHIR resource exceeds 12 MiB.")
    try:
        return obj(read_json(raw))
    except (ValueError, RecursionError):
        raise InputProblem("Expected one FHIR JSON resource.") from None


def decoded(value):
    try:
        data = base64.b64decode(re.sub(r"[ \t\r\n]", "", string(value)), validate=True)
    except (ValueError, binascii.Error):
        raise InputProblem("The FHIR attachment contains invalid base64 data.") from None
    if len(data) > MAX_BYTES:
        raise InputProblem("The FHIR attachment exceeds 12 MiB.")
    return data


def media(value):
    return string(value).split(";")[0].strip().lower()


ATTACHMENTS = {"text/plain", "text/html", "application/xhtml+xml", "application/pdf"}


def attachment_text(kind, data):
    if kind == "application/pdf":
        import pymupdf
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass or len(doc) > 250:
                raise InputProblem("Choose an unlocked PDF with up to 250 pages.")
            pages = []
            chars = 0
            for page in doc:
                part = page.get_text()
                if not part.strip():
                    raise InputProblem("This attachment needs OCR. Import the pages locally as images.")
                chars += len(part)
                if chars > MAX_CHARS:
                    raise InputProblem("The PDF text exceeds the review limit.")
                pages.append(part)
            return "\n".join(pages)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputProblem("Export the attachment as UTF-8 text.") from None
    return text if kind == "text/plain" else narrative(text)


def document_text(attachments, read_binary):
    # DocumentReference.content entries can be alternative representations.
    # Select one supported representation, preferring inline plain text.
    choices = []
    for attachment in attachments:
        kind = media(attachment.get("contentType", ""))
        if kind in ATTACHMENTS and ("data" in attachment or (read_binary and attachment.get("url"))):
            choices.append((kind, attachment))
    if not choices:
        raise InputProblem("Export an inline plain text, HTML or text PDF attachment, or use a configured Binary read.")
    kind, attachment = min(choices, key=lambda c: ("data" not in c[1], c[0] != "text/plain"))
    data = decoded(attachment["data"]) if "data" in attachment else read_binary(string(attachment["url"]), kind)
    return attachment_text(kind, data)


def subject_terms(subject):
    name = string(subject.get("display", ""))
    yield "PERSON", name
    yield "UHID", string(obj(subject.get("identifier", {})).get("value", ""))
    reference = string(subject.get("reference", ""))
    match = re.search(r"(?:^|/)Patient/([A-Za-z0-9.-]+)$", reference)
    if match:
        yield "UHID", match[1]


def patient_names(patient):
    names = objects(patient.get("name", []))
    for human in sorted(names, key=lambda n: n.get("use") != "official"):
        given = human.get("given", [])
        if not isinstance(given, list) or not all(isinstance(g, str) for g in given):
            raise InputProblem("Invalid patient name in clinical document.")
        family = string(human.get("family", ""))
        for name in (string(human.get("text", "")), " ".join([*given, family]),
                     " ".join([family, *given])):
            if name.strip():
                yield name.strip()
        joined = family + "".join(given)
        if re.fullmatch(r"[\u3040-\u30ff\u3400-\u9fff]{2,}", joined):
            yield joined


def patient_terms(patient):
    birth = string(patient.get("birthDate", ""))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", birth):
        yield "PRIVATE", birth.replace("-", "")
    for name in patient_names(patient):
        yield "PERSON", name
    for item in objects(patient.get("identifier", [])):
        yield "UHID", string(item.get("value", ""))
    for item in objects(patient.get("telecom", [])):
        kind = "PHONE" if item.get("system") in ("phone", "fax", "sms") else "CONTACT"
        yield kind, string(item.get("value", ""))
    for address in objects(patient.get("address", [])):
        lines = address.get("line", [])
        if not isinstance(lines, list):
            raise InputProblem("Invalid address in clinical document.")
        for line in lines:
            yield "ADDRESS", string(line)
        for field in ("text", "city", "district", "postalCode"):
            yield "ADDRESS", string(address.get(field, ""))


def identity(subject, patient):
    name = string(subject.get("display", ""))
    declared = obj(subject.get("identifier", {}))
    patient_id = string(declared.get("value", ""))
    terms = set(subject_terms(subject))
    if patient is not None:
        identifiers = objects(patient.get("identifier", []))
        if declared:
            system = string(declared.get("system", ""))
            values = {string(i.get("value", "")) for i in identifiers if i.get("system", "") == system}
            if values and patient_id not in values:
                raise InputProblem("The subject and Patient identifiers disagree.")
        name = next(patient_names(patient), name)
        terms.update(patient_terms(patient))
        terms.add(("UHID", string(patient.get("id", ""))))
        mrns = {string(i.get("value", "")) for i in identifiers if i.get("value") and
                any(c.get("code") == "MR" for c in objects(obj(i.get("type", {})).get("coding", [])))}
        if len(mrns) == 1:
            patient_id = next(iter(mrns))
    return name, patient_id, terms


def contained_patient(resource, subject):
    reference = string(subject.get("reference", ""))
    contained = objects(resource.get("contained", []))
    patients = [item for item in contained if item.get("resourceType") == "Patient"]
    if not reference.startswith("#") and not patients:
        return None
    # Contained IDs are scoped to this resource. Never follow an external URL.
    matches = [item for item in contained if item.get("id") == reference[1:]]
    if (not reference.startswith("#") or not reference[1:] or len(patients) != 1
            or len(matches) != 1 or matches[0] is not patients[0]):
        raise InputProblem("The contained subject must identify exactly one local Patient.")
    return patients[0]


def clinical_row(text, name, patient_id, terms):
    if not text.strip() or len(text) > MAX_CHARS:
        raise InputProblem("The resource needs readable clinical text of up to one million characters.")
    values = set(terms)
    if len(values) > 250 or any(len(v) > 1000 for _, v in values):
        raise InputProblem("This record has too many or oversized identity fields.")
    fragments = {("PERSON_PART", part) for kind, v in values if kind == "PERSON" for part in name_parts(v)}
    return {"text": text, "patient_name": name, "patient_id": patient_id,
            "source_terms": matching_terms(text, values | fragments)}


def bundle_row(bundle):
    if bundle.get("type") != "document":
        raise InputProblem("Choose a single FHIR document Bundle.")
    entries = objects(bundle.get("entry", []))
    resources = [obj(e.get("resource")) for e in entries]
    if not resources or resources[0].get("resourceType") != "Composition" or sum(
        r.get("resourceType") == "Composition" for r in resources
    ) != 1:
        raise InputProblem("The document must start with one Composition.")
    patients = [e for e in entries if e["resource"].get("resourceType") == "Patient"]
    if len(patients) > 1:
        raise InputProblem("Split documents by patient before importing.")
    comp = resources[0]
    if comp.get("status") == "entered-in-error":
        raise InputProblem("This Composition was entered in error.")
    subject = obj(comp.get("subject", {}))
    patient = contained_patient(comp, subject)
    if patients:
        if patient is not None:
            raise InputProblem("Split documents by patient before importing.")
        entry = patients[0]
        patient = entry["resource"]
        reference = subject.get("reference")
        allowed = {string(entry.get("fullUrl", "")), "Patient/" + string(patient.get("id", ""))}
        if not reference or string(reference) not in allowed:
            raise InputProblem("The Composition subject must match the bundled Patient.")
    name, patient_id, terms = identity(subject, patient)
    # Resolve section references only inside this single supplied document.
    # Never traverse a patient chart or fetch linked resources over the network.
    by_ref = {}
    for entry, item in zip(entries, resources):
        refs = []
        if entry.get("fullUrl"):
            refs.append(string(entry["fullUrl"]))
        if item.get("id"):
            refs.append(string(item.get("resourceType")) + "/" + string(item["id"]))
        for ref in set(refs):
            if ref in by_ref:
                raise InputProblem("The Bundle contains duplicate resource references.")
            by_ref[ref] = item
    def bundled_binary(reference, expected):
        item = by_ref.get(reference)
        if not item or item.get("resourceType") != "Binary" or media(item.get("contentType", "")) != expected:
            raise InputProblem("A document attachment needs a matching Binary within this Bundle.")
        return decoded(item.get("data"))

    patient_refs = {string(subject.get("reference", ""))}
    patient_refs.discard("")
    identifiers = {}

    def remember(identifier):
        system = string(identifier.get("system", ""))
        value = string(identifier.get("value", ""))
        if value:
            identifiers.setdefault(system, set()).add(value)

    if patients:
        patient_refs.update(ref for ref, r in by_ref.items() if r is patients[0]["resource"])
    if patient is not None:
        for identifier in objects(patient.get("identifier", [])):
            remember(identifier)
    declared = obj(subject.get("identifier", {}))
    if declared:
        remember(declared)

    def verify_section_subject(linked):
        ref = string(linked.get("reference", ""))
        identifier = obj(linked.get("identifier", {}))
        # Equal fragment names in separate resources have different scopes.
        if ref.startswith("#") or (ref and ref not in patient_refs):
            raise InputProblem("A clinical section refers to a different patient.")
        if identifier:
            system = string(identifier.get("system", ""))
            value = string(identifier.get("value", ""))
            if value not in identifiers.get(system, ()) or (not ref and not system):
                raise InputProblem("Cannot verify the patient identifier in a linked clinical section.")
        elif not ref:
            raise InputProblem("A linked clinical section has no verifiable patient.")
    parts = []
    chars = 0
    sections = list(reversed(objects(comp.get("section", []))))
    while sections:
        section = sections.pop()
        if "focus" in section:
            raise InputProblem("Review sections with a separate clinical focus outside this importer.")
        nested = objects(section.get("section", []))
        body = narrative(string(obj(section.get("text", {})).get("div", "")))
        links = objects(section.get("entry", []))
        for link in links:
            target = by_ref.get(string(link.get("reference", "")))
            if not target:
                raise InputProblem("The document is missing a referenced section resource. Export the complete Bundle.")
            if target.get("status") in UNUSABLE_STATUSES:
                raise InputProblem("A linked section resource was cancelled, superseded or entered in error.")
            # A narrative can be generated from a Condition, MedicationRequest
            # or another structured resource outside our direct text adapters.
            for key in ("subject", "patient"):
                if key in target or (key == "subject" and target.get("resourceType") in CLINICAL_TYPES):
                    linked = obj(target.get(key, {}))
                    verify_section_subject(linked)
                    terms.update(subject_terms(linked))
            if not body:
                if target.get("resourceType") not in CLINICAL_TYPES:
                    raise InputProblem("A section needs structured data outside this importer. Export its narrative or PDF.")
                fragment = fhir_row(target, bundled_binary)["text"]
                chars += len(fragment)
                if chars > MAX_CHARS:
                    raise InputProblem("The combined Bundle sections exceed the review limit.")
                parts.append(fragment)
        if body:
            chars += len(body)
            if chars > MAX_CHARS:
                raise InputProblem("The combined Bundle sections exceed the review limit.")
            parts.append(body)
        elif not nested and not links:
            raise InputProblem("A section lacks readable narrative. Export the complete note as text or PDF.")
        sections.extend(reversed(nested))
    return clinical_row("\n\n".join(parts), name, patient_id, terms)


def fhir_row(resource, read_binary=None):
    resource = obj(resource)
    kind = resource.get("resourceType")
    if kind == "Bundle":
        row = bundle_row(resource)
    elif kind in CLINICAL_TYPES:
        status = resource.get("status")
        if status in UNUSABLE_STATUSES:
            raise InputProblem("This clinical resource was cancelled, superseded or entered in error.")
        if kind == "Observation":
            if (any(k.startswith("value") and k != "valueString" for k in resource)
                    or resource.get("component") or resource.get("hasMember")):
                raise InputProblem("This observation has structured results. Import a complete narrative with units.")
            parts = [string(resource.get("valueString", ""))]
            parts.extend(string(n.get("text", "")) for n in objects(resource.get("note", [])))
            text = "\n".join(p for p in parts if p)
        elif kind == "DiagnosticReport":
            forms = objects(resource.get("presentedForm", []))
            text = document_text(forms, read_binary) if forms else string(resource.get("conclusion", ""))
        else:
            attachments = [obj(item.get("attachment")) for item in objects(resource.get("content", []))]
            text = document_text(attachments, read_binary)
        subject = obj(resource.get("subject", {}))
        row = clinical_row(text, *identity(subject, contained_patient(resource, subject)))
    else:
        raise InputProblem("Choose a DocumentReference, DiagnosticReport, text Observation or document Bundle.")
    return row
