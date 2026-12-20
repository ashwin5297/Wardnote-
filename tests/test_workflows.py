"""Synthetic-only tests for the private, in-tab shift workspace."""
from pathlib import Path
import shutil
import threading

import pytest

from src.scrubber import Scrubber
from src.ui import ReviewServer

pw = pytest.importorskip("playwright.sync_api")
expect = pw.expect
NOTE = ("Patient name: Fiction Example\nMRN: EX-09\n"
        "No fever. Continue the current treatment and arrange outpatient follow-up.")


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as runtime:
        executable = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(executable).is_file():
            pytest.skip("Install Chromium for workflow tests.")
        b = runtime.chromium.launch(executable_path=executable)
        yield b
        b.close()


@pytest.fixture
def page(browser):
    with ReviewServer(0, Scrubber(), "eng", hospital_mode=True) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        p = browser.new_page()
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))
        try:
            p.goto(f"http://127.0.0.1:{server.server_port}")
            p.set_default_timeout(7000)
            p.locator(".qitem").first.wait_for()
            yield p
            assert not errors
        finally:
            p.close()
            server.shutdown()
            worker.join(timeout=3)


def button(container, name):
    return container.get_by_role("button", name=name, exact=True)


def tab(page, name):
    page.locator(".wf-section").filter(has_text=name).click()


def fields(page, **values):
    for key, value in values.items():
        item = page.locator(f'#flow-dialog [name="{key}"]')
        if isinstance(value, bool):
            item.set_checked(value)
        else:
            item.fill(value)


def submit(page, name):
    button(page.locator("#flow-dialog"), name).click()


def verify(page, **override):
    button(page.locator(".wf-context"), "Verify identity").click()
    fields(page, **dict({"id": "EX-09", "name": "Fiction Example", "independent": True}, **override))
    submit(page, "Check identity")
    expect(page.locator("#flow-dialog")).to_be_hidden()


def unlock(page):
    start = button(page, "Open private workspace")
    expect(start).to_be_disabled()
    page.get_by_label("I confirm all imported records in this demo are fictional.").check()
    start.click()


def load(page, note=NOTE, **identity):
    page.locator(".import-open").first.click()
    page.locator("#paste-tab").click()
    page.locator("#pasted").fill(note)
    page.locator("#extract-paste").click()
    expect(page.locator("#import-dialog")).to_be_hidden()
    page.locator("#flow-nav").click()
    expect(page.locator("#workflows")).not_to_contain_text("Fiction Example")
    unlock(page)
    verify(page, **identity)


def test_source_queue_amendment_history_and_identity_hold(page):
    loc = page.locator
    # A discrepancy must revoke even a previously approved training example.
    loc("#approve").click()
    for box in loc("#compare-dialog input[type=checkbox]").all():
        box.check()
    loc("#compare-confirm").click()
    expect(loc("#export")).to_be_enabled()
    loc("#flow-nav").click()
    expect(loc(".wf-section")).to_have_count(10)
    expect(loc(".exportbar")).to_be_hidden()
    expect(loc(".wf-item")).to_have_count(2)
    first = loc(".wf-item").first
    expect(first).to_contain_text("Priority review")
    expect(first).to_contain_text("Needs verification")
    first.locator(".wf-link").first.click()
    expect(loc("#flow-dialog mark")).to_contain_text("Amended report")
    submit(page, "Close")
    button(first, "Assign & review").click()
    fields(page, owner="Night team", action="Check report", due="2020-04-03T12:00", note="Notified", confirm=True)
    submit(page, "Mark available")
    expect(loc(".wf-error")).to_contain_text("identity")
    submit(page, "Save assignment")
    expect(loc(".wf-metric").nth(2)).to_contain_text("1")
    verify(page, id="DEMO-2048", name="Meera Patil")
    button(first, "Update").click()
    fields(page, note="Latest version located", confirm=True)
    submit(page, "Mark available")
    button(first, "Update").click()
    fields(page, note="Correction checked", confirm=True)
    submit(page, "Mark reviewed")
    button(first, "Update").click()
    fields(page, note="Responsible clinician informed", confirm=True)
    submit(page, "Mark action recorded")
    expect(loc(".wf-metric").nth(2)).to_contain_text("0")
    button(page, "History").click()
    expect(loc("#flow-dialog")).to_contain_text("Correction checked")
    submit(page, "Close")
    button(loc(".wf-item").last, "Record amendment").click()
    fields(page, text="Second amendment needs a new read-back", sameReport=True)
    submit(page, "Add for fresh review")
    expect(first).to_contain_text("Unassigned")
    expect(first).to_contain_text("Amendment")
    expect(first).to_contain_text("Priority review")
    expect(first).to_contain_text("Needs verification")
    button(first, "View superseded report").click()
    expect(loc("#flow-dialog")).to_contain_text("Superseded")
    expect(loc("#flow-dialog")).to_contain_text("Correction checked")
    submit(page, "Close")
    tab(page, "Identity")
    button(page, "Compare identifiers").click()
    fields(page, patient="DEMO-2048", labelId="DEMO-2048", order="A-01", sample="A-01",
           result="A-02", resultId="DEMO-2048", second=True)
    submit(page, "Compare")
    expect(loc(".wf-stop")).to_contain_text("mismatch")
    page.locator("#review-nav").click()
    for name in ["copy", "export", "approve", "ai-open"]:
        expect(loc("#" + name)).to_be_disabled()
    expect(loc("#record-status")).to_have_text("Identity hold")
    loc("#flow-nav").click()
    verify(page, id="DEMO-2048", name="Meera Patil", correction="Lab resolved the discrepancy.")
    expect(loc(".wf-stop")).to_have_count(0)
    loc("#review-nav").click()
    expect(loc("#export")).to_be_disabled()


def test_private_digest_handovers_and_discharge_do_not_leave_tab(page):
    pin = "No falls were reported."
    load(page, NOTE + "\n" + pin + "\n" + pin + "\n<img src=x onerror=alert(1)>")
    loc = page.locator
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    tab(page, "Chart digest")
    loc(".wf-search").fill("falls")
    expect(loc(".wf-main")).to_contain_text("2 occurrences")
    button(page, "Pin to handover").click()
    button(page, "Track line").click()
    loc('#flow-dialog [name="kind"]').select_option("handover")
    fields(page, owner="Shift lead", action="Check home risk", due="2090-02-01T18:00")
    submit(page, "Track item")
    expect(loc(".wf-main")).to_contain_text("Check home risk")
    tab(page, "Chart digest")
    expect(loc("#workflows img")).to_have_count(0)
    tab(page, "Medicines")
    button(page, "Add medicine").click()
    fields(page, drug="Example tablet", home="10 mg daily", admission="Held", discharge="5 mg daily",
           reviewer="Pharmacist", reason="Reviewed with treating team", checked=True)
    submit(page, "Save medicine")
    expect(loc(".wf-error")).to_contain_text("allergies")
    fields(page, checked=False)
    submit(page, "Save medicine")
    expect(loc(".wf-main")).to_contain_text("Lists differ")
    tab(page, "Discharge plan")
    expect(button(page, "Review plan")).to_be_disabled()
    tab(page, "Medicines")
    button(page, "Review allergies").click()
    fields(page, allergy="Fictional allergy checked with pharmacist", verified=True)
    submit(page, "Record review")
    button(page, "Edit medicine").click()
    fields(page, checked=True)
    submit(page, "Save medicine")
    tab(page, "Discharge plan")
    button(page, "Review plan").click()
    fields(page, changes="Dose change discussed", warnings="Patient has warning list",
           follow="Clinic in 48 hours", contact="Team to call", lists=True, teach=True)
    submit(page, "Record teach-back")
    expect(loc(".wf-main")).to_contain_text("Recorded ·")
    tab(page, "Handover")
    expect(loc(".wf-main")).to_contain_text(pin)
    button(page, "Record handover").click()
    fields(page, sender="Day team", receiver="Night team", situation="Observation", background="Post-procedure",
           assessment="Review complete", recommendation="Monitor", readback=True)
    submit(page, "Record read-back")
    expect(loc(".wf-main")).to_contain_text("Night team")
    tab(page, "Infection control")
    button(page, "Add precaution or device").click()
    fields(page, title="Device indication review", owner="Nurse A", action="Review line",
           due="2090-01-01T10:00")
    submit(page, "Add item")
    tab(page, "Handover")
    expect(loc(".wf-main")).to_contain_text("Device indication review")
    expect(loc(".wf-main")).to_contain_text("Changed · recheck required")
    tab(page, "Discharge plan")
    expect(loc(".wf-main")).to_contain_text("Changed · recheck required")
    assert not requests
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0
    loc("#review-nav").click()
    expect(loc("#workflows")).to_be_empty()
    expect(loc("#export")).to_be_disabled()
    loc("#flow-nav").click()
    unlock(page)
    button(page, "Clear session").click()
    loc("#confirm-clear").click()
    expect(loc("#workflows")).to_contain_text("Start a private review")
    for secret in ["Nurse A", "Example tablet", "Fiction Example", "Night team"]:
        assert secret not in loc("body").text_content()


def test_mobile_observations_consults_and_separate_records(page):
    page.set_viewport_size({"width": 390, "height": 844})
    load(page)
    loc = page.locator
    tab(page, "Observations")
    for time, value in [("2024-05-02T14:00", "102"), ("2024-05-02T11:00", "80")]:
        button(page, "Enter observations").click()
        fields(page, time=time, hr=value, urgent=True, owner="Team C", action="Review",
               due="2024-05-02T15:00")
        submit(page, "Save & track review")
    expect(loc(".wf-main table")).to_contain_text("102 (+22)")
    tab(page, "Handover")
    expect(button(page, "Record handover")).to_be_disabled()
    expect(loc(".wf-main")).to_contain_text("Pulse 102 bpm")
    tab(page, "Tests & consults")
    button(page, "Track request").click()
    fields(page, title="Consultation", owner="Team D", action="Review response", due="2024-05-02T15:00")
    submit(page, "Add item")
    for status in ["scheduled", "performed", "response reviewed"]:
        button(page, "Update").click()
        fields(page, note="Confirmed in original", confirm=True)
        submit(page, "Mark " + status)
    expect(loc(".wf-main")).to_contain_text("0 open")
    loc(".import-open").first.click()
    loc("#paste-tab").click()
    loc("#pasted").fill(NOTE.replace("EX-09", "EX-20"))
    loc("#extract-paste").click()
    expect(loc("#import-dialog")).to_be_hidden()
    unlock(page)
    verify(page, id="EX-20")
    tab(page, "Records")
    expect(loc(".wf-main")).to_contain_text("Separate record")
    loc(".wf-search").fill("EX-09")
    expect(button(page, "Open record")).to_have_count(1)
    tab(page, "Observations")
    expect(loc(".wf-main table")).to_have_count(0)
    loc(".wf-metric").nth(2).click()
    expect(loc("#flow-dialog")).to_contain_text("Team C")
    button(loc("#flow-dialog"), "Go to record").first.click()
    expect(loc(".wf-main table")).to_contain_text("102 (+22)")
    for i in range(10):
        loc(".wf-section").nth(i).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_linking_and_duplicate_accession_are_independent_of_name_alone(page):
    # Exercise the same client model served by the local application.
    outcome = page.evaluate("""() => {
      const make = id => Clinical.chart({parts: [], tail: "Name: Fiction Example\\nMRN: " + id, privacy_hints: []});
      const a = make("001"), b = make("001"), c = make("002");
      const verify = (item, id) => Clinical.identify(item, {id, name:"Fiction Example", independent:true, issuer:"Demo clinic"});
      const before = Clinical.linked(a, b);
      verify(a, "001"); verify(b, "001"); verify(c, "002");
      if (Clinical.linked(a, b)) throw Error("A pair check is required");
      if (!Clinical.requiresIndex(a,b)) throw Error("No source issuer supplied");
      Clinical.verifyPair(a, b, {first:"SYN-INDEX", second:"SYN-INDEX", confirm:true});
      const matched = Clinical.linked(a, b), separate = Clinical.linked(a, c);
      for (const [item, id] of [[a,"001"],[c,"002"]])
        Clinical.specimen(item, {patient:id, labelId:id, order:"ABC", sample:"ABC", second:true}, [a,b,c]);
      verify(b, "1");
      return [before, matched, separate, a.specimens.length, c.specimens.length,
        Boolean(c.hold), Boolean(b.hold), Clinical.linked(a,b)];
    }""")
    assert outcome == [False, True, False, 1, 0, True, True, False]


def test_masking_tags_cannot_establish_patient_identity(page):
    page.locator("#flow-nav").click()
    button(page, "Verify identity").click()
    fields(page, id="<UHID>", name="<PERSON>", independent=True)
    submit(page, "Check identity")
    expect(page.locator(".wf-error")).to_contain_text("placeholders")
    expect(page.locator(".wf-context")).to_contain_text("Identity unchecked")


def test_active_precaution_and_clock_invalidate_old_readback(page):
    result = page.evaluate("""() => {
      const C = Clinical;
      const c = C.chart({parts: [], tail: "Isolation: contact precautions", privacy_hints: []});
      C.identify(c, {id:"001", name:"Fiction Example", independent:true});
      const item = c.tasks[0], due = Date.now()+60000;
      const action = {owner:"Night team", action:"Recheck", due, note:"Source checked", confirm:true};
      C.update(c,item,action,true);
      C.update(c,item,action,true);
      const active = !C.closed(item);
      C.confirm(c,{sender:"Day", receiver:"Night", situation:"Pending", background:"Reviewed",
        assessment:"Checked", recommendation:"Review due", readback:true},false);
      const before = C.currentSignoff(c,c.handover);
      const old = Date.now;
      try {
        Date.now = () => due + 1;
        const after = C.currentSignoff(c,c.handover), overdue = C.overdue(item);
        C.update(c,item,{...action, ended:true},true);
        return [active, before, after, overdue, C.closed(item), C.open(c).length];
      } finally { Date.now = old; }
    }""")
    assert result == [True, True, False, True, True, 0]


def test_no_implicit_priority_acknowledgment_or_silent_cancellation(page):
    load(page, NOTE + "\nCritical result: urgent amended report.\nPending blood culture.")
    first = page.locator(".wf-item").first
    expect(page.locator(".wf-item")).to_have_count(2)
    button(first, "Assign & review").click()
    fields(page, owner="Team C", action="Contact clinician", due="2090-01-01T08:00",
           note="Not reviewed yet")
    submit(page, "Save assignment")
    button(page.locator(".wf-item").last, "Not applicable").click()
    fields(page, reviewer="Team D", reason="Confirmed duplicate", confirm=True)
    submit(page, "Record exception")
    expect(page.locator(".wf-main")).to_contain_text("Confirmed duplicate")
    tab(page, "Handover")
    expect(button(page, "Record handover")).to_be_disabled()
    expect(page.locator(".wf-main")).to_contain_text("Record the response")
    button(page, "Review item").click()
    fields(page, note="Located report", confirm=True)
    submit(page, "Mark available")
    expect(button(page, "Record handover")).to_be_disabled()
    button(page, "Review item").click()
    fields(page, note="Read back with clinician", confirm=True)
    submit(page, "Mark reviewed")
    expect(button(page, "Record handover")).to_be_enabled()
    expect(page.locator(".wf-main")).to_contain_text("Read back with clinician")
    tab(page, "Results")
    expect(first).to_contain_text("Reviewed")


def test_no_combined_history_without_a_verified_facility_and_pair(page):
    loc = page.locator
    load(page, "Facility: North Hospital\n" + NOTE + "\nOutside report: unique prior therapy.", issuer="North Hospital")
    loc(".import-open").first.click()
    loc("#paste-tab").click()
    loc("#pasted").fill("Hospital: South Hospital\n" + NOTE)
    loc("#extract-paste").click()
    expect(loc("#import-dialog")).to_be_hidden()
    unlock(page)
    verify(page)
    tab(page, "Records")
    expect(button(page, "Verify record pair")).to_have_count(0)
    expect(loc(".wf-main")).not_to_contain_text("Compare treatment history")
    verify(page, issuer="South Hospital")
    loc(".wf-search").fill("unique prior therapy")
    expect(loc(".wf-main")).to_contain_text("Separate record")
    expect(loc(".wf-main")).not_to_contain_text("unique prior therapy")
    expect(loc(".wf-main")).not_to_contain_text("Compare treatment history")
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    button(page, "Verify record pair").click()
    expect(loc("#flow-dialog")).to_contain_text("North Hospital")
    expect(loc("#flow-dialog")).to_contain_text("South Hospital")
    for first, second in [("EX-09", "EX-09"), ("ex09", "ex09"), ("<UHID>", "<UHID>"), ("INDEX-A", "INDEX-B")]:
        fields(page, first=first, second=second, confirm=True)
        submit(page, "Confirm pair")
        expect(loc(".wf-error")).to_contain_text("independent patient index key")
    fields(page, first="INDEX-SYN-732", second="INDEX-SYN-732", confirm=True)
    submit(page, "Confirm pair")
    loc(".wf-main summary").filter(has_text="Compare treatment history").click()
    expect(loc(".wf-main .wf-source")).to_contain_text("unique prior therapy")
    expect(loc("body")).not_to_contain_text("INDEX-SYN-732")
    button(page, "Remove comparison").click()
    expect(loc(".wf-main")).not_to_contain_text("Compare treatment history")
    expect(loc(".wf-main")).not_to_contain_text("unique prior therapy")
    assert not requests
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0


def test_pair_checks_are_nontransitive_and_cannot_clear_specimen_conflicts(page):
    result = page.evaluate(r"""() => {
      const C = Clinical;
      const make = (issuer, id="001") => {
        const c = C.chart({parts:[], tail:"Facility: " + issuer, privacy_hints:[]});
        C.identify(c, {issuer,id,name:"Example Fiction",independent:true});
        return c;
      };
      const a=make("A"), b=make("B"), c=make("C","007"), d=make("A","1");
      const checked = {first:"SYN-INDEX",second:"SYN-INDEX",confirm:true};
      C.verifyPair(a,b,checked);
      C.verifyPair(b,c,checked);
      const links = [C.linked(a,b),C.linked(b,a),C.linked(b,c),C.linked(a,c),C.linkable(a,d)];
      for (const chart of [a,b]) C.specimen(chart,
        {patient:"001",labelId:"001",order:"123",sample:"123",second:true},[a,b,c]);
      const blocked = Boolean(b.hold) && !C.linked(a,b);
      C.identify(b,{id:"001",name:"Example Fiction",issuer:"B",independent:true,correction:"Checked"});
      const cleared = !C.linked(a,b) && !C.linked(b,c);
      C.verifyPair(a,b,checked);
      C.identify(a,{id:"001",name:"Example Fiction",issuer:"A",independent:true});
      const revoked = !C.linked(b,a);
      C.identify(a,{id:"001",name:"Example Fiction",issuer:"B",independent:true});
      return {links,blocked,cleared,revoked,conflict:Boolean(a.hold)};
    }""")
    assert result == {"links": [True, True, True, False, False], "blocked": True,
                      "cleared": True, "revoked": True, "conflict": True}


def test_ihc_verification_is_separate_from_assignment_and_review(page):
    loc = page.locator
    load(page, NOTE + "\nIHC pending\nPathology: Immunohistochemistry not yet performed")
    expect(loc(".wf-item")).to_have_count(2)
    for item in loc(".wf-item").all():
        expect(item).to_contain_text("Needs verification")
        expect(item).not_to_contain_text("Available")
    first = loc(".wf-item").first
    button(first, "Assign & review").click()
    fields(page, owner="Team A", action="Check lab system", due="2090-02-01T18:00")
    submit(page, "Mark available")
    expect(loc(".wf-error")).to_contain_text("actual outcome")
    submit(page, "Save assignment")
    expect(first).to_contain_text("Needs verification")
    loc(".wf-metric").first.click()
    expect(loc("#flow-dialog")).to_contain_text("Needs verification")
    submit(page, "Close")
    button(first, "Update").click()
    fields(page, note="No report yet", confirm=True)
    submit(page, "Mark pending")
    expect(first.locator(".wf-tag").first).to_have_text("Pending")
    button(first, "Update").click()
    fields(page, note="Report just received", confirm=True)
    submit(page, "Mark available")
    expect(first.locator(".wf-tag").first).to_have_text("Available")
    tab(page, "Handover")
    expect(loc(".wf-main")).to_contain_text("Verify the status")
    expect(button(page, "Record handover")).to_be_disabled()


def test_superseded_report_removed_from_open_work_and_pins(page):
    loc = page.locator
    original = "Pathology: preliminary fictional report"
    load(page, NOTE + "\n" + original)
    tab(page, "Chart digest")
    loc(".wf-search").fill("preliminary")
    button(page, "Pin to handover").click()
    tab(page, "Results")
    button(page, "Assign & review").click()
    fields(page, owner="Old team", action="Old action", due="2020-01-01T12:00",
           note="First version located", confirm=True)
    submit(page, "Mark available")
    button(page, "Record amendment").click()
    fields(page, text="Updated finding")
    submit(page, "Add for fresh review")
    expect(loc("#flow-dialog")).to_be_visible()
    fields(page, sameReport=True)
    submit(page, "Add for fresh review")
    expect(loc(".wf-main")).to_contain_text("1 open · 0 closed")
    expect(loc(".wf-archive")).to_contain_text("Superseded reports · 1")
    loc(".wf-archive summary").click()
    expect(loc(".wf-archive .wf-item")).to_contain_text("Superseded")
    expect(button(loc(".wf-archive"), "Record amendment")).to_have_count(0)
    button(loc(".wf-archive"), "History").click()
    expect(loc("#flow-dialog")).to_contain_text("Old team")
    expect(loc("#flow-dialog")).to_contain_text(original)
    submit(page, "Close")
    loc(".wf-metric").first.click()
    expect(loc("#flow-dialog")).not_to_contain_text(original)
    expect(loc("#flow-dialog")).to_contain_text("Updated finding")
    expect(loc("#flow-dialog")).to_contain_text("Needs verification")
    submit(page, "Close")
    tab(page, "Chart digest")
    loc(".wf-search").fill("preliminary")
    expect(button(page, "Pin to handover")).to_be_disabled()
    expect(button(page, "Track line")).to_be_disabled()
    tab(page, "Handover")
    expect(loc(".wf-main")).not_to_contain_text(original)
    expect(loc(".wf-main")).not_to_contain_text("Old team")
    expect(loc(".wf-main")).to_contain_text("Updated finding")
    expect(button(page, "Record handover")).to_be_disabled()
    page.reload(wait_until="domcontentloaded", timeout=30000)
    loc(".qitem").first.wait_for()
    loc("#flow-nav").click()
    expect(loc("#workflows")).to_contain_text("Demo only")
    expect(loc("#workflows")).not_to_contain_text("Updated finding")


def test_amendments_do_not_inherit_acknowledgment_or_allow_branches(page):
    result = page.evaluate(r"""() => {
      const C = Clinical;
      const c=C.chart({parts:[], tail:"Critical result: pathology version 1",privacy_hints:[]});
      const t=c.tasks[0];
      const data={owner:"A",action:"Review",note:"Confirmed",confirm:true,due:Date.now()+100000};
      const rejected = fn => {try { fn(); } catch { return true; } return false;};
      const noIdentity = rejected(()=>C.amend(c,t,"V2"));
      C.identify(c,{id:"001",name:"Example Fiction",independent:true});
      const noBypass = rejected(()=>C.update(c,t,{...data,resultStatus:"Reviewed"},true));
      C.update(c,t,{...data,resultStatus:"Available"},true);
      const waiting = C.blockers(c,false).length > 0;
      C.update(c,t,data,true);
      C.confirm(c,{sender:"A",receiver:"B",situation:"Test",background:"Test",assessment:"Checked",
        recommendation:"Observe",readback:true},false);
      C.amend(c,t,"Version 2");
      const v2=C.open(c)[0];
      const fresh = !v2.response && !v2.owner && !v2.due && !v2.history.length && v2.urgent
        && !C.currentSignoff(c,c.handover) && !C.overdue(t) && C.closed(t);
      const guarded = [()=>C.amend(c,t,"Branch"),()=>C.update(c,t,data,true),
        ()=>C.dismiss(c,t,{reviewer:"B",reason:"Old",confirm:true})].every(rejected);
      C.amend(c,v2,"Version 3");
      const v3=C.open(c)[0];
      return {noIdentity,noBypass,waiting,fresh,guarded,
        states:c.tasks.map(C.status),open:C.open(c).length,
        history:v3.previous.previous===t && t.history.at(-1).status==="Superseded"};
    }""")
    assert result == dict(noIdentity=True, noBypass=True, waiting=True, fresh=True, guarded=True,
                          states=["Needs verification", "Superseded", "Superseded"], open=1, history=True)


def test_same_issuer_pair_requires_each_record_and_an_explicit_check(page):
    result = page.evaluate(r"""() => {
      const C = Clinical;
      const create = (extra="") => {
        const c = C.chart({parts:[], privacy_hints:[],
          tail:"Name: Fiction Example | MRN: 001 | Issuing facility: Demo A" + extra});
        C.identify(c, {id:"001",name:"Fiction Example",issuer:"Demo A",independent:true});
        return c;
      };
      const a=create(), b=create(), conflict=create(" | Hospital: Demo B");
      const initial=C.linked(a,b);
      C.verifyPair(a,b,{confirm:true});
      return [initial,C.linked(a,b),C.linkable(a,conflict),Boolean(conflict.hold)];
    }""")
    assert result == [False, True, False, True]
