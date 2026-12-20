"""Local edits on the proposed note, before a reviewer can release it."""
import re

from . import ai
from .export_medgemma import quality_issue
from .scrubber import InputProblem
from .languages import LANGUAGES

# The same choices are shown in both clients. Never insert free-form text or
# copy a more precise value back out of the source.
REPLACEMENTS = LANGUAGES["en"]["replacements"]
CHECKS = LANGUAGES["en"]["checks"]
PLACE_CUES = re.compile(
    r"\b(?:hamlet|village|islet|island|settlement|taluka|township|landmark|"
    r"lighthouse|temple|ferry|bridge|monastery|outpost|valley|district|colony|"
    r"only house|bus stop|water tower|cottage|wind farm|observatory|"
    r"aldea|pueblo|puente|isla|aldeia|ilha|ponte|"
    r"hameau|pont|île|desa|pulau|jembatan|قرية|القرية|جزيرة|جسر|گاؤں|پل|جزیرہ)\b|"
    r"村庄|村落|小岛|渡口|桥梁|গ্রাম|দ্বীপ|সেতু|"
    r"(?<![\w\u0900-\u097f\u0b80-\u0bff])(?:गाँव|गांव|ग्राम|तालुका|गावातील|गाव|मंदिराजवळ|"
    r"பள்ளி|கிராமம்)(?![\w\u0900-\u097f\u0b80-\u0bff])", re.I)


def place_cues(note):
    """Navigation aids only. Never silently delete a location or overrule review."""
    return list(dict.fromkeys(m[0] for m in PLACE_CUES.finditer(note)))[:12]


def apply_edits(note, ranges, edits, scrubber, known):
    """Replay reviewed, position-specific edits on a newly scrubbed note.

    Indices count Unicode code points, including newlines. Preserve the exact
    scope of each clinical exception as earlier text changes length.
    """
    if not isinstance(edits, list) or len(edits) > 100:
        raise InputProblem("Use at most 100 final review edits per record.")
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) - {"language"} != {"start", "text", "action"}:
            raise InputProblem("Invalid final review edit.")
        start, text, action = edit["start"], edit["text"], edit["action"]
        language = edit.get("language", "en")
        if (not isinstance(language, str) or language not in LANGUAGES
                or type(start) is not int or start < 0 or not isinstance(text, str)
                or not text.strip() or len(text) > 2000
                or not isinstance(action, str) or action not in REPLACEMENTS):
            raise InputProblem("Select up to 2,000 characters and choose a replacement.")
        end = start + len(text)
        replacement = LANGUAGES[language]["replacements"][action]
        if note[start:end] != text or text == replacement:
            raise InputProblem("The selection changed. Check the current version or undo the last final edit.")
        for tag in ai.TAGS.finditer(note):
            if tag.start() < start < tag.end() or tag.start() < end < tag.end():
                raise InputProblem("Select the complete tag or leave it unchanged.")
        delta = len(replacement) - len(text)
        moved = []
        for a, b in ranges:
            if b <= start:
                moved.append([a, b])
            elif a >= end:
                moved.append([a + delta, b + delta])
            elif not (start <= a and b <= end):
                raise InputProblem("Select the complete reviewed clinical value or leave it unchanged.")
        ranges = moved
        note = note[:start] + replacement + note[end:]
    if edits:
        if quality_issue(note):
            raise InputProblem("This edit would fail the length or OCR check. Adjust it or skip this record.")
        if ai.privacy_findings(note, known, scrubber, ranges)["findings"]:
            raise InputProblem("The revised text did not pass the privacy check. Adjust the selection or skip this record.")
    return note, ranges
