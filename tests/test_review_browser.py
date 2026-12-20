"""Optional browser regression test for approval and privacy after a correction."""
import json
from pathlib import Path
import shutil
import threading

import pytest

from src.scrubber import Scrubber
from src.ui import ReviewServer

playwright = pytest.importorskip("playwright.sync_api")


def compare(page):
    expect = playwright.expect
    page.locator("#approve").click()
    expect(page.locator("#compare-confirm")).to_be_disabled()
    expect(page.locator("#compare-source")).not_to_be_empty()
    expect(page.locator("#compare-output")).not_to_be_empty()
    page.locator("#compared").check()
    expect(page.locator("#compare-confirm")).to_be_disabled()
    page.locator("#authorized-reviewer").check()
    playwright.expect(page.locator("#compare-confirm")).to_be_disabled()
    checks = page.locator("#risk-checks input")
    assert checks.count() == 4
    for box in checks.all():
        box.check()
    page.locator("#compare-confirm").click()
    expect(page.locator("#compare-dialog")).to_be_hidden()


def share(page, *phrases):
    page.locator("#ai-open").click()
    playwright.expect(page.locator("#ai-check")).to_be_disabled()
    playwright.expect(page.locator("#ai-preview")).to_have_value("")
    for phrase in phrases:
        page.locator("#ai-passages label").filter(has_text=phrase).first.click()
    page.locator("#ai-check").click()


def test_manual_mask_stays_in_export_and_ai_preview():
    with playwright.sync_playwright() as runtime:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        with ReviewServer(0, Scrubber(), "eng", allowed_chat=["ChatGPT"]) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                page = browser.new_page()
                expect = playwright.expect
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#paste-tab").click()
                note = "The patient attended silverlane clinic for observation. Follow up at SILVERLANE clinic next week."
                page.locator("#pasted").fill(note)
                page.locator("#extract-paste").click()
                expect(page.locator("#note")).to_have_text(note)
                compare(page)
                page.locator("#redact-open").click()
                page.locator("#redact-term").fill("silverlane")
                page.locator("#redact-find").click()
                cleaned = note.replace("silverlane", "<PRIVATE>").replace("SILVERLANE", "<PRIVATE>")
                expect(page.locator("#redact-example")).to_have_text(cleaned)
                page.locator("#redact-confirm").click()
                expect(page.locator("#export")).to_be_disabled()
                expect(page.locator("#ai-open")).to_be_disabled()
                compare(page)
                with page.expect_download() as download:
                    page.locator("#export").click()
                row = json.loads(Path(download.value.path()).read_text(encoding="utf-8"))
                assert row["conversations"][1]["content"] == cleaned
                share(page, "The patient attended")
                expect(page.locator("#ai-share")).to_be_visible()
                preview = page.locator("#ai-preview").input_value()
                assert cleaned.split(". ")[0] in preview and "silverlane" not in preview.lower()
                assert "next week" not in preview
                page.locator("#ai-confirm").check()
                expect(page.locator("#ai-transfer")).to_be_enabled()
                page.locator("#ai-passages label").last.click()
                expect(page.locator("#ai-check")).to_be_disabled()
                expect(page.locator("#ai-preview")).to_have_value("")
                expect(page.locator("#ai-transfer")).to_be_disabled()
            finally:
                browser.close()
                server.shutdown()
                worker.join(timeout=5)


def test_hospital_import_maps_unicode_columns_and_exports_only_reviewed_text():
    with playwright.sync_playwright() as runtime:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        with ReviewServer(0, Scrubber(), "eng", allowed_chat=["ChatGPT"]) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                expect = playwright.expect
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#hospital-open").click()
                page.get_by_role("combobox", name="Region", exact=True).select_option("amro")
                page.get_by_role("combobox", name="Hospital system", exact=True).select_option("mv")
                expect(page.get_by_role("combobox", name="Import method", exact=True)).to_have_value("csv")
                source = "姓名,nota,unused\nDemo Person,Demo Person returned for review. Continue home exercise and follow up at the clinic next week.,PRIVATE_COLUMN"
                page.locator("#hospital-file").set_input_files({"name": "raw.csv", "mimeType": "text/csv",
                                                                "buffer": source.encode()})
                page.get_by_role("combobox", name="Clinical text column").select_option(label="nota")
                page.get_by_role("combobox", name="Patient name (optional)", exact=True).select_option(label="姓名")
                page.get_by_role("button", name="Import for review").click()
                expect(page.locator("#note")).to_contain_text("<PERSON> returned")
                expect(page.locator("#export")).to_be_disabled()
                compare(page)
                with page.expect_download() as event:
                    page.locator("#export").click()
                result = Path(event.value.path()).read_text(encoding="utf-8")
                assert all(secret not in result for secret in ("PRIVATE_COLUMN", "Demo Person", "raw.csv", "SOUL MV"))
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#hospital-open").click()
                page.get_by_role("combobox", name="Region", exact=True).select_option("in")
                expect(page.locator("#hospital-method")).to_have_value("bundle")
                page.locator("#hospital-file").set_input_files(
                    str(Path(__file__).resolve().parents[1] / "examples/synthetic-document.json"))
                page.get_by_role("button", name="Import for review").click()
                expect(page.locator("#note")).to_contain_text("<PERSON> attended")
                expect(page.locator("#approve")).to_contain_text("Compare & approve")
            finally:
                browser.close()
                server.shutdown()
                worker.join(timeout=5)


def test_pharma_evidence_and_training_exports_have_separate_approvals():
    from src.evidence import PHARMA

    with playwright.sync_playwright() as runtime:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        with ReviewServer(0, Scrubber(), "eng", allowed_chat=["ChatGPT"]) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                expect = playwright.expect
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.set_default_timeout(5000)
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#paste-tab").click()
                drug = "Metformin 500 mg was taken orally for diabetes."
                denial = "No adverse reactions were reported."
                note = "Name: Fiction Example\n" + drug + " " + denial + " Follow up in four weeks."
                page.locator("#pasted").fill(note)
                page.locator("#extract-paste").click()
                expect(page.locator("#note")).to_contain_text("<PERSON>")
                page.locator("#pharma-mode").click()
                compare(page)
                expect(page.locator("#export")).to_be_disabled()
                expect(page.locator("#copy")).to_be_disabled()
                page.locator("#evidence-open").click()
                page.locator("#evidence-list").get_by_text(denial, exact=True).click()
                page.locator("#evidence-quote").fill("Hallucinated reaction.")
                page.locator("#evidence-add").click()
                expect(page.locator("#evidence-status")).to_contain_text("exact passage")
                page.locator("#evidence-quote").fill(drug)
                page.locator("#evidence-add").click()
                page.locator("#evidence-confirm").click()
                expect(page.locator("#export")).to_be_enabled()
                with page.expect_download() as event:
                    page.locator("#export").click()
                csv_text = Path(event.value.path()).read_text(encoding="utf-8")
                assert "reported_events," + denial in csv_text and "medications," + drug in csv_text
                assert all(word not in csv_text for word in ("Fiction", "Follow up", "Hallucinated", "Name:"))
                expect(page.locator("#copy")).to_be_enabled()
                page.evaluate("navigator.clipboard.writeText = async s => { window.copied = s; }")
                page.locator("#copy").click()
                copied = page.evaluate("window.copied")
                assert denial in copied and "Follow up" not in copied
                page.locator("#pharma-format").select_option("json")
                with page.expect_download() as event:
                    page.locator("#export").click()
                item, = json.loads(Path(event.value.path()).read_bytes())
                assert item["reported_events"] == [denial] and item["regimens"] == []

                page.locator("#training-mode").click()
                expect(page.locator("#export")).to_be_disabled()
                page.locator("#training-task").select_option("medications")
                expect(page.locator("#ai-open")).to_be_disabled()
                compare(page)
                share(page, denial)
                expect(page.locator("#ai-share")).to_be_visible()
                prompt = page.locator("#ai-preview").input_value()
                assert "reported_events" in prompt and "Fiction" not in prompt
                reply = {field: [] for field in PHARMA}
                reply["reported_events"] = [denial]
                page.locator("#ai-reply").fill(json.dumps(reply))
                page.locator("#ai-validate").click()
                page.locator("#ai-review").click()
                page.locator("#evidence-list").get_by_text(denial, exact=True).click()
                page.locator("#evidence-confirm").click()
                with page.expect_download() as event:
                    page.locator("#export").click()
                messages = json.loads(Path(event.value.path()).read_bytes())["conversations"]
                assert drug in messages[0]["content"] and drug not in prompt
                assert denial in prompt and json.loads(messages[1]["content"]) == reply
                page.locator("#training-task").select_option("clinical")
                expect(page.locator("#export")).to_be_disabled()
                page.locator("#pharma-mode").click()
                expect(page.locator("#export")).to_be_enabled()
                page.locator("#redact-open").click()
                page.locator("#redact-term").fill("diabetes")
                page.locator("#redact-find").click()
                page.locator("#redact-confirm").click()
                expect(page.locator("#export")).to_be_disabled()
                page.locator("#training-mode").click()
                page.locator("#training-task").select_option("medications")
                expect(page.locator("#export")).to_be_disabled()
            finally:
                browser.close()
                server.shutdown()
                worker.join(timeout=5)


@pytest.mark.parametrize("width", [390, 1440])
def test_require_decision_before_export_and_preserve_exact_occurrence(width):
    with playwright.sync_playwright() as runtime:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        with ReviewServer(0, Scrubber(), "eng", allowed_chat=["ChatGPT"]) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                page = browser.new_page(viewport={"width": width, "height": 844})
                expect = playwright.expect
                base = f"http://127.0.0.1:{server.server_port}"
                attempts = []

                def local_only(route):
                    if route.request.url.startswith(base + "/"):
                        route.continue_()
                    else:
                        attempts.append(route.request.url)
                        route.abort()

                page.route("**/*", local_only)
                page.goto(base)
                page.set_default_timeout(5000)
                page.locator(".qitem").first.wait_for()
                page.locator(".import-open").first.click()
                page.locator("#paste-tab").click()
                drug = "The patient took metformin 500 mg for diabetes."
                raw = "Name: Invented, Jamie\nDOB: 24-Mar-1989\nUHID: 500\n" + drug + " No rash was reported."
                page.locator("#pasted").fill(raw)
                page.locator("#extract-paste").click()
                expect(page.locator("#record-status")).to_have_text("Blocked")
                for selector in ("#approve", "#export", "#ai-open", "#copy"):
                    expect(page.locator(selector)).to_be_disabled()
                page.locator("#resolve-open").click()
                expect(page.locator("#resolve-apply")).to_be_disabled()
                page.locator("#resolve-items select").select_option("clinical")
                page.locator("#resolve-apply").click()
                expect(page.locator("#note")).to_contain_text(drug)
                assert page.evaluate("document.documentElement.scrollWidth") <= width
                compare(page)
                with page.expect_download() as event:
                    page.locator("#export").click()
                training = Path(event.value.path()).read_text()
                share(page, drug)
                expect(page.locator("#ai-share")).to_be_visible()
                for output in (training, page.locator("#ai-preview").input_value()):
                    assert drug in output
                    assert all(secret not in output for secret in ("Jamie", "Invented", "1989", "UHID: 500"))
                page.locator("#ai-dialog .dismiss").click()
                page.locator("#pharma-mode").click()
                compare(page)
                page.locator("#evidence-open").click()
                page.locator("#evidence-list").get_by_text(drug, exact=True).first.click()
                page.locator("#evidence-confirm").click()
                expect(page.locator("#export")).to_be_enabled()
                page.locator("#resolve-open").click()
                page.locator("#resolve-items select").select_option("mask")
                page.locator("#resolve-apply").click()
                expect(page.locator("#export")).to_be_disabled()
                page.locator("#training-mode").click()
                expect(page.locator("#export")).to_be_disabled()
                assert "500" not in page.locator("#note").inner_text()
                assert not attempts
            finally:
                browser.close()
                server.shutdown()
                worker.join(timeout=5)


def test_wrapped_form_matches_terminal_and_rejects_a_second_chart(tmp_path, monkeypatch):
    import app
    import batch_scrub

    text = ("Name:\n  synthetic relative, Age: 43\nMedical Record Number:\nSYN-345\n"
            "DOB:\n19910201\nDrug name: metformin\nDose: 500 mg\n"
            "No adverse reactions were reported. Follow up in two weeks.")
    source = tmp_path / "private-title.txt"
    source.write_text(text, encoding="utf-8")
    batch_scrub.main([str(source), str(tmp_path / "batch")])
    monkeypatch.setattr("builtins.input", lambda q: "COMPARED" if "COMPARED" in q else "APPROVE")
    output = tmp_path / "reviewed.jsonl"
    app.review(tmp_path / "batch", output, source=source)
    expected = json.loads(output.read_bytes())
    with playwright.sync_playwright() as runtime:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        with ReviewServer(0, Scrubber(), "eng", allowed_chat=["ChatGPT"]) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                page = browser.new_page()
                expect = playwright.expect
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.set_default_timeout(6000)
                page.locator(".qitem").first.wait_for()
                page.locator(".import-open").first.click()
                page.locator("#files").set_input_files(str(source))
                expect(page.locator("#note")).to_contain_text("Drug name: metformin")
                compare(page)
                with page.expect_download() as download:
                    page.locator("#export").click()
                assert json.loads(Path(download.value.path()).read_bytes()) == expected
                share(page, "Drug name: metformin", "500 mg")
                expect(page.locator("#ai-share")).to_be_visible()
                for data in (page.locator("#ai-preview").input_value(), str(expected)):
                    assert "Drug name: metformin" in data and "500 mg" in data
                    assert all(secret not in data for secret in
                               ("synthetic relative", "SYN-345", "19910201", "private-title"))
                page.locator("#ai-dialog .dismiss").click()
                page.locator(".import-open").first.click()
                page.locator("#paste-tab").click()
                page.locator("#pasted").fill(text + "\nMRN: OTHER-99")
                page.locator("#extract-paste").click()
                expect(page.locator("#import-message")).to_contain_text("Conflicting patient IDs")
                assert "OTHER-99" not in page.locator("#import-message").inner_text()
                expect(page.locator(".qitem")).to_have_count(1)
            finally:
                browser.close()
                server.shutdown()
                worker.join(timeout=5)


@pytest.mark.parametrize("width", [390, 1366])
def test_comparison_copy_and_local_defaults(width):
    with playwright.sync_playwright() as runtime, ReviewServer(0, Scrubber(), "eng") as server:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            page = browser.new_page(viewport={"width": width, "height": 844})
            expect = playwright.expect
            page.goto(f"http://127.0.0.1:{server.server_port}")
            page.set_default_timeout(5000)
            page.locator(".qitem").first.wait_for()
            page.evaluate("navigator.clipboard.writeText = async s => { window.copied = s; }")
            expect(page.locator("#record-status")).to_have_text("Unreviewed")
            expect(page.locator("#clean-tab")).to_have_text("Proposed text")
            expect(page.locator("#review-hint")).to_contain_text("Could this still identify someone?")
            expect(page.locator("html")).to_have_attribute("translate", "no")
            expect(page.locator("#copy")).to_be_disabled()
            page.evaluate("document.querySelector('#copy').onclick()")
            assert not page.evaluate("window.copied")
            expect(page.locator("#ai-open")).to_be_hidden()
            page.locator("#approve").click()
            expect(page.locator("#compare-source")).to_contain_text("Meera Patil")
            expect(page.locator("#compare-output")).not_to_contain_text("Meera Patil")
            expect(page.locator("#compare-confirm")).to_be_disabled()
            assert page.locator("#compare-dialog").evaluate("d => d.scrollWidth <= d.clientWidth")
            page.locator("#compare-dialog .dismiss").last.click()
            expect(page.locator("#copy")).to_be_disabled()
            compare(page)
            expect(page.locator("#compare-source")).to_be_empty()
            expect(page.locator("#ai-open")).to_be_hidden()
            page.locator("#copy").click()
            copied = page.evaluate("window.copied")
            assert "paracetamol 500 mg" in copied and "Meera" not in copied
            page.locator("#approve").click()
            expect(page.locator("#copy")).to_be_disabled()
            expect(page.locator("#export")).to_be_disabled()
            page.locator("#source-tab").click()
            expect(page.locator("#note")).to_contain_text("Meera Patil")
            page.locator("#mobile-clear:visible, #clear:visible").first.click()
            expect(page.locator("#clear-dialog")).to_contain_text("clipboard history")
            page.locator("#confirm-clear").click()
            expect(page.locator("#note")).to_be_empty()
            assert "Meera" not in page.locator("body").text_content()
        finally:
            browser.close()
            server.shutdown()
            worker.join(timeout=5)


@pytest.mark.parametrize("clipboard", [False, True])
def test_occupation_decision_and_clipboard_policy(clipboard):
    with playwright.sync_playwright() as runtime, ReviewServer(
            0, Scrubber(), "eng", allowed_chat=["ChatGPT"], clipboard=clipboard) as server:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Playwright Chromium to exercise the review UI.")
        browser = runtime.chromium.launch(executable_path=executable)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            page = browser.new_page(viewport={"width": 390 if not clipboard else 1280, "height": 844})
            loc, expect = page.locator, playwright.expect
            page.goto(f"http://127.0.0.1:{server.server_port}")
            page.set_default_timeout(7000)
            page.get_by_role("button", name="Import documents", exact=True).click()
            loc("#paste-tab").click()
            note = ("A 94-year-old woman is the only lighthouse keeper in her village. "
                    "Continue metformin 500 mg for diabetes. No adverse reactions were reported.")
            loc("#pasted").fill(note)
            loc("#extract-paste").click()
            expect(loc("#record-status")).to_have_text("Blocked")
            expect(loc("#note")).not_to_contain_text("keeper")
            loc("#resolve-open").click()
            choices = loc("#resolve-items select")
            expect(choices).to_have_count(2)
            choices.first.select_option("mask")
            expect(loc("#resolve-apply")).to_be_disabled()
            expect(choices.last.locator('option[value="clinical"]')).to_have_count(0)
            choices.last.select_option("mask")
            loc("#resolve-apply").click()
            expect(loc("#record-status")).to_have_text("Unreviewed")
            expect(loc("#safety-message")).to_contain_text("Check for identifying locations")
            expect(loc("#safety-message")).not_to_contain_text("village")
            expect(loc("#copy")).to_be_disabled()
            expect(loc("#export")).to_be_disabled()
            compare(page)
            expect(loc("#record-status")).to_have_text("Approved")
            page.evaluate("navigator.clipboard.writeText = async s => { window.copied = s; }")
            page.evaluate("document.querySelector('#copy').onclick()")
            if clipboard:
                assert "keeper" not in page.evaluate("window.copied")
                share(page, "<OCCUPATION>")
                expect(loc("#ai-share")).to_be_visible()
                preview = loc("#ai-preview").input_value()
                assert "<OCCUPATION>" in preview and "keeper" not in preview and "metformin" not in preview
                loc("#ai-dialog .dismiss").click()
            else:
                expect(loc("#copy")).to_be_hidden()
                expect(loc("#ai-open")).to_be_hidden()
                assert not page.evaluate("window.copied")
                assert not page.evaluate("document.dispatchEvent(new Event('copy', {cancelable:true}))")
                assert page.request.get(f"http://127.0.0.1:{server.server_port}/api/ai/options").json() == {
                    "providers": {}, "clipboard": False}
            with page.expect_download() as event:
                loc("#export").click()
            content = Path(event.value.path()).read_text()
            assert "keeper" not in content and "<OCCUPATION>" in content and "500 mg" in content
        finally:
            browser.close()
            server.shutdown()
            thread.join(timeout=5)


@pytest.mark.parametrize("width", [390, 1366])
def test_hospital_final_comparison_and_protected_download(width):
    with playwright.sync_playwright() as runtime, ReviewServer(
            0, Scrubber(), "eng", providers={"OpenAI": ("dummy", "test")},
            allowed_chat=["ChatGPT"], hospital_mode=True) as server:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Chromium to exercise hospital mode.")
        browser = runtime.chromium.launch(executable_path=executable)
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            page = browser.new_page(viewport={"width": width, "height": 844})
            loc, expect = page.locator, playwright.expect
            base = f"http://127.0.0.1:{server.server_port}"
            page.goto(base)
            page.set_default_timeout(8000)
            expect(loc("#hospital-banner")).to_contain_text("download location")
            assert page.request.get(base + "/api/ai/options").json() == {"providers": {}, "clipboard": False}
            for path in ("passages", "check", "validate", "send"):
                assert page.request.post(base + "/api/ai/" + path, data={},
                                         headers={"X-Wardnote-Request": "review"}).status == 403
            for skill in ("extract", "pharma"):
                assert page.request.get(base + f"/wardnote-{skill}.zip").status == 403

            place = "the hamlet beyond the northern ferry stop"
            timeline = "No hypoglycaemia. Review in 48 hours."
            raw = ("📋 UHID: SYN-071\nThe patient, aged 94, is a retired lighthouse keeper. "
                   f"She lives in {place}. Continue metformin 500 mg twice daily. " + timeline)
            loc(".import-open").first.click()
            loc("#paste-tab").click()
            loc("#pasted").fill(raw)
            loc("#extract-paste").click()
            expect(loc("#record-status")).to_have_text("Blocked")
            loc("#resolve-open").click()
            for choice in loc("#resolve-items select").all():
                choice.select_option("mask")
            loc("#resolve-apply").click()
            expect(loc("#record-status")).to_have_text("Unreviewed")
            # A change for another purpose must also revoke this approval.
            loc("#pharma-mode").click()
            compare(page)
            expect(loc("#evidence-open")).to_be_visible()
            loc("#training-mode").click()
            loc("#approve").click()
            expect(loc("#risk-cues")).to_contain_text("hamlet")
            expect(loc("#compare-output")).not_to_contain_text("lighthouse keeper")
            expect(loc("#compare-output")).to_contain_text(place)
            assert loc("#compare-dialog").evaluate("d => d.scrollWidth <= d.clientWidth")
            for box in loc("#compare-dialog input").all():
                box.check()
            expect(loc("#compare-confirm")).to_be_enabled()
            loc("#compare-output").evaluate("""(node, phrase) => {
                const range = document.createRange();
                const index = node.textContent.indexOf(phrase);
                range.setStart(node.firstChild, index);
                range.setEnd(node.firstChild, index + phrase.length);
                window.getSelection().removeAllRanges();
                window.getSelection().addRange(range);
            }""", place)
            expect(loc("#detail-text")).to_have_value(place)
            expect(loc("#compare-confirm")).to_be_disabled()
            loc("#detail-action").select_option("area")
            loc("#detail-apply").click()
            expect(loc("#compare-output")).to_contain_text("in a local area.")
            expect(loc("#compare-source")).to_have_text(raw)
            expect(loc("#compare-dialog input:checked")).to_have_count(0)
            expect(loc("#compare-confirm")).to_be_disabled()
            expect(loc("#export")).to_be_disabled()
            loc("#detail-undo").click()
            expect(loc("#compare-output")).to_contain_text(place)
            loc("#detail-text").fill(place)
            loc("#detail-apply").click()
            expect(loc("#compare-output")).to_contain_text("<PRIVATE>")
            loc("#compare-dialog .dismiss").last.click()
            expect(loc("#compare-source")).to_be_empty()
            expect(loc("#detail-text")).to_have_value("")
            expect(loc("#note")).not_to_contain_text(place)
            loc("#pharma-mode").click()
            expect(loc("#evidence-open")).to_be_hidden()
            expect(loc("#record-status")).to_have_text("Unreviewed")
            loc("#training-mode").click()
            compare(page)
            expect(loc("#ai-open")).to_be_hidden()
            expect(loc("#copy")).to_be_hidden()
            page.evaluate("navigator.clipboard.writeText = async s => { window.copied = s; }")
            page.evaluate("document.querySelector('#copy').onclick()")
            assert not page.evaluate("window.copied")
            assert not page.evaluate("document.dispatchEvent(new Event('copy', {cancelable:true}))")
            loc("#export").click()
            expect(loc("#download-name")).to_have_text("reviewed-medgemma.jsonl")
            expect(loc("#download-confirm")).to_be_disabled()
            loc("#download-safe").check()
            loc("#download-dialog .dismiss").last.click()
            loc("#export").click()
            expect(loc("#download-confirm")).to_be_disabled()
            loc("#download-safe").check()
            with page.expect_download() as event:
                loc("#download-confirm").click()
            note = json.loads(event.value.path().read_bytes())["conversations"][1]["content"]
            assert all(value not in note for value in ("SYN-071", "94", "keeper", "ferry", "hamlet"))
            assert "<PRIVATE>" in note and "500 mg twice daily" in note and timeline in note
            loc("#audit-nav").click()
            loc("#audit .audit-header button").click()
            expect(loc("#download-confirm")).to_be_disabled()
            loc("#download-safe").check()
            with page.expect_download() as audit:
                loc("#download-confirm").click()
            report = json.loads(audit.value.path().read_bytes())
            assert report["hospital_mode"] and report["approvals"][0]["final_edits"] == ["redact"]
            assert report["approvals"][0]["risk_checks_completed_for"] == ["notes"]
            assert "ferry" not in str(report) and "SYN-071" not in str(report)
            loc("#review-nav").click()
            loc("#mobile-clear:visible, #clear:visible").first.click()
            expect(loc("#clear-dialog")).to_contain_text("saved audit reports")
            loc("#confirm-clear").click()
            assert "ferry" not in loc("body").text_content()
            assert event.value.path().exists()
        finally:
            browser.close()
            server.shutdown()
            worker.join(timeout=5)


def test_ten_local_review_languages_and_image_ocr(monkeypatch):
    from src import ui
    from src.languages import LANGUAGES

    selected = []
    extract = ui.extract

    def image_import(payload, suffix, scrubber, language, **options):
        if suffix == ".png":
            selected.append(language)
            return extract(b"MRN: DEMO-08 500 mg\nThe patient lives in the hamlet near the ferry. No rash. Review in 48 hours.",
                           ".txt", scrubber, language, **options)
        return extract(payload, suffix, scrubber, language, **options)

    monkeypatch.setattr(ui, "extract", image_import)
    with playwright.sync_playwright() as runtime, ReviewServer(
            0, Scrubber(), "eng+hin", hospital_mode=True) as server:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Chromium to exercise the language selector.")
        browser = runtime.chromium.launch(executable_path=executable)
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            base = f"http://127.0.0.1:{server.server_port}"
            loc, expect = page.locator, playwright.expect
            page.goto(base)
            page.set_default_timeout(8000)
            expect(loc("#review-language option")).to_have_count(10)
            expect(loc("#ocr-language option")).to_have_count(11)
            loc(".import-open").first.click()
            loc("#ocr-language").select_option("ur")
            loc("#files").set_input_files(dict(name="sample.png", mimeType="image/png", buffer=b"mock"))
            expect(loc("#note")).to_contain_text("the hamlet near the ferry")
            assert selected == ["urd"]
            assert page.request.post(base + "/api/extract/png", data=b"mock",
                                     headers={"X-Wardnote-Request": "review", "X-Wardnote-OCR": "other"}).status == 422
            assert selected == ["urd"]
            for code, pack in LANGUAGES.items():
                loc("#review-language").select_option(code)
                expect(loc("#hospital-title-policy")).to_have_text(pack["hospital"])
                words = pack["decisions"]
                expect(loc("#resolve-open")).to_have_text(words["resolve"])
                loc("#resolve-open").click()
                expect(loc("#resolve-title")).to_have_text(words["resolve"])
                expect(loc("#resolve-items option[value=clinical]")).to_have_text(words["keep"])
                expect(loc("#resolve-items option[value=mask]")).to_have_text(words["mask"])
                assert loc("#resolve-dialog").evaluate("d => d.scrollWidth <= d.clientWidth"), code
                if code == "en":
                    loc("#resolve-items select").select_option("clinical")
                    loc("#resolve-apply").click()
                    expect(loc("#note")).to_contain_text("500 mg")
                else:
                    loc("#resolve-dialog .dismiss").last.click()
                expect(loc("#approve")).to_contain_text(words["compare"])
                loc("#approve").click()
                expect(loc("#risk-checks")).to_have_attribute("dir", pack["dir"])
                expect(loc(".risk-review h3")).to_have_text(pack["title"])
                expect(loc("#risk-checks label")).to_have_text(list(pack["checks"].values()))
                expect(loc("#compare-confirm")).to_be_disabled()
                expect(loc("#compare-source")).to_contain_text("No rash.")
                loc("#detail-text").fill("not in the note")
                expect(loc("#detail-status")).to_have_text(words["missing"])
                loc("#detail-text").fill("No rash.")
                expect(loc("#detail-status")).to_have_text(words["single"])
                assert loc("#compare-dialog").evaluate("d => d.scrollWidth <= d.clientWidth"), code
                if code == "ar":
                    loc("#detail-text").fill("the hamlet near the ferry")
                    loc("#detail-action").select_option("area")
                    loc("#detail-apply").click()
                    expect(loc("#compare-output")).to_contain_text(pack["replacements"]["area"])
                loc("#compare-dialog .dismiss").last.click()
            loc("#review-language").select_option("en")
            expect(loc("#note")).to_contain_text(LANGUAGES["ar"]["replacements"]["area"])
            compare(page)
            expect(loc("#export")).to_be_enabled()
        finally:
            browser.close()
            server.shutdown()
            worker.join(timeout=5)
