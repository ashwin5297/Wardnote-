"""Keep the public guides in sync with the review screen and the tested fixtures."""
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

import pytest

from src.languages import LANGUAGES

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DOCS = ROOT / "docs"
CASES = {case["case_id"]: case for case in map(
    json.loads, (ROOT / "examples/synthetic-languages.jsonl").read_text(encoding="utf-8").splitlines())}


@pytest.mark.parametrize("code", LANGUAGES)
def test_illustrated_guide(code):
    guide = DOCS / "languages" / f"{code}.md"
    assert f"({guide.relative_to(ROOT).as_posix()})" in README.read_text(encoding="utf-8")
    body = guide.read_text(encoding="utf-8")
    assert "```text\n" + CASES[code]["text"] + "\n```" in body
    assert "app.py ui --hospital-mode" in body
    words = LANGUAGES[code]
    for label in (words["name"], words["decisions"]["mask"], words["decisions"]["apply"], words["approve"]):
        assert label in body
    image = f"../images/review-{code}.png"
    assert f"]({image})" in body
    assert (guide.parent / image).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_relative_links_in_readme_and_docs():
    missing = []
    for page in [README, *DOCS.rglob("*.md")]:
        for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
            url = urlsplit(link)
            if url.scheme or url.netloc or not url.path:
                continue
            if not (page.parent / unquote(url.path)).exists():
                missing.append((page.relative_to(ROOT).as_posix(), link))
    assert not missing
