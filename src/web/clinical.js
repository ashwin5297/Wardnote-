"use strict";
// Shift work is private source material, separate from the review/export schema.
// The model holds no references to browser storage, the network or approvals.
const Clinical = (() => {
  const workflows = {
    records: ["Records", "Find outside reports and prior treatment without combining charts."],
    results: ["Results", "Source lines are unverified. Check the latest lab report before setting a status. Record review and follow-up separately."],
    handover: ["Handover", "Review open work together. Record the receiving team's read-back here."],
    meds: ["Medicines", "Compare home, admission and discharge lists. Check allergies and explain differences."],
    vitals: ["Observations", "Review changes in context. Escalate concerns through the hospital's urgent response system."],
    orders: ["Tests & consults", "Follow the request through completion and review of the response."],
    identity: ["Identity & samples", "Compare two identifiers against an independent source before linking any work."],
    digest: ["Chart digest", "Find repeated lines and pin exact wording for handover. Always check the surrounding note."],
    discharge: ["Discharge plan", "Check medication changes, warning signs, follow-up and who will act on pending work."],
    infection: ["Infection control", "Communicate transmission precautions and assign device checks with a next review time."],
  };
  // A cue is an invitation to check a whole source line. It never asserts
  // clinical truth, completes a task or infers a safe/normal observation.
  const tracks = {
    records: ["Requested", "Received", "History reviewed"],
    results: ["Needs verification", "Pending", "Available", "Reviewed", "Action recorded"],
    handover: ["Open", "Accepted", "Completed"],
    vitals: ["Review needed", "Response recorded", "Reassessed"],
    orders: ["Requested", "Scheduled", "Performed", "Response reviewed"],
    infection: ["Review needed", "Communicated", "Reassessed"],
  };
  const cues = {
    records: /\b(?:outside|external|prior|referring|previous)\s+(?:report|treatment|history|records?|summary|hospital)\b/i,
    results: /\b(?:i\.?h\.?c|immuno[-\s]?histochem(?:istry|ical)|pending (?:blood |urine |sputum )?(?:lab|test|result|culture)s?|(?:culture|lab|test|report|result)s? (?:is |are )?pending|(?:corrected|amended|revised|critical|abnormal) (?:lab|test|value|result|report)s?|awaiting (?:the )?(?:final )?(?:results?|report))\b|^(?:critical\b|amended\b|(?:labs?|results?|laboratory|pathology|radiology)\s*[:：])/i,
    vitals: /\b(?:deteriorat(?:ed|ing|ion)|rapid response|worsening (?:vitals?|breathlessness|observations)|unstable vitals?|falling (?:saturation|blood pressure)|rising oxygen requirement)\b|^(?:vitals?|observations?|spo2|bp|heart rate|respiratory rate)\s*[:：]/i,
    orders: /\b(?:consult(?:ation)?|referral|imaging|procedure|scan|test|investigation|x-ray|ct|mri|ultrasound)\s+(?:is )?(?:requested|ordered|booked|scheduled|awaited|pending)|^(?:order|consult|referral)\s*[:：]/i,
    infection: /\b(?:isolation|precautions|urinary catheter|central line|picc|foley|ventilator|infection control)\b/i,
    handover: /^(?:handover|handoff|to do|outstanding|pending task)\s*[:：]/i,
    meds: /\b(?:allerg\w*|medications?|drug|medicine|adverse reaction|mg|mcg|tablet|capsule|insulin|prescribed|dose|penicillin)\b|दवा|औषध|एलर्जी/i,
    discharge: /\b(?:discharge\w*|follow[- ]?up|return if|warning signs?|red flags?|outpatient review|safety net)\b/i,
  };
  const priority = /\b(?:critical|urgent|amended|corrected|revised|rapid response|deteriorat\w*|worsening|falling|unstable)\b/i;
  const measurements = [
    ["hr", "Pulse", "bpm"], ["rr", "Respirations", "/min"], ["spo", "SpO₂", "%"],
    ["sys", "Systolic", "mmHg"], ["dia", "Diastolic", "mmHg"], ["temp", "Temperature", "°C"],
  ];
  function requireThat(test, message) {
    if (!test) throw new Error(message);
  }
  const same = (a, b) => a.trim().normalize("NFC") === b.trim().normalize("NFC");
  // Do not treat masking tags, empty labels or common unknown-value markers
  // as evidence that two sources describe the same person or specimen.
  const identifier = value => Boolean(value && /[\p{L}\p{N}]/u.test(value)
    && !/^(?:<[^>]+>|\[[^\]]+\]|unknown|none|null|n\/?a|not (?:known|recorded|available)|redacted|anonymous|x{2,})$/i.test(value.trim()));
  function newItem(kind, title, urgent, line = 0) {
    return {kind, title, urgent, line, stage: 0, owner: "", action: "", due: 0, history: []};
  }
  function chart(row) {
    const source = row.parts.map(([a, b]) => a + b).join("") + row.tail;
    const lines = [], distinct = new Map(), tasks = [], hints = {meds: [], discharge: []};
    const ids = new Set(), names = new Set(), facilities = new Set();
    for (const [key, v] of row.privacy_hints) {
      if (key === "UHID") ids.add(v.trim());
      if (key === "PERSON") names.add(v.trim());
    }
    source.split(/\r?\n/).forEach((value, i) => {
      const text = value.trim();
      if (!text) return;
      const line = {text, number: i + 1};
      lines.push(line);
      if (!distinct.has(text)) distinct.set(text, []);
      distinct.get(text).push(line.number);
      // Headings are discrepancy checks only. A treating facility or a filename
      // cannot establish the issuer of a local chart number.
      for (const field of text.split(/[|;\t]/)) {
        const value = field.trim();
        const id = value.match(/^(?:UHID|MRN|patient id|hospital id|रोगी आईडी)\s*[:：=#]\s*(.+)/i);
        const name = value.match(/^(?:patient name|name|नाम|नाव|रुग्णाचे नाव)\s*[:：=]\s*(.+)/i);
        const facility = value.match(/^(?:issuing facility|facility|hospital|mrn issuer|assigning authority|hospital name)\s*[:：=]\s*(.+)/i);
        if (id) ids.add(id[1].trim());
        if (name) names.add(name[1].trim());
        if (facility) facilities.add(facility[1].trim().normalize("NFC"));
      }
      for (const [kind, pattern] of Object.entries(cues)) {
        if (!pattern.test(text)) continue;
        if (hints[kind]) hints[kind].push(line);
        // Repeated reports may be different events. Only the digest folds duplicates.
        else tasks.push(newItem(kind, text, priority.test(text), line.number));
      }
    });
    return {source, lines, distinct, hints, tasks, ids, names, facilities, identity: null, hold: "",
      specimens: [], observations: [], meds: [], allergy: "", pins: new Set(),
      plan: null, handover: null, events: [], version: 0};
  }

  function log(c, message) {
    c.version++;
    c.events.push({message, time: Date.now()});
  }
  const verified = c => Boolean(c.identity && !c.hold);
  const status = t => t.superseded ? "Superseded" : t.dismissed ? "Not applicable" : tracks[t.kind][t.stage];
  const closed = item => Boolean(item.superseded || item.dismissed) || item.stage === tracks[item.kind].length - 1;
  const open = c => c.tasks.filter(t => !closed(t));
  const overdue = t => !closed(t) && t.due > 0 && t.due <= Date.now();
  const unassigned = t => !t.owner || !t.due || !t.action;
  const priorityOrder = (a, b) => Number(b.urgent) - Number(a.urgent)
    || Number(overdue(b)) - Number(overdue(a)) || (a.due || Infinity) - (b.due || Infinity);
  function hold(c, message) {
    c.hold = message;
    if (c.identity) c.identity.pairs = new WeakSet();
    log(c, "Identity hold · " + message);
  }
  function identify(c, data) {
    const {id, name, independent, correction} = data;
    const issuer = (data.issuer || "").trim();
    requireThat(independent && identifier(id) && identifier(name) && !same(id, name),
      "Check two different identifiers independently. Do not use placeholders.");
    requireThat(!issuer || (identifier(issuer) && !same(issuer, id) && !same(issuer, name)),
      "Use the verified issuing facility or leave it blank to keep this record separate.");
    if ([...c.ids].some(x => !same(x, id)) || [...c.names].some(x => !same(x, name))
        || issuer && [...c.facilities].some(x => !same(x, issuer))
        || c.identity && (!same(id, c.identity.id) || !same(name, c.identity.name)
          || issuer && c.identity.issuer && !same(issuer, c.identity.issuer))) {
      hold(c, "Patient details differ. Stop and check the original chart.");
      return;
    }
    requireThat(!c.hold || correction, "Resolve the discrepancy in the hospital system and document the check.");
    // New identity objects invalidate all prior pair checks, including on recheck.
    c.identity = {id, name, issuer, pairs: new WeakSet()};
    c.hold = "";
    log(c, "Two identifiers checked" + (correction ? " · " + correction : ""));
  }
  function linkable(a, b) {
    return Boolean(a !== b && verified(a) && verified(b) && a.identity.issuer && b.identity.issuer
      && same(a.identity.name, b.identity.name)
      && (!same(a.identity.issuer, b.identity.issuer) || same(a.identity.id, b.identity.id)));
  }
  function linked(a, b) {
    return linkable(a, b) && a.identity.pairs.has(b.identity) && b.identity.pairs.has(a.identity);
  }
  function requiresIndex(a, b) {
    // A typed issuer alone cannot turn two unlabelled imports into a same-site match.
    return !a.facilities.size || !b.facilities.size || !same(a.identity.issuer, b.identity.issuer);
  }
  function verifyPair(a, b, data) {
    requireThat(linkable(a, b) && data.confirm === true,
      "Verify both identities, issuing facilities and the exact record pair first.");
    // The external patient index is authoritative. Never persist its values
    // or infer a third link from two independently confirmed pairs.
    if (requiresIndex(a, b)) {
      const {first, second} = data;
      const comparable = v => v.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
      requireThat(identifier(first) && identifier(second) && same(first, second) && !/^0+$/.test(comparable(first))
        && [a.identity, b.identity].every(i => ![i.id, i.name, i.issuer].some(v => comparable(first) === comparable(v))),
        "Check the same independent patient index key for both records. Local identifiers are insufficient.");
    }
    a.identity.pairs.add(b.identity);
    b.identity.pairs.add(a.identity);
    for (const c of [a, b]) log(c, "History comparison verified for one pair");
  }
  function unlink(a, b) {
    requireThat(linked(a, b), "This comparison is no longer active.");
    a.identity.pairs.delete(b.identity);
    b.identity.pairs.delete(a.identity);
    for (const c of [a, b]) log(c, "History comparison removed");
  }
  function specimen(c, data, records) {
    requireThat(verified(c), "Verify the patient first.");
    const {patient, labelId, order, sample, result, resultId, second} = data;
    requireThat([patient, labelId, order, sample].every(identifier) && second
      && ((!result && !resultId) || (identifier(result) && identifier(resultId))),
      "Check both sources. If a result is present, enter both its patient ID and accession.");
    if (!same(patient, c.identity.id) || !same(labelId, patient) || !same(order, sample)
        || (result && (!same(order, result) || !same(resultId, patient)))) {
      hold(c, "Patient or accession mismatch. Stop and contact the responsible team.");
      return;
    }
    if (records.some(other => other !== c && other.specimens.some(s => same(s.order, order))
        && !(linked(c, other) && !requiresIndex(c, other)))) {
      hold(c, "Accession already checked on a different record. Verify with the laboratory.");
      return;
    }
    c.specimens.push({order, result, time: Date.now()});
    log(c, result ? "Specimen and result compared" : "Specimen compared · result not checked");
  }
  function add(c, data, line = 0) {
    requireThat(tracks[data.kind] && data.title, "Describe the work to track.");
    requireThat(!line || data.kind !== "results" || !c.tasks.some(t => t.superseded && t.title === data.title),
      "This source report was superseded. Review the latest amendment in Results.");
    const t = newItem(data.kind, data.title, data.urgent || priority.test(data.title), line);
    update(c, t, data);
    c.tasks.unshift(t);
  }
  function update(c, t, data, advance = false) {
    const {owner, action, due, note} = data;
    requireThat(!closed(t) && owner && action && Number.isFinite(due) && due > 0,
      "Enter the responsible person or team, next action and local review time.");
    if (advance) {
      requireThat(verified(c), "Resolve identity checks first.");
      requireThat(note && data.confirm, "Record the actual outcome and confirm it in the hospital system.");
    }
    const lastCheck = t.kind === "infection" && t.stage === 1 && advance;
    // An ongoing device or precaution must remain visible on every handover.
    const keepActive = lastCheck && !data.ended;
    let stage = t.stage + Number(advance && !keepActive);
    if (advance && t.kind === "results" && t.stage === 0) {
      requireThat(["Pending", "Available"].includes(data.resultStatus),
        "Verify whether the result is pending or available in the source system.");
      stage = tracks.results.indexOf(data.resultStatus);
    }
    const urgent = t.urgent || Boolean(data.urgent);
    if (urgent && !t.urgent) t.response = false;
    if (advance && (t.kind !== "results" || tracks.results[stage] === "Reviewed")) t.response = true;
    Object.assign(t, {owner, action, due, urgent, stage});
    const status = keepActive ? "Reassessed · active" : tracks[t.kind][stage];
    t.history.push({time: Date.now(), status, owner, action, due, note, confirmed: advance});
    log(c, workflows[t.kind][0] + " · " + status + " · " + owner);
  }
  function dismiss(c, t, data) {
    requireThat(verified(c) && !closed(t) && data.reviewer && data.reason && data.confirm,
      "Check identity and confirm why the item is no longer applicable.");
    t.dismissed = true;
    t.history.push({time: Date.now(), status: "Not applicable", owner: data.reviewer, note: data.reason});
    log(c, workflows[t.kind][0] + " · Not applicable · " + data.reviewer);
  }
  function amend(c, t, text) {
    requireThat(verified(c), "Verify identity before replacing a report.");
    requireThat(c.tasks.includes(t) && t.kind === "results" && !t.superseded && !t.dismissed
      && typeof text === "string" && text.trim(), "Select the current report and enter the correction.");
    const next = newItem("results", text.trim(), true);
    next.previous = t;
    t.superseded = true;
    t.history.push({time: Date.now(), status: "Superseded", note: "Replaced by a correction."});
    c.pins.delete(t.title);
    // A correction must be assigned and acknowledged independently.
    c.tasks.unshift(next);
    log(c, "Amended report added · fresh review needed");
  }
  function observe(c, data) {
    const values = {};
    for (const [key, label] of measurements) {
      if (!data[key]) continue;
      const n = Number(data[key]);
      requireThat(Number.isFinite(n) && n >= 0 && (key !== "spo" || n <= 100), "Check the value for " + label + ".");
      values[key] = n;
    }
    requireThat(Object.keys(values).length > 0, "Enter at least one measured value.");
    requireThat(("sys" in values) === ("dia" in values), "Enter both blood pressure readings.");
    const time = data.time;
    requireThat(Number.isFinite(time) && time > 0 && time <= Date.now(), "Use an actual observation time.");
    requireThat(!c.observations.some(x => x.time === time), "Check the time. That observation already exists.");
    const t = newItem("vitals", data.concern || "Review observations", data.urgent || priority.test(data.concern));
    update(c, t, data);
    t.measured = time;
    c.tasks.unshift(t);
    c.observations.push({time, values, task: t});
    c.observations.sort((a, b) => b.time - a.time);
  }
  function reconcile(c, data, index) {
    requireThat(data.drug && data.home && data.admission && data.discharge, "Enter each medicine list or document what is missing.");
    requireThat(!c.meds.some((m, i) => i !== index && m.drug.toLowerCase() === data.drug.toLowerCase()),
      "Edit the existing medicine instead of duplicating it.");
    if (data.checked) requireThat(verified(c) && c.allergy && data.reason && data.reviewer,
      "Verify identity, allergies, the reviewer's name or role and the decision first.");
    c.meds[index] = data;
    log(c, data.checked ? "Medicine reconciliation checked" : "Medicine discrepancy open");
  }
  function allergies(c, text) {
    requireThat(verified(c) && text, "Verify the patient and document the allergy check.");
    if (text !== c.allergy) c.meds.forEach(m => { m.checked = false; });
    c.allergy = text;
    log(c, "Allergy history checked");
  }
  function blockers(c, discharge) {
    const issues = [];
    if (!verified(c)) issues.push("Verify identity and resolve any hold.");
    if (open(c).some(unassigned)) issues.push("Assign an owner, next action and due time to each open item.");
    if (open(c).some(t => t.kind === "results" && t.stage === 0))
      issues.push("Verify the status of each unconfirmed result.");
    if (open(c).some(t => t.urgent && !t.response))
      issues.push("Record the response to each priority concern.");
    if (discharge) {
      if (!c.allergy || c.meds.some(m => !m.checked)) issues.push("Check allergies and reconcile open medicines.");
      if (open(c).some(t => t.urgent || overdue(t))) issues.push("Review open priority and overdue work.");
    }
    return issues;
  }
  function confirm(c, data, discharge) {
    const issues = blockers(c, discharge);
    requireThat(!issues.length, issues[0]);
    const keys = discharge ? ["changes", "warnings", "follow", "contact", "lists", "teach"]
      : ["sender", "receiver", "situation", "background", "assessment", "recommendation", "readback"];
    requireThat(keys.every(k => data[k]), "Complete every field and confirmation.");
    if (!discharge) requireThat(data.sender.toLowerCase() !== data.receiver.toLowerCase(),
      "Identify the outgoing and receiving staff separately.");
    const key = discharge ? "plan" : "handover";
    if (discharge) log(c, "Plan reviewed with teach-back");
    else c.events.push({message: "Handover read back · " + data.sender + " → " + data.receiver, time: Date.now()});
    c[key] = {data, time: Date.now(), version: c.version};
  }
  function currentSignoff(c, entry) {
    return entry && entry.version === c.version && !open(c).some(t => t.due > entry.time && overdue(t));
  }
  return {workflows, tracks, measurements, chart, log, verified, status, closed, open, overdue, unassigned,
    priorityOrder, hold, identify, linkable, linked, requiresIndex, verifyPair, unlink, specimen, add, update, dismiss, amend, observe, reconcile,
    allergies, blockers, confirm, currentSignoff};
})();
