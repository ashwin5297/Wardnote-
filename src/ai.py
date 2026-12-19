"""Local privacy gate and optional server-side provider adapters."""
from collections import Counter
import hashlib
import hmac
import http.client
import io
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from zipfile import ZipFile, ZIP_DEFLATED

from .json_input import read_json
from . import evidence
from .scrubber import (InputProblem, identifier_literal, identifier_text, literal, manual_spans,
                       name_parts, possible_names)

SKILL = Path(__file__).with_name("wardnote-extract") / "SKILL.md"
PHARMA_SKILL = Path(__file__).with_name("wardnote-pharma") / "SKILL.md"
INSTRUCTIONS = SKILL.read_text(encoding="utf-8").split("---", 2)[-1].strip()
PHARMA_INSTRUCTIONS = PHARMA_SKILL.read_text(encoding="utf-8").split("---", 2)[-1].strip()
FIELDS = tuple(evidence.CLINICAL)
MAX_NOTE = 40000
TAGS = re.compile(r"<(?:PERSON|UHID|ABHA|AADHAAR|PHONE|PAN|CONTACT|URL|DATE|ADDRESS|PIN|AGE|DESCRIPTOR|OCCUPATION|LOCATION|ORGANIZATION|PRIVATE)>")
EXTRA = [
    ("Identity field", r"(?im)^\s*(?:doctor|consultant|attendant|next of kin|guardian|mother|father|spouse|village|taluka|ward|street|passport|voter id|beneficiary id|roll no|caregiver|अभिभावक|गाँव|गांव|मोबाइल)[ \t]*(?:name|number|no\.?)?[ \t]*[:=][ \t]*([^\n|;\t]+)"),
    ("Contact or ID number", r"(?<!\d)(?:\+?\d[() .-]*){9,17}\d(?!\d)"),
    ("Birth or calendar date", r"(?i)\b(?:Jan\w*|Feb\w*|Mar\w*|Apr\w*|May|Jun\w*|Jul\w*|Aug\w*|Sep\w*|Oct\w*|Nov\w*|Dec\w*)[ \t]+\d{1,2}(?:st|nd|rd|th)?[,]?[ \t]+\d{2,4}\b"),
]
EXTRA = [(kind, re.compile(pattern)) for kind, pattern in EXTRA]


def skill_archive(profile="clinical"):
    evidence.fields(profile)
    skill = PHARMA_SKILL if profile == "pharma" else SKILL
    buf = io.BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as archive:
        archive.writestr(skill.parent.name + "/SKILL.md", skill.read_bytes())
    return buf.getvalue()


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text)
                   if unicodedata.category(c) not in {"Cf", "Cs"} and (c.isprintable() or c in "\n\t"))


def note_text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_NOTE:
        raise InputProblem("Provide a nonempty note of up to 40,000 characters.")
    if not normalized(value).strip() or any(unicodedata.category(c) == "Cs" for c in value):
        raise InputProblem("Invalid or empty text.")
    return value


def prompt(note, profile="clinical"):
    evidence.fields(profile)
    instructions = PHARMA_INSTRUCTIONS if profile == "pharma" else INSTRUCTIONS
    return instructions + "\n\nReviewed note (JSON string)\n" + json.dumps(note, ensure_ascii=False)


def signature(secret, note, expires, profile="clinical", destination=""):
    data = json.dumps([str(expires), profile, destination, prompt(note, profile)]).encode()
    return hmac.new(secret, data, hashlib.sha256).hexdigest()


def privacy_findings(note, known, scrubber, exempt=()):
    # Keep the actual dosage, superscripts and units untouched. Only scan a
    # normalized shadow. Map suggested masks back to original code points.
    visible = TAGS.sub(lambda m: "|" * len(m[0]), note)
    pieces = []
    last = 0
    for start, end in exempt:
        if not 0 <= last <= start < end <= len(note):
            raise InputProblem("Invalid review positions. Reimport the record.")
        pieces.extend((visible[last:start], "|" * (end-start)))
        last = end
    visible = "".join(pieces) + visible[last:]
    mapping = None
    if not visible.isascii() or any(c in visible for c in "\x00\r"):
        mapping, parts = [], []
        for i, char in enumerate(visible):
            shadow = "\n" if char == "\r" else normalized(char)
            parts.append(shadow)
            mapping.extend([i] * len(shadow))
        visible = "".join(parts)
    _, hits = scrubber.scrub(visible)
    spans = [(m.start, m.end, m.kind) for m in hits]
    spans.extend((*m.span(), "Possible name") for m in possible_names(visible))
    number_view = identifier_text(visible)
    for kind, pattern in EXTRA:
        for m in pattern.finditer(number_view):
            spans.append((*m.span(m.lastindex or 0), kind))
    if not isinstance(known, list) or len(known) > 2000:
        raise InputProblem("Too many source identifiers for one check. Use a shorter record.")
    terms = set()
    charts = set()
    manual = set()
    for item in known:
        if not isinstance(item, list) or len(item) != 2 or not all(isinstance(x, str) for x in item):
            raise InputProblem("Invalid local source identifiers.")
        kind, value = item
        value = normalized(value).strip()
        if not value:
            continue
        if kind == "MANUAL":
            manual.add(value)
            continue
        if kind == "UHID":
            charts.add(value)
            continue
        terms.add(identifier_text(value))
        if kind == "PERSON":
            terms.update(name_parts(value))
    for term in terms:
        spans.extend((*m.span(), "Source identifier") for m in literal(term).finditer(number_view))
    for chart in charts:
        spans.extend((*m.span(), "Source identifier") for m in identifier_literal(chart).finditer(number_view))
    spans.extend((start, end, "Manual mask") for start, end in manual_spans(visible, manual))
    merged = []
    for start, end, kind in sorted(spans, key=lambda s: (s[0], -s[1])):
        if not visible[start:end].strip(" \r\n\t|"):
            continue
        if mapping is not None:
            start, end = mapping[start], mapping[end-1] + 1
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end, kind])
    if merged:
        parts = []
        last = 0
        for start, end, kind in merged:
            parts.extend([note[last:start], "<PRIVATE>"])
            last = end
        parts.append(note[last:])
        return {"findings": dict(Counter(kind for _, _, kind in merged)), "suggested": "".join(parts)}
    return {"findings": {}}


def excerpts(note, selected, ranges):
    """Select by passage position so exemptions cannot migrate between identical words."""
    units = list(evidence.passages(note_text(note)))
    if (not isinstance(selected, list) or not 0 < len(selected) < len(units)
            or any(type(i) is not int or not 0 <= i < len(units) for i in selected)
            or selected != sorted(set(selected))):
        raise InputProblem("Choose specific complete passages. Use local review for the whole record.")
    parts, exempt = [], []
    cursor = offset = 0
    indices = set(selected)
    for index, unit in enumerate(units):
        start = note.index(unit, cursor)
        cursor = start + len(unit)
        if index not in indices:
            continue
        for a, b in ranges:
            if start <= a < b <= cursor:
                exempt.append([offset + a - start, offset + b - start])
        parts.append(unit)
        offset += len(unit) + 2
    text = "\n\n".join(parts)
    if list(evidence.passages(text)) != parts:
        raise InputProblem("These passages need more context. Review locally.")
    return text, exempt


def check(note, known, scrubber, secret, profile="clinical", *, exempt=(), destination=""):
    note = note_text(note)
    evidence.fields(profile)
    result = privacy_findings(note, known, scrubber, exempt)
    if result["findings"]:
        return result
    expires = int(time.time()) + 1800
    preview = prompt(note, profile)
    return {"findings": {}, "note": note, "preview": preview,
            "sha256": hashlib.sha256(preview.encode()).hexdigest(),
            "ticket": f"{expires}.{signature(secret, note, expires, profile, destination)}"}


def checked_note(body, secret):
    note = note_text(body.get("note"))
    ticket = body.get("ticket")
    if isinstance(ticket, str) and re.fullmatch(r"\d{1,12}\.[a-f0-9]{64}", ticket):
        expires, sig = ticket.split(".")
        expected = signature(secret, note, expires, body.get("profile", "clinical"), body.get("provider", ""))
        if int(expires) >= time.time() and hmac.compare_digest(sig, expected):
            return note
    raise InputProblem("The preview changed or expired. Run the local privacy check again.")


def validate_result(reply, note, profile="clinical"):
    if not isinstance(reply, str) or len(reply) > 200000:
        raise InputProblem("Provide a JSON response of up to 200,000 characters.")
    reply = reply.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", reply, re.DOTALL | re.I)
    if fence:
        reply = fence[1]
    try:
        obj = read_json(reply)
    except ValueError:
        raise InputProblem("Paste the JSON response from the AI.") from None
    return evidence.validate(obj, note, profile)


def configured_providers():
    pairs = {"OpenAI": ("OPENAI_API_KEY", "WARDNOTE_OPENAI_MODEL"),
             "Anthropic": ("ANTHROPIC_API_KEY", "WARDNOTE_ANTHROPIC_MODEL")}
    return {name: (os.environ[key], os.environ[model]) for name, (key, model) in pairs.items()
            if os.environ.get(key) and os.environ.get(model)}


def request_provider(name, config, note, profile="clinical"):
    key, model = config
    content = prompt(note, profile)
    if name == "OpenAI":
        host, path = "api.openai.com", "/v1/responses"
        headers = {"Authorization": "Bearer " + key}
        body = {"model": model, "input": content, "store": False, "max_output_tokens": 4096}
    elif name == "Anthropic":
        host, path = "api.anthropic.com", "/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        body = {"model": model, "max_tokens": 4096, "messages": [{"role": "user", "content": content}]}
    else:
        raise InputProblem("Unknown API provider.")
    conn = http.client.HTTPSConnection(host, timeout=60)
    try:
        conn.request("POST", path, json.dumps(body).encode(), {**headers, "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise InputProblem(f"Provider returned HTTP {response.status}. Check API settings before retrying.")
        obj = read_json(response.read(1_000_000))
        if name == "OpenAI":
            pieces = [p["text"] for item in obj["output"] if item.get("type") == "message"
                      for p in item["content"] if p.get("type") == "output_text"]
        else:
            pieces = [p["text"] for p in obj["content"] if p.get("type") == "text"]
    except InputProblem:
        raise
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, AttributeError):
        raise InputProblem("The API request did not return usable text. Check the provider account before retrying.") from None
    finally:
        conn.close()
    return validate_result("".join(pieces), note, profile)
