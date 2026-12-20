"use strict";
(() => {
  const C = Clinical, root = $("workflows"), dialog = $("flow-dialog");
  const states = new WeakMap();
  let section = "results", unlockedCount = 0, pageRecord = null;
  const state = doc => {
    if (!states.has(doc)) states.set(doc, C.chart(doc.row));
    return states.get(doc);
  };
  const date = time => new Date(time).toLocaleString([], {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
  function localTime(time) {
    if (!time) return "";
    const d = new Date(time);
    return new Date(time - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  const incoming = d => "Record " + (entries.indexOf(d) + 1) + " · " + d.title;
  const div = cls => el("div", cls);
  const text = (value, cls = "wf-sub") => el("p", cls, value);
  const tag = (value, tone = "") => el("span", "wf-tag " + tone, value);
  function button(label, click, cls = "secondary", symbol) {
    const b = el("button", cls);
    b.type = "button";
    if (symbol) b.append(icon(symbol));
    b.append(label);
    b.onclick = click;
    return b;
  }
  function row(...children) {
    const r = div("wf-row");
    r.append(...children);
    return r;
  }
  function stack(...children) {
    const box = div("wf-stack");
    box.append(...children);
    return box;
  }
  function card(title, ...children) {
    const box = div("wf-card");
    box.append(el("h3", "", title), ...children);
    return box;
  }
  const go = key => { section = key; paint(); };
  function modal(title) {
    const header = div("modal-head"), body = div("modal-body");
    const name = el("h2", "", title);
    name.id = "flow-heading";
    header.append(name, button("Close", () => dialog.close(), "wf-link", "x"));
    dialog.replaceChildren(header, body);
    dialog.showModal();
    dialog.scrollTop = 0;
    return body;
  }
  dialog.addEventListener("close", () => { if (!dialog.open) dialog.replaceChildren(); });
  function source(c, number) {
    const body = modal("Private original · " + incoming(current()));
    body.append(text("Check the original document for missing pages, OCR errors and context. This view contains identifiers."));
    const pre = el("pre", "wf-source");
    if (!number) pre.textContent = c.source;
    else {
      const lines = c.source.split(/\r?\n/);
      pre.append(lines.slice(0, number - 1).join("\n") + "\n", el("mark", "", lines[number - 1]),
        "\n" + lines.slice(number).join("\n"));
    }
    body.append(pre);
    pre.querySelector("mark")?.scrollIntoView({block: "center"});
  }
  const citation = (c, n) => button("Line " + n, () => source(c, n), "wf-link", "paper");
  function field(key, label, type = "text", value = "", optional = false) {
    return {key, label, type, value, optional};
  }
  const check = (k, label, optional = false, value = false) => field(k, label, "checkbox", value, optional);
  const area = (k, label, value = "", optional = false) => field(k, label, "textarea", value, optional);
  function form(title, desc, fields, buttons, save, intro) {
    const doc = current(), body = modal(title);
    const node = el("form", "wf-form"), error = text("", "wf-error");
    node.autocomplete = "off";
    error.setAttribute("role", "alert");
    if (desc) body.append(text(desc));
    if (intro) body.append(intro);
    for (const f of fields) {
      const label = el("label", f.type === "checkbox" ? "wf-check" : "wf-field");
      const control = el(["textarea", "select"].includes(f.type) ? f.type : "input");
      control.name = f.key;
      control.autocomplete = "off";
      control.spellcheck = false;
      if (control.tagName === "INPUT") control.type = f.type;
      if (f.type === "select") {
        control.add(new Option("Choose a workflow", ""));
        for (const kind of Object.keys(C.tracks)) control.add(new Option(C.workflows[kind][0], kind));
      } else if (f.type === "checkbox") control.checked = Boolean(f.value);
      else {
        control.maxLength = f.type === "textarea" ? 3000 : 200;
        control.value = f.type === "datetime-local" ? localTime(f.value) : f.value;
        if (f.type === "number") { control.min = "0"; control.step = "any"; }
      }
      control.required = !f.optional;
      if (f.type === "checkbox") label.append(control, f.label);
      else label.append(f.label, control);
      node.append(label);
    }
    const actions = div("dialog-actions");
    buttons.forEach((label, index) => {
      const b = el("button", index === buttons.length - 1 ? "primary" : "secondary", label);
      b.type = "submit";
      b.value = String(index);
      actions.append(b);
    });
    node.append(error, actions);
    node.onsubmit = ev => {
      ev.preventDefault();
      if (doc !== current() || !onFlows) return dialog.close();
      const data = {};
      for (const f of fields) {
        const control = node.elements.namedItem(f.key);
        const value = control.value.trim();
        if (!f.optional && !value) { error.textContent = "Complete " + f.label; control.focus(); return; }
        data[f.key] = f.type === "checkbox" ? control.checked
          : f.type === "datetime-local" ? new Date(value).getTime() : value;
      }
      try {
        save(data, Number(ev.submitter?.value || 0));
        dialog.close();
        paint();
      } catch (e) {
        error.textContent = e.message;
        error.scrollIntoView({block: "nearest"});
      }
    };
    body.append(node);
    node.elements[0]?.focus({preventScroll: true});
  }

  function identity(c) {
    const known = [...c.ids, ...c.names, ...c.facilities];
    form("Verify patient", "Use two independent identifiers from the original chart and wristband or other approved source. Preserve leading zeros. Never use bed or room number.", [
      field("id", "Patient ID"), field("name", "Full patient name"),
      field("issuer", "Issuing facility · leave blank if unknown to keep the record separate", "text", "", true),
      ...(c.hold ? [area("correction", "How was the discrepancy resolved?")] : []),
      check("independent", "I independently checked both identifiers and the issuing facility if provided. Rechecking clears previous history matches."),
    ], ["Check identity"], data => {
      C.identify(c, data);
      if (c.hold) section = "identity";
    }, text(known.length ? "Source fields · " + known.join(" · ") :
      "No supported identity fields found. Verify both externally or leave this record unverified.", "wf-warn"));
  }
  function identityPanel(c, panel) {
    panel.append(card("Patient check", text(c.hold || (C.verified(c)
      ? "Checked locally · " + c.identity.name + " · " + c.identity.id + " · " + (c.identity.issuer || "Issuer unknown")
      : "Identity has not been verified. You can track open work. Verify before recording completion or handover.")),
      row(button(c.hold ? "Recheck discrepancy" : "Verify patient", () => identity(c)),
        button("Report a mismatch", () => {
          C.hold(c, "Mismatch reported. Stop and reconcile in the hospital system.");
          paint();
        }, "wf-danger"))));
    const add = button("Compare identifiers", () => form("Specimen check",
      "Use the same accession identifier from the order, tube and result. Use the lab system for crosswalks. A mismatch places this record on hold.", [
        field("patient", "Patient ID on order"), field("order", "Expected accession"),
        field("labelId", "Patient ID on label"), field("sample", "Accession on specimen"),
        field("resultId", "Patient ID on result (if available)", "text", "", true),
        field("result", "Accession on result (if available)", "text", "", true),
        check("second", "I checked the second patient identifier and specimen type on all available sources."),
      ], ["Compare"], data => C.specimen(c, data, entries.map(state))), "primary", "scan");
    add.disabled = !C.verified(c);
    panel.append(card("Order, specimen & result", text("Follow hospital collection and labeling policy. Never relabel a discrepant specimen here."), add,
      ...c.specimens.map(s => text(date(s.time) + " · " + s.order + (s.result ? " · Result checked" : " · No result checked")))));
  }

  const assignment = t => [field("owner", "Responsible clinician or team", "text", t?.owner),
    field("action", "Next action", "text", t?.action), field("due", "Review due · local time", "datetime-local", t?.due)];
  function editTask(c, kind, t) {
    const stages = C.tracks[kind];
    const advance = t && stages[t.stage + 1];
    const verifyResult = kind === "results" && t?.stage === 0;
    const heading = t ? "Update " + C.workflows[kind][0].toLowerCase() : "Add " + C.workflows[kind][0].toLowerCase();
    const prompt = verifyResult
      ? "Check the authoritative lab record first. If uncertain, save the assignment only. Confirming availability leaves review and follow-up outstanding."
      : t ? "Save assignment to keep the current status. To advance, document what happened and confirm the check."
      : "Assign a local follow-up. No message, order or alert will be sent.";
    const fields = [
      ...(!t ? [area("title", ({
        orders: "Test or specialty, request date and destination",
        records: "Outside facility, report and treatment dates",
        infection: "Precaution and isolation instructions, or device, site and ongoing indication",
        results: "Test, collection time and pending or reported finding",
      })[kind] || "Item to follow")] : []),
      ...assignment(t),
      ...(!t?.urgent ? [check("urgent", "Priority review", true)] : []),
      ...(t ? [area("note", ({
        results: "Review, notification or action taken",
        infection: "Receiving team, precautions communicated or device reassessment",
        vitals: "Escalation, clinician response or reassessment",
      })[kind] || "Outcome or response", "", true),
        check("confirm", "I verified this step in the hospital system, including required communication.", true)] : []),
      ...(kind === "infection" && t?.stage === 1 ? [
        check("ended", "The device has been removed or the precaution has ended. Leave unchecked to keep it on handover.", true),
      ] : []),
    ];
    const intro = t && stack(text(t.title, "wf-quote"), tag(stages[t.stage]),
      ...t.history.map(h => text([date(h.time), h.status, h.owner, h.action, date(h.due), h.note].filter(Boolean).join(" · "))));
    const actions = verifyResult ? ["Save assignment", "Mark pending", "Mark available"]
      : t ? ["Save assignment", "Mark " + advance.toLowerCase()] : ["Add item"];
    form(heading, prompt, fields, actions, (data, move) => {
      if (!t) return C.add(c, {kind, ...data});
      if (verifyResult && move) data.resultStatus = move === 1 ? "Pending" : "Available";
      C.update(c, t, data, Boolean(move));
    }, intro);
  }
  function reviewTask(c, t) {
    if (!C.closed(t)) return editTask(c, t.kind, t);
    modal("Review history").append(tag(C.status(t)), text(t.title, "wf-quote"), ...t.history.map(h =>
      text([date(h.time), h.status, h.owner, h.action, h.note].filter(Boolean).join(" · "))));
  }
  function itemCard(c, t) {
    const box = div("wf-card wf-item" + (!C.closed(t) && t.urgent ? " wf-priority" : ""));
    const meta = row(tag(C.status(t), t.superseded || (t.kind === "results" && !t.stage && !t.dismissed)
      ? "warn" : C.closed(t) ? "ok" : ""));
    if (t.urgent && !C.closed(t)) meta.append(tag("Priority review", "danger"));
    if (t.line) meta.append(citation(c, t.line), text("Source cue"));
    if (t.measured) meta.append(text(date(t.measured)));
    if (t.previous) meta.append(tag("Amendment", "danger"));
    box.append(meta, text(t.title, "wf-quote"));
    if (t.previous) box.append(button("View superseded report", () => reviewTask(c, t.previous), "wf-link"));
    if (!C.closed(t)) {
      const info = row(text(t.owner || "Unassigned"), text(t.due ? "Due " + date(t.due) : "No review time",
        C.overdue(t) ? "wf-late" : "wf-sub"));
      if (C.overdue(t)) info.append(tag("Overdue", "danger"));
      box.append(info);
      if (t.action) box.append(text("Next · " + t.action));
    }
    if (t.history.at(-1)?.note) box.append(text("Last note · " + t.history.at(-1).note));
    const actions = row(button(C.closed(t) ? "History" : t.owner ? "Update" : "Assign & review",
      () => reviewTask(c, t), "secondary"));
    if (t.kind === "results" && !t.superseded && !t.dismissed) actions.append(button("Record amendment", () =>
      form("Amended report", "Verify the patient, report and accession. This replaces the selected version in open work and removes its pinned line. The correction needs a fresh assignment and review.",
        [area("text", "Corrected report and context"), check("sameReport", "I checked that the correction replaces this exact report.")],
        ["Add for fresh review"], data => C.amend(c, t, data.text), text(t.title, "wf-quote")), "wf-link"));
    if (!C.closed(t)) actions.append(button("Not applicable", () => form("Document an exception",
      "Use only for a false cue, duplicate or confirmed cancellation. Never dismiss unresolved work.", [
        field("reviewer", "Reviewer or team"), area("reason", "Verified reason and reference"),
        check("confirm", "I confirmed that no work is required for this item in the source system."),
      ], ["Record exception"], data => C.dismiss(c, t, data), text(t.title, "wf-quote")), "wf-link"));
    box.append(actions);
    return box;
  }
  function taskList(c, panel, kind) {
    const tasks = c.tasks.filter(t => t.kind === kind && !t.superseded)
      .sort((a,b) => Number(C.closed(a)) - Number(C.closed(b)) || C.priorityOrder(a,b));
    const labels = {records: "Request outside report", results: "Add result", orders: "Track request",
      infection: "Add precaution or device", handover: "Add handover task", vitals: "Flag concern"};
    panel.append(row(button(labels[kind], () => editTask(c, kind), "secondary", "plus"),
      text(tasks.filter(t => !C.closed(t)).length + " open · " + tasks.filter(C.closed).length + " closed")));
    if (!tasks.length) panel.append(text("No items tracked here. Check the source and add missing work.", "wf-blank"));
    const pageSize = 30;
    function more(target, items, start) {
      items.slice(start, start + pageSize).forEach(t => target.append(itemCard(c, t)));
      if (start + pageSize < items.length) {
        const next = button("Show more items", () => { next.remove(); more(target, items, start + pageSize); });
        target.append(next);
      }
    }
    const list = stack();
    more(list, tasks, 0);
    panel.append(list);
    if (kind === "results") {
      const archive = c.tasks.filter(t => t.superseded);
      if (!archive.length) return;
      const details = el("details", "wf-card wf-archive");
      details.append(el("summary", "", "Superseded reports · " + archive.length),
        text("History only. Review the latest correction in Results."));
      more(details, archive, 0);
      panel.append(details);
    }
  }

  function observations(c, panel) {
    panel.append(row(button("Enter observations", () => {
      form("Record observations", "Use the source units shown. Each set opens a review task. Call the responsible team directly for concerns.", [
        field("time", "Measured at · local time", "datetime-local", Date.now()),
        ...C.measurements.map(([key, label, unit]) => field(key, label + " · " + unit, "number", "", true)),
        area("concern", "Concern or context (optional)", "", true),
        check("urgent", "Priority concern · use the hospital escalation pathway now", true), ...assignment(),
      ], ["Save & track review"], data => C.observe(c, data));
    }, "primary", "shift"), text("Manual values only. No alarms or clinical risk scores.")));
    if (c.observations.length) {
      const obs = c.observations;
      const table = buildTable(["Measured", ...C.measurements.map(([,label,unit]) => label + " " + unit)],
        obs.map((o,i) => [date(o.time), ...C.measurements.map(([key]) => {
          const value = o.values[key], previous = obs[i + 1]?.values[key];
          if (value === undefined) return "—";
          if (previous === undefined) return String(value);
          const delta = Number((value - previous).toFixed(2));
          return value + " (" + (delta > 0 ? "+" : "") + delta + ")";
        })]));
      panel.append(text("Latest first. Parentheses show change from the preceding set. A dash means missing."), table);
    }
    taskList(c, panel, "vitals");
  }
  function hints(c, kind, panel) {
    const lines = c.hints[kind];
    if (!lines.length) return;
    const details = el("details", "wf-card");
    details.append(el("summary", "", "Source cues · " + lines.length));
    lines.forEach(l => details.append(row(citation(c, l.number), text(l.text, "wf-quote"))));
    panel.append(details);
  }
  function medicines(c, panel) {
    hints(c, "meds", panel);
    panel.append(card("Allergies & reactions", text(c.allergy || "No allergy check recorded. Absence of a note does not exclude an allergy."),
      button("Review allergies", () => form("Allergies & reactions", "If the history is uncertain, escalate and leave this check open. Changes reopen medicine reviews.",
        [area("allergy", "Verified history, reaction and source", c.allergy),
          check("verified", "I verified the allergy history against the source and reconciled discrepancies.")],
        ["Record review"], d => C.allergies(c, d.allergy)))));
    function edit(index) {
      const m = c.meds[index] || {};
      form("Reconcile medicine", "Include dose, route and frequency at each stage. Document missing lists explicitly and leave unresolved entries unchecked.", [
        field("drug", "Medicine", "text", m.drug), area("home", "Before admission", m.home),
        area("admission", "Admission order", m.admission), area("discharge", "Discharge order", m.discharge),
        area("reason", "Decision and rationale", m.reason, true), field("reviewer", "Reviewer or team", "text", m.reviewer, true),
        check("checked", "I checked all lists, allergies, dose, route and frequency. Differences are resolved.", true),
      ], ["Save medicine"], data => C.reconcile(c, data, index));
    }
    panel.append(button("Add medicine", () => edit(c.meds.length), "primary", "plus"));
    c.meds.forEach((m,i) => {
      const different = new Set([m.home, m.admission, m.discharge]).size > 1;
      const head = row(el("h3", "", m.drug), tag(m.checked ? "Reviewed" : "Unresolved", m.checked ? "ok" : "danger"));
      if (different) head.append(tag("Lists differ", "warn"));
      const box = div("wf-card");
      box.append(head, buildTable(["Before admission", "Admission", "Discharge"], [[m.home, m.admission, m.discharge]]),
        text(m.reason || "Decision pending"), button("Edit medicine", () => edit(i)));
      panel.append(box);
    });
  }

  function verifyPair(c, other, doc) {
    const needsKey = C.requiresIndex(c, other);
    const label = (record, chart) => text([incoming(record), chart.identity.issuer,
      chart.identity.id, chart.identity.name].join(" · "), "wf-quote");
    form(needsKey ? "Verify patient index match" : "Verify record pair",
      needsKey ? "The facilities differ or a facility heading is missing. In the simulated master patient index, look up each facility and local ID separately. Enter the shared key from each lookup. The demo cannot query a registry and discards both keys."
        : "Independently confirm the issuing facility, identifiers and encounters in the simulated hospital system.",
      [...(needsKey ? [field("first", "Patient index key for the selected record"),
        field("second", "Patient index key for the other record")] : []),
        check("confirm", "I verified this exact pair against an independent source. The records belong to the same person.")],
      ["Confirm pair"], data => C.verifyPair(c, other, data), stack(label(current(), c), label(doc, other)));
  }
  function search(c, panel, history) {
    const input = el("input", "wf-search");
    input.type = "search";
    input.autocomplete = "off";
    input.spellcheck = false;
    input.placeholder = history ? "Search all source records in this session" : "Find a medicine, result or phrase";
    input.setAttribute("aria-label", input.placeholder);
    const output = stack();
    function results() {
      const term = input.value.trim().toLowerCase();
      output.replaceChildren();
      let count = 0;
      if (history) {
        for (const doc of entries) {
          const other = state(doc);
          const hit = term && other.lines.find(l => l.text.toLowerCase().includes(term));
          if (term && !hit && !doc.title.toLowerCase().includes(term)) continue;
          const linked = C.linked(c, other);
          const box = div("wf-card");
          box.append(row(el("strong", "", incoming(doc)), tag(other === c ? "Selected" :
            linked ? "Pair checked by reviewer" : "Separate record", linked ? "ok" : "")));
          if (linked) {
            const details = el("details");
            details.append(el("summary", "", "Compare treatment history"), text("Confirm dates and encounter before using this history."),
              text(other.source, "wf-source"));
            box.append(details, button("Remove comparison", () => { C.unlink(c, other); paint(); }, "wf-link"));
          } else if (C.linkable(c, other)) {
            box.append(button("Verify record pair", () => verifyPair(c, other, doc)));
          }
          if (hit && (other === c || linked)) box.append(text("Line " + hit.number + " · " + hit.text, "wf-quote"));
          box.append(button(other === c ? "Read source" : "Open record", () => {
            if (other === c) source(c, hit?.number);
            else { selected = entries.indexOf(doc); view = "clean"; render(); }
          }, "wf-link", "paper"));
          output.append(box);
          count++;
        }
      } else {
        for (const [value, numbers] of c.distinct) {
          if (term && !value.toLowerCase().includes(term)) continue;
          count++;
          if (count > 75) continue;
          const box = div("wf-card");
          const pin = button(c.pins.has(value) ? "Unpin" : "Pin to handover", () => {
            if (c.pins.has(value)) c.pins.delete(value);
            else c.pins.add(value);
            C.log(c, "Handover excerpts changed");
            results();
          }, "wf-link", "flag");
          const track = button("Track line", () => {
            form("Track source line", "Confirm the surrounding context and choose the workflow for this exact line.",
              [field("kind", "Workflow", "select"), ...assignment(), check("urgent", "Priority review", true)],
              ["Track item"], data => {
                const existing = C.open(c).find(t => t.kind === data.kind && t.line === numbers[0]);
                if (existing) throw Error("This line already has an open item in " + C.workflows[data.kind][0] + ".");
                C.add(c, {...data, title: value}, numbers[0]);
                section = data.kind;
              }, text(value, "wf-quote"));
          }, "wf-link", "plus");
          const line = row(citation(c, numbers[0]), pin, track);
          if (c.tasks.some(t => t.superseded && t.title === value)) {
            pin.disabled = track.disabled = true;
            line.append(tag("Superseded · see Results", "warn"));
          }
          if (numbers.length > 1) line.append(tag(numbers.length + " occurrences"));
          box.append(text(value, "wf-quote"), line);
          output.append(box);
        }
      }
      if (!count) output.append(text("No matches. Check spelling or open the source.", "wf-blank"));
      if (!history && count > 75) output.append(text("Showing 75 of " + count + " unique lines. Narrow the search or open the full source."));
    }
    if (!history) panel.append(text(c.lines.length + " source lines · " + c.distinct.size + " distinct lines. Repeated wording may refer to different events."));
    else panel.append(text("Search includes other patients. To compare, verify both records with their issuing facilities, then check the pair independently. A local ID can repeat at another hospital.", "wf-warn"));
    panel.append(input, output);
    input.oninput = results;
    results();
  }

  function briefing(c) {
    const box = stack();
    box.append(card("Allergies & medicines", text(c.allergy || "Allergy check outstanding"),
      ...c.meds.map(m => text([m.drug, "Home · " + m.home, "Admission · " + m.admission,
        "Discharge · " + m.discharge, m.checked ? "Reviewed · " + m.reason : "UNRESOLVED"].join("\n"), "wf-quote")),
      ...(!c.meds.length ? [text("No medicine comparison entered. Check the medication chart.")] : [])));
    if (c.pins.size) box.append(card("Pinned source lines", ...[...c.pins].map(value =>
      row(tag("Line " + c.distinct.get(value)[0]), text(value, "wf-quote")))));
    const open = C.open(c).sort(C.priorityOrder);
    const work = card("Outstanding work · " + open.length);
    if (!open.length) work.append(text("No open entries here. Check the hospital system for missing work."));
    for (const t of open) {
      const line = div("wf-brief");
      line.append(row(el("strong", "", C.workflows[t.kind][0]), tag(C.status(t)),
        ...(t.urgent ? [tag("Priority", "danger")] : []), ...(C.overdue(t) ? [tag("Overdue", "danger")] : [])),
        text(t.title, "wf-quote"), text((t.owner || "Unassigned") + " · " + (t.due ? date(t.due) : "No time")),
        text(t.action || "Next action needed"));
      const observation = c.observations.find(o => o.task === t);
      if (observation) line.append(text(date(observation.time) + " · " + C.measurements
        .filter(([key]) => key in observation.values)
        .map(([key,label,unit]) => label + " " + observation.values[key] + " " + unit).join(", ")));
      const response = [...t.history].reverse().find(h => h.confirmed);
      if (response) line.append(text("Last response · " + response.note));
      if (!dialog.open) line.append(button("Review item", () => reviewTask(c, t), "wf-link"));
      work.append(line);
    }
    box.append(work);
    return box;
  }
  function signoff(c, panel, discharge) {
    const entry = discharge ? c.plan : c.handover;
    const data = entry?.data || {};
    const labels = discharge ? {
      changes: "Medicine changes and instructions", warnings: "Warning signs and where to get help",
      follow: "Follow-up date, place and responsible team", contact: "Pending results and who will contact the patient",
    } : {
      sender: "Outgoing staff", receiver: "Receiving staff", situation: "Situation",
      background: "Background", assessment: "Assessment", recommendation: "Recommendation and contingencies",
    };
    const issues = C.blockers(c, discharge);
    if (discharge) hints(c, "discharge", panel);
    const edit = () => {
      const fields = Object.entries(labels).map(([key,label]) => area(key,label,data[key]));
      if (discharge) fields.push(
        check("lists", "I verified the complete medicine list and allergies, including if there are no medicines."),
        check("teach", "The patient or caregiver repeated the plan back and uncertainties were addressed."));
      else fields.push(check("readback", "The receiving clinician read back the plan, owners, timing and infection precautions."));
      form(discharge ? "Review discharge instructions" : "Record SBAR handover",
        discharge ? "Record the plan from the treating team. This does not authorize discharge."
          : "Confirm the handover together. This records a local check only. No message is sent.",
        fields, [discharge ? "Record teach-back" : "Record read-back"],
        d => C.confirm(c, d, discharge), briefing(c));
    };
    const status = C.currentSignoff(c, entry);
    const box = card(discharge ? "Discharge instructions" : "Situation, background, assessment, recommendation",
      tag(status ? "Recorded · " + date(entry.time) : entry ? "Changed · recheck required" : "Awaiting review", status ? "ok" : "warn"));
    if (entry) for (const [k,label] of Object.entries(labels))
      box.append(el("strong", "", label), text(data[k], "wf-quote"));
    if (issues.length) box.append(text(issues.join(" "), "wf-warn"));
    const action = button(discharge ? "Review plan" : "Record handover", edit, "primary", "check");
    action.disabled = !!issues.length;
    box.append(action);
    panel.append(box, briefing(c));
    if (!discharge) taskList(c, panel, "handover");
  }

  const allItems = () => entries.flatMap(doc => C.open(state(doc)).map(item => ({doc, item})));
  const filters = [
    ["All open", () => true], ["Priority review", t => t.urgent],
    ["Overdue", C.overdue], ["Unassigned", C.unassigned],
  ];
  function queue(label, matches) {
    const body = modal(label + " · All records");
    const items = allItems().filter(({item}) => matches(item)).sort((a,b) => C.priorityOrder(a.item, b.item));
    if (!items.length) body.append(text("No matching items tracked. Check the source systems for updates."));
    for (const {doc, item} of items) {
      const box = card(incoming(doc), row(tag(C.workflows[item.kind][0]), tag(C.status(item)),
        ...(item.urgent ? [tag("Priority", "danger")] : []), ...(C.overdue(item) ? [tag("Overdue", "danger")] : [])),
        text(item.title, "wf-quote"), text([item.owner || "Unassigned", item.due ? date(item.due) : "No time", item.action].join(" · ")),
        button("Go to record", () => {
          dialog.close();
          section = item.kind;
          selectRecord(entries.indexOf(doc));
        }));
      body.append(box);
    }
  }
  function metrics() {
    const metrics = div("wf-metrics");
    metrics.setAttribute("role", "group");
    metrics.setAttribute("aria-label", "Open tasks across all records");
    const tasks = allItems();
    for (const [name, test] of filters) {
      const count = tasks.filter(x => test(x.item)).length;
      const buttonEl = button(name, () => queue(name, test), "wf-metric");
      buttonEl.prepend(el("b", "", count));
      if (count && ["Priority review", "Overdue"].includes(name)) buttonEl.classList.add("attention");
      metrics.append(buttonEl);
    }
    return metrics;
  }
  function paint() {
    root.replaceChildren();
    const doc = current();
    if (!doc || !onFlows) {
      unlockedCount = 0;
      pageRecord = null;
      if (onFlows) root.append(card("Start a private review", text("Demo only. Load fictional examples to explore the ten workflows."),
        button("Load synthetic examples", examples)));
      return;
    }
    if (!isSample() && unlockedCount !== entries.length) {
      const label = el("label", "wf-check"), consent = el("input");
      consent.type = "checkbox";
      consent.autocomplete = "off";
      label.append(consent, "I confirm all imported records in this demo are fictional.");
      const start = button("Open private workspace", () => {
        if (consent.checked) { unlockedCount = entries.length; paint(); }
      }, "primary", "shield");
      start.disabled = true;
      consent.onchange = () => { start.disabled = !consent.checked; };
      root.append(card("Demo only · fictional records", text("The original text and identifiers are visible here. Do not use this worklist for patient care."),
        text("Closing, reloading or clearing the tab erases assignments and acknowledgments. No monitoring or alerts."), label, start));
      return;
    }
    const c = state(doc);
    // A reported mismatch revokes every task approval in this tab. Resolving
    // it must never reinstate a previous permission to copy, share or export.
    doc.identityHold = Boolean(c.hold);
    if (doc.identityHold) doc.approvals = {};
    pageRecord = doc;
    const strip = div("wf-strip");
    strip.append(tag(isSample() ? "Synthetic examples" : "Private source", isSample() ? "ok" : "warn"),
      text("Demo only · No live alerts. Counts span all records. Closing, reloading or clearing this tab erases assignments and acknowledgments.", "wf-warn"),
      button("Clear session", () => $("clear-dialog").showModal(), "wf-link", "trash"));
    const bar = div("wf-context");
    const select = el("select");
    select.setAttribute("aria-label", "Select workflow record");
    entries.forEach((entry,i) => {
      const record = state(entry);
      const label = incoming(entry) + (record.hold ? " · HOLD" : "") + " · " + C.open(record).length + " open";
      select.add(new Option(label, String(i)));
    });
    select.value = String(selected);
    select.onchange = () => selectRecord(Number(select.value));
    bar.append(select, tag(c.hold ? "Identity hold" : C.verified(c) ? "Identity checked" : "Identity unchecked",
      c.hold ? "danger" : C.verified(c) ? "ok" : "warn"),
      button("Verify identity", () => identity(c), "wf-link", "shield"),
      button("View source", () => source(c), "wf-link", "paper"),
      button("Activity", () => {
        const log = modal("Local activity · " + incoming(doc));
        if (!c.events.length) log.append(text("No actions recorded in this tab."));
        for (const event of [...c.events].reverse()) log.append(text(date(event.time) + " · " + event.message));
      }, "wf-link", "chart"));
    const layout = div("wf-layout");
    const rail = div("panel wf-rail");
    rail.append(el("h2", "overline", "This record"));
    for (const [key, [name]] of Object.entries(C.workflows)) {
      const tab = button(name, () => go(key), "wf-section");
      tab.setAttribute("aria-pressed", String(section === key));
      const count = key === "meds" ? c.meds.filter(m => !m.checked).length :
        key === "identity" && c.hold ? 1 : C.open(c).filter(t => t.kind === key).length;
      if (count) tab.append(tag(count, key === "identity" ? "danger" : ""));
      rail.append(tab);
    }
    const main = div("panel wf-main");
    const [title, subtitle] = C.workflows[section];
    main.append(el("h2", "", title), text(subtitle));
    if (section === "identity") identityPanel(c, main);
    else if (section === "meds") medicines(c, main);
    else if (section === "vitals") observations(c, main);
    else if (section === "handover" || section === "discharge") signoff(c, main, section === "discharge");
    else {
      if (section === "digest" || section === "records") search(c, main, section === "records");
      if (section !== "digest") taskList(c, main, section);
    }
    layout.append(rail, main);
    root.append(strip, metrics(), bar);
    if (c.hold) root.append(text("STOP · " + c.hold + " Completion and handover are blocked.", "wf-stop"));
    root.append(layout);
  }
  document.addEventListener("wardnote:render", () => {
    if (pageRecord && !entries.includes(pageRecord)) {
      unlockedCount = 0;
      section = "results";
    }
    paint();
  });
  // Refresh due status while visible without moving focus in a form or search.
  function tick() {
    if (!onFlows || !pageRecord || document.hidden || dialog.open) return;
    const previous = root.querySelector(".wf-metrics");
    if (!previous) return;
    const next = metrics();
    if (previous.textContent !== next.textContent && !root.querySelector(".wf-search:focus")) paint();
  }
  setInterval(tick, 15000);
  document.addEventListener("visibilitychange", tick);
})();
