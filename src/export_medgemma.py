import json
import unicodedata

from . import ai, evidence
from .scrubber import InputProblem


def quality_issue(text):
    text = text.strip()
    if len(text) < 50:
        return "short"
    # Count all characters in the denominator. Combining marks in Indian
    # scripts and routine clinical units / punctuation are legitimate.
    punctuation = ".,:;!?-–—/()[]<>'’\"+%°=×±µ"
    def garbage(c):
        return not (c.isalnum() or unicodedata.category(c).startswith("M")
                    or c in " \t\r\n" or c in punctuation)
    if not any(c.isalnum() for c in text) or sum(map(garbage, text)) / len(text) > .30:
        return "ocr_noise"
    return None


def conversation(note):
    return {"conversations": [
        {"role": "user", "content": "Write an example clinical note in discharge-summary style."},
        {"role": "assistant", "content": note.strip()},
    ]}


def reviewed_output(note, task, facts, scrubber, *, known=(), record=1, exempt=()):
    """Validate the selected task against the unchanged de-identified record."""
    profile = evidence.profile_for(task)
    if not isinstance(note, str) or quality_issue(note) or len(note) > ai.MAX_NOTE:
        raise InputProblem("Use one quality-eligible note of up to 40,000 characters.")
    facts = evidence.validate(facts, note, profile)
    excerpts = list(dict.fromkeys(quote for quotes in facts.values() for quote in quotes))
    if not excerpts:
        raise InputProblem("Select at least one documented quotation.")
    if sum(len(q) for q in excerpts) > ai.MAX_NOTE:
        raise InputProblem("Select fewer or shorter quotations.")
    # Research exports contain just the chosen evidence. Extraction training
    # includes the full note in the user turn, so check that entire input.
    # Occurrence-specific exceptions only apply to the exact original note.
    outgoing = "\n".join(excerpts) if task == "pharma" and not exempt else note
    if ai.privacy_findings(ai.note_text(outgoing), list(known), scrubber, exempt)["findings"]:
        raise InputProblem("Possible identifiers remain. Review the text, mask missed details and approve again.")
    if task == "pharma":
        if type(record) is not int or record < 1:
            raise InputProblem("Expected a positive review row number.")
        return {"facts": facts, "row": {"record": record, **facts},
                "csv": evidence.research_csv(record, facts), "header": evidence.CSV_HEADER}
    pair = {"conversations": [
        {"role": "user", "content": ai.prompt(note, profile)},
        {"role": "assistant", "content": json.dumps(facts, ensure_ascii=False)},
    ]}
    return {"facts": facts, "row": pair}


def write_row(file, obj):
    file.write(json.dumps(obj, ensure_ascii=False, allow_nan=False) + "\n")
