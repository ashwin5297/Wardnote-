"use strict";
const $ = (id) => document.getElementById(id);
const paths = {
  shift: "M2 12h5l3-9 4 18 3-9h5",
  layers: "M3 7l9-5 9 5-9 5z M3 12l9 5 9-5 M3 17l9 5 9-5",
  chart: "M4 3v17h17 M8 16v-5 M13 16V7 M18 16v-8",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M9.5 9a2.5 2.5 0 1 1 3.8 2.1c-1 .6-1.3 1.2-1.3 2.4 M12 17h.01",
  plus: "M12 5v14 M5 12h14",
  x: "M6 6l12 12 M18 6L6 18",
  paper: "M6 2.5h8l5 5V21H6z M14 2.5V8h5 M9 12h7 M9 15.5h5",
  upload: "M12 15V3 M7.5 7.5 12 3l4.5 4.5 M4 15v5h16v-5",
  shield:
    "M12 2l8 3v6c0 5-3.2 8.8-8 11-4.8-2.2-8-6-8-11V5z M8.5 11.5l2.4 2.4 4.6-5",
  copy: "M8 7h12v14H8z M16 4V2H4v15h1",
  check: "M4 12l5 5L20 6",
  trash: "M3 6h18 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7",
  box: "M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M8 4.5l9 5v5",
  download: "M12 3v12 M7 10l5 5 5-5 M4 16v5h16v-5",
  files: "M8 7h12v14H8z M5 17H3V2h12v2",
  mask: "M3 6h18v6H3z M3 17h12",
  scan: "M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M5 12h14",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12 M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
  flag: "M5 22V3 M5 4c5-4 9 4 15 0v10c-6 4-10-4-15 0",
};
const svgNS = "http://www.w3.org/2000/svg";
function icon(name) {
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "ico");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svgNS, "path");
  path.setAttribute("d", paths[name]);
  svg.append(path);
  return svg;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.replaceWith(icon(el.dataset.icon)));
function el(tag, cls, content) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (content !== undefined) node.textContent = content;
  return node;
}
const categories = {
  PERSON: "Patient / person",
  UHID: "Hospital ID",
  DATE: "Date",
  LOCATION: "Location",
  CONTACT: "Contact",
  ABHA: "ABHA number",
  AADHAAR: "Aadhaar number",
  PHONE: "Phone",
  PIN: "Postal PIN",
  ADDRESS: "Address",
  PAN: "PAN",
  PRIVATE: "Identifier",
  AGE: "Age in identifying context",
  OCCUPATION: "Occupation",
  DESCRIPTOR: "Potentially identifying description",
  URL: "URL",
  ORGANIZATION: "Organization",
};
function color(kind) {
  return ["PERSON", "UHID", "DATE", "LOCATION"].includes(kind)
    ? "c-" + kind.toLowerCase()
    : "c-other";
}
let sessionPolicy = null;
const reviewLabels = () => sessionPolicy?.languages[$("review-language").value];
let entries = [],
  clipboardEnabled = false,
  task = "notes",
  selected = 0,
  view = "clean",
  onAudit = false,
  onFlows = false,
  busy = false,
  epoch = 0;
const isSample = () => entries.length > 0 && entries[0].sample;
const current = () => entries[selected];
const profile = () => ["pharma", "medications"].includes(task) ? "pharma" : "clinical";
const taskNames = {
  notes: "Clinical note generation",
  clinical: "Clinical fact extraction",
  medications: "Medication evidence extraction",
  pharma: "Pharma research",
};
const taskDescriptions = {
  notes: "Review proposed notes for MedGemma training.",
  clinical: "Pair each reviewed note with verified clinical facts for AI training.",
  medications: "Pair each reviewed note with verified medication evidence for AI training.",
  pharma: "Export selected medication, safety and outcome quotations for research.",
};
const ready = (doc) => Boolean(!doc.identityHold && doc.row.candidate && doc.approvals[task]?.approval && doc.approvals[task]?.row);
function reviewReceipt(doc) {
  return { task, note: doc.row.clean, known: knownIdentifiers(doc), ranges: doc.row.ranges,
    inspection: doc.row.inspection, approval: doc.approvals[task]?.approval };
}
const approvedRows = () => entries.filter(ready);
function knownIdentifiers(doc) {
  return doc.row.parts.map(([, value, kind]) => [kind, value]).concat(
    doc.row.privacy_hints,
    doc.row.source_terms,
    doc.manualTerms.map((term) => ["MANUAL", term]),
  );
}
const sum = (counts) => Object.values(counts).reduce((a, b) => a + b, 0);
function notify(message) {
  $("feedback").hidden = false;
  $("feedback").replaceChildren(document.createTextNode(message));
  const close = el("button", "icon-btn");
  close.setAttribute("aria-label", "Dismiss message");
  close.append(icon("x"));
  close.onclick = () => ($("feedback").hidden = true);
  $("feedback").append(close);
}
function addGroup(name, rows, sample) {
  const type = name.includes(".") ? name.split(".").pop().toUpperCase() : "TXT";
  const base = name.replace(/\.[^.]+$/, "") || "Document";
  rows.forEach((row, n) =>
    entries.push({
      title: rows.length === 1 ? base : base + " · Record " + (n + 1),
      type,
      row,
      sample,
      approvals: {},
      get approved() { return Boolean(this.approvals[task]); },
      manualTerms: [],
      aiActivity: [],
    }),
  );
}
async function examples() {
  const version = ++epoch;
  try {
    const res = await fetch("/api/examples");
    if (!res.ok) throw Error();
    const groups = await res.json();
    if (version !== epoch) return;
    entries = [];
    selected = 0;
    view = "clean";
    groups.forEach((g) => addGroup(g.name, g.rows, true));
    render();
  } catch {
    if (version === epoch)
      notify(
        "Could not load the examples. Check that the local server is running.",
      );
  }
}
function setPage(audit, flows = false) {
  onAudit = audit;
  onFlows = flows;
  for (const [id, active] of [
    ["review-nav", !audit && !flows],
    ["flow-nav", flows],
    ["audit-nav", audit],
  ]) {
    $(id).classList.toggle("active", active);
    if (active) $(id).setAttribute("aria-current", "page");
    else $(id).removeAttribute("aria-current");
  }
  $("desk").hidden = audit || flows;
  $("audit").hidden = !audit;
  $("workflows").hidden = !flows;
  for (const element of document.querySelectorAll(".dataset-tools, .exportbar, .storage-notice"))
    element.hidden = flows;
  $("page-title").textContent = flows ? "Clinical workflows" : audit ? "Audit report" : "Document review";
  document.title = "Wardnote · " + $("page-title").textContent;
  $("page-sub").textContent = flows
    ? "Demo only · Use fictional records. No live monitoring or permanent handover."
    : audit
    ? "Inspect session findings and approvals for " + taskNames[task].toLowerCase() + "."
    : taskDescriptions[task];
  render();
}
function selectTask(next) {
  task = next;
  const research = task === "pharma";
  $("training-mode").setAttribute("aria-pressed", String(!research));
  $("pharma-mode").setAttribute("aria-pressed", String(research));
  $("training-options").hidden = research;
  $("pharma-options").hidden = !research;
  $("feedback").hidden = true;
  view = "clean";
  setPage(onAudit);
}
$("training-mode").onclick = () => selectTask($("training-task").value);
$("training-task").onchange = (event) => selectTask(event.target.value);
$("pharma-mode").onclick = () => selectTask("pharma");
$("pharma-format").onchange = render;

function statusFor(doc) {
  if (doc.identityHold) return "Identity hold";
  if (doc.row.blocked) return "Blocked";
  if (doc.row.issue) return "Excluded";
  if (ready(doc)) return "Approved";
  return doc.approved ? "Needs evidence" : "Unreviewed";
}
function selectRecord(index) {
  selected = index;
  view = "clean";
  setPage(false, onFlows);
}
function addText(container, text) {
  // Use text nodes for all clinical content, including supplied HTML and tags.
  const blocks = text.split(
    /(^(?:Clinical course|Discharge plan|Assessment|Follow-up|Referral)$|^(?:Patient name|UHID|Admission|Facility|Review date):)/gm,
  );
  blocks.forEach((part, index) => {
    if (!(index % 2)) container.append(document.createTextNode(part));
    else
      container.append(
        el("span", part.endsWith(":") ? "field" : "section-name", part),
      );
  });
}
function renderReader(doc) {
  const r = doc.row,
    n = sum(r.counts);
  $("record-title").textContent = doc.title;
  $("record-meta").textContent = [
    doc.type,
    doc.sample ? "Synthetic example" : "Imported record",
    r.edits.length ? r.edits.length + (r.edits.length === 1 ? " final edit" : " final edits") : "",
    doc.manualTerms.length
      ? doc.manualTerms.length +
        (doc.manualTerms.length === 1 ? " manual mask" : " manual masks")
      : "",
  ]
    .filter(Boolean)
    .join("  ·  ");
  $("record-status").textContent = statusFor(doc);
  $("record-status").classList.toggle("approved", ready(doc));
  for (const mode of ["clean", "source", "fields"]) {
    $(mode + "-tab").setAttribute("aria-pressed", String(view === mode));
  }
  $("source-warning").hidden = view === "clean";
  $("copy").hidden = !clipboardEnabled || view !== "clean";
  $("copy").disabled = !clipboardEnabled || !ready(doc);
  $("copy").title = ready(doc)
    ? (task === "pharma" ? "Copy approved quotations only" : "Copy approved note")
    : "Finish review for this task before copying";
  $("copy").setAttribute("aria-label", $("copy").title);
  const placeWarning = !doc.approved && r.place_cues.length > 0;
  $("safety").hidden = !doc.identityHold && !r.blocked && !r.questions.length && !placeWarning;
  $("safety").classList.toggle("blocked", Boolean(doc.identityHold || r.blocked));
  $("resolve-open").hidden = !r.questions.length;
  const decisions = reviewLabels()?.decisions;
  $("resolve-open").disabled = !decisions;
  $("resolve-open").textContent = decisions?.resolve || "Resolve findings";
  const reasons = Object.keys(r.residual);
  const pending = r.questions.filter((q) => !q.decision).length;
  $("safety-message").textContent = [
    doc.identityHold ? "Identity mismatch. Recheck in Clinical workflows." : "",
    pending ? pending + " ambiguous value" + (pending > 1 ? "s" : "") + " to check." : "",
    reasons.length ? "Use Redact text to mask possible identifiers (" + reasons.join(", ") + ")." : "",
    r.blocked || doc.identityHold ? "Sharing and export are blocked." :
      r.questions.length ? "Clinical review decisions applied." : "",
    placeWarning ? "Check for identifying locations before approval." : "",
  ].filter(Boolean).join(" ");
  const fragments = document.createDocumentFragment();
  if (view === "fields") {
    const fields = r.parts.map(([, value, kind]) => [
      el("span", "tag " + color(kind), categories[kind] || kind),
      value,
    ]);
    fragments.append(
      fields.length
        ? buildTable(["Detected field", "Source value"], fields)
        : el("p", "support", "No fields detected."),
    );
  } else if (view === "clean" && r.edits.length) {
    // Final edits target the proposed text. Source highlights always refer to the original.
    addText(fragments, r.clean);
  } else {
    r.parts.forEach(([before, value, kind]) => {
      addText(fragments, before);
      const mark = el(
        "mark",
        "tag " + color(kind),
        view === "source" ? value : "<" + kind + ">",
      );
      mark.title = categories[kind] || kind;
      fragments.append(mark);
    });
    addText(fragments, r.tail);
  }
  $("note").replaceChildren(fragments);
  $("total").textContent = n;
  document.querySelector(".result-caption").textContent =
    n === 1 ? "identifier detected" : "identifiers detected";
  const types = Object.entries(r.counts).filter(([, count]) => count > 0);
  const ordered = ["PERSON", "UHID", "DATE", "LOCATION"];
  const position = (k) =>
    ordered.includes(k) ? ordered.indexOf(k) : ordered.length;
  types.sort(([a], [b]) => position(a) - position(b) || a.localeCompare(b));
  $("entities").replaceChildren();
  $("stripe").replaceChildren();
  const bar = document.createElementNS(svgNS, "svg");
  bar.setAttribute("width", "100%");
  bar.setAttribute("height", "6");
  bar.setAttribute("viewBox", "0 0 100 6");
  bar.setAttribute("preserveAspectRatio", "none");
  bar.setAttribute("aria-hidden", "true");
  let x = 0;
  types.forEach(([kind, count], i) => {
    const item = el("div", "entity " + color(kind));
    item.append(
      el("span", "entity-dot"),
      document.createTextNode(categories[kind] || kind),
      el("b", "", count),
    );
    $("entities").append(item);
    const rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("x", x);
    rect.setAttribute(
      "width",
      Math.max(0, (count / n) * 100 - (i === types.length - 1 ? 0 : 1)),
    );
    rect.setAttribute("height", "6");
    rect.setAttribute("class", color(kind));
    rect.setAttribute("fill", "var(--chip)");
    bar.append(rect);
    x += (count / n) * 100;
  });
  if (n) $("stripe").append(bar);
  if (!types.length)
    $("entities").append(el("p", "support", "No matches found."));
  $("flag-box").replaceChildren(
    icon(r.flags.length ? "flag" : "shield"),
    document.createTextNode(
      r.flags.length
        ? r.flags.length +
            " low-confidence " +
            (r.flags.length === 1 ? "match" : "matches") +
            ". See audit report."
        : "No low-confidence matches",
    ),
  );
  const message = doc.identityHold ? "Resolve the identity hold first." : r.blocked ? "Resolve privacy findings first." : r.issue
    ? r.issue === "short"
      ? "Too short for export."
      : "Excluded by the OCR quality check."
    : ready(doc)
      ? "Included in this export."
      : doc.approved
        ? "Check the suggested quotations."
        : reviewLabels()?.title || "Could this still identify someone?";
  $("review-hint").replaceChildren(
    icon(doc.approved ? "check" : "eye"),
    document.createTextNode(message),
  );
  $("ai-open").disabled = !doc.approved || !r.candidate || !$("ai-provider").options.length;
  $("ai-open").title = doc.approved
    ? "Choose individual passages for an approved destination"
    : "Approve this record to enable AI extraction";
  $("approve").disabled = !sessionPolicy || !r.candidate || !!doc.identityHold;
  $("evidence-open").hidden = task === "notes" || !doc.approved;
  $("evidence-open").textContent = ready(doc) ? "Edit evidence" : "Review evidence";
  $("approve").className = $("evidence-open").hidden ? "primary" : "secondary";
  $("approve").replaceChildren(
    icon("check"),
    document.createTextNode(doc.approved ? decisions?.revoke || "Undo approval" : decisions?.compare || "Compare & approve"),
  );
}
function render() {
  $("queue-number").textContent = entries.length;
  $("queue-label").textContent = isSample()
    ? "Synthetic examples"
    : "Session records";
  $("queue-list").replaceChildren();
  entries.forEach((doc, i) => {
    const button = el("button", "qitem" + (i === selected ? " current" : ""));
    button.setAttribute("aria-pressed", String(i === selected));
    const ico = el("span", "doc-icon");
    ico.append(icon("paper"));
    const body = el("span", "qbody");
    body.append(
      el("strong", "", doc.title),
      el("small", "", doc.type + "  ·  " + (doc.row.blocked ? "Blocked" : sum(doc.row.counts) + " detected")),
    );
    button.append(ico, body);
    if (ready(doc)) {
      const tick = el("span", "tick");
      tick.append(icon("check"));
      button.append(tick);
    }
    button.onclick = () => selectRecord(i);
    $("queue-list").append(button);
  });
  $("reader").hidden = !entries.length;
  $("empty").hidden = !!entries.length;
  $("clear").disabled = !entries.length;
  $("mobile-clear").disabled = !entries.length;
  if (current()) renderReader(current());
  else {
    for (const id of [
      "note",
      "record-title",
      "record-meta",
      "entities",
      "flag-box",
      "safety-message",
      "audit",
    ]) {
      $(id).replaceChildren();
    }
  }
  const approved = approvedRows().length;
  const format = task === "pharma" ? $("pharma-format").value.toUpperCase() : "JSONL";
  $("export-title").textContent = taskNames[task];
  $("export-label").textContent = "Export " + format;
  $("export-summary").textContent =
    approved + " of " + entries.length + " records ready · " +
    (task === "pharma" ? "Selected quotations only" : "MedGemma JSONL");
  $("export").disabled = !approved;
  if (onAudit) renderAudit();
  document.dispatchEvent(new Event("wardnote:render"));
}
const downloadDialog = $("download-dialog");
let pendingDownload = null;
function saveFile(name, contents, type) {
  if (!sessionPolicy) return notify("Session settings unavailable. Reload the app before downloading.");
  if (!sessionPolicy.hospital_mode) return downloadFile(name, contents, type);
  pendingDownload = {name, contents, type};
  $("download-name").textContent = name;
  $("download-safe").checked = false;
  $("download-confirm").disabled = true;
  downloadDialog.showModal();
}
downloadDialog.addEventListener("close", () => {
  pendingDownload = null;
  $("download-name").textContent = "";
  $("download-safe").checked = false;
  $("download-confirm").disabled = true;
});
$("download-safe").onchange = () => {
  $("download-confirm").disabled = !$("download-safe").checked;
};
$("download-confirm").onclick = () => {
  if (!pendingDownload || !downloadDialog.open || !$("download-safe").checked) return;
  const {name, contents, type} = pendingDownload;
  downloadDialog.close();
  downloadFile(name, contents, type);
};
function downloadFile(name, contents, type) {
  const url = URL.createObjectURL(new Blob([contents], { type }));
  const link = el("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
function buildTable(head, rows) {
  const wrap = el("div", "table-wrap"),
    table = el("table"),
    th = el("thead"),
    tr = el("tr");
  head.forEach((h) => tr.append(el("th", "", h)));
  th.append(tr);
  table.append(th);
  const body = el("tbody");
  rows.forEach((data) => {
    const row = el("tr");
    data.forEach((value) => {
      const td = el("td");
      td.append(value);
      row.append(td);
    });
    body.append(row);
  });
  table.append(body);
  wrap.append(table);
  return wrap;
}
function renderAudit() {
  const root = $("audit");
  root.replaceChildren();
  const header = el("div", "audit-header");
  header.append(el("h2", "", "Session findings"));
  const down = el("button", "secondary");
  down.append(icon("download"), " Download report");
  down.disabled = !entries.length;
  header.append(down);
  root.append(header);
  const flags = [],
    counts = {};
  const metrics = el("div", "audit-metrics");
  entries.forEach(({ row }, i) => {
    Object.entries(row.counts).forEach(
      ([k, n]) => (counts[k] = (counts[k] || 0) + n),
    );
    row.flags.forEach((f) => flags.push({ ...f, row: i + 1 }));
  });
  [
    [entries.length, "Records"],
    [sum(counts), "Identifiers detected"],
    [flags.length, "Low-confidence matches"],
  ].forEach(([v, l]) => {
    const cell = el("div");
    cell.append(el("b", "", v), el("span", "", l));
    metrics.append(cell);
  });
  root.append(metrics);
  if (entries.length) {
    root.append(
      buildTable(
        ["Record", "Identifiers", "Flags", "Review status"],
        entries.map((d, i) => {
          const link = el("button", "audit-entry", d.title);
          link.onclick = () => selectRecord(i);
          return [
            link,
            String(sum(d.row.counts)),
            String(d.row.flags.length),
            statusFor(d),
          ];
        }),
      ),
    );
    root.append(el("h3", "", "Low-confidence matches"));
    if (flags.length)
      root.append(
        buildTable(
          ["Record", "Entity", "Score", "Masked context"],
          flags.map((f) => [
            String(f.row),
            f.entity,
            f.score.toFixed(2),
            f.masked_context,
          ]),
        ),
      );
    else root.append(el("p", "", "No matches scored between 0.40 and 0.65."));
  } else
    root.append(el("p", "", "Import documents to populate the audit report."));
  const sharing = entries.flatMap((doc, i) =>
    doc.aiActivity.map((event) => ({ row: i + 1, ...event })),
  );
  if (sharing.length) {
    root.append(
      el("h3", "", "AI sharing activity"),
      buildTable(
        ["Record", "Task", "Destination", "Action", "Time (UTC)"],
        sharing.map((e) => [String(e.row), taskNames[e.task], e.provider, e.action, e.at]),
      ),
    );
  }
  down.onclick = () =>
    saveFile(
      "deid_audit_report.json",
      JSON.stringify(
        {
          entity_counts: counts,
          hospital_mode: sessionPolicy?.hospital_mode === true,
          task,
          approvals: entries.map((doc, i) => ({
            row: i + 1,
            blocked: doc.row.blocked,
            final_edits: doc.row.edits.map((edit) => edit.action),
            risk_checks_completed_for: Object.keys(doc.approvals),
            decisions: doc.row.questions.map((q) => q.decision),
            reviewed_for: Object.keys(doc.approvals),
            ready_for: Object.keys(doc.approvals).filter((key) => doc.approvals[key].row),
          })),
          low_confidence: flags,
          ai_sharing: sharing,
          manual_masks: entries.flatMap((doc, i) =>
            doc.manualTerms.length
              ? [{ row: i + 1, count: doc.manualTerms.length }]
              : [],
          ),
          rows: {
            seen: entries.length,
            approved: approvedRows().length,
            excluded: entries.filter((d) => d.row.issue).length,
          },
        },
        null,
        2,
      ),
      "application/json",
    );
}
function mode(paste) {
  $("file-pane").hidden = paste;
  $("paste-pane").hidden = !paste;
  $("file-tab").setAttribute("aria-pressed", String(!paste));
  $("paste-tab").setAttribute("aria-pressed", String(paste));
  $("import-message").textContent = "";
  if (paste) $("pasted").focus();
}
function openImport() {
  if (busy) return;
  mode(false);
  $("import-dialog").showModal();
}
async function importFiles(files) {
  if (busy || !files.length) return;
  ++epoch;
  busy = true;
  const dlg = $("import-dialog");
  if (!dlg.open) dlg.showModal();
  const controls = [...dlg.querySelectorAll("button,textarea,select")];
  controls.forEach((b) => (b.disabled = true));
  let first = -1,
    added = 0;
  const errors = [];
  try {
    for (const [i, file] of files.entries()) {
      $("import-message").textContent =
        "Extracting document " + (i + 1) + " of " + files.length + "…";
      try {
        const ext = file.name.split(".").pop().toLowerCase();
        if (!["txt", "pdf", "csv", "json", "jsonl", "hl7", "png", "jpg", "jpeg"].includes(ext))
          throw Error("Unsupported file type.");
        if (file.size > 12 * 1024 * 1024 || !file.size)
          throw Error("Choose a nonempty file up to 12 MiB.");
        const res = await fetch("/api/extract/" + ext, {
          method: "POST",
          headers: { "X-Wardnote-Request": "review", "X-Wardnote-OCR": $("ocr-language").value },
          body: file,
        });
        const data = await res.json();
        if (!res.ok) throw Error(data.error || "Extraction failed.");
        if (isSample()) entries = [];
        if (first === -1) first = entries.length;
        addGroup(file.name, data.rows, false);
        added += data.rows.length;
      } catch (e) {
        errors.push("File " + (i + 1) + ": " + e.message);
      }
    }
  } finally {
    busy = false;
    controls.forEach((b) => (b.disabled = false));
    $("files").value = "";
  }
  if (added) {
    $("pasted").value = "";
    dlg.close();
    selectRecord(first);
    notify(
      added +
        " " +
        (added === 1 ? "record" : "records") +
        " imported." +
        (errors.length ? " " + errors.join(" ") : ""),
    );
  } else $("import-message").textContent = errors.join(" ");
}
$("review-nav").onclick = () => setPage(false);
$("flow-nav").onclick = () => setPage(false, true);
$("audit-nav").onclick = () => setPage(true);
$("help").onclick = () => $("help-dialog").showModal();
document
  .querySelectorAll(".import-open")
  .forEach((b) => (b.onclick = openImport));
document
  .querySelectorAll(".dismiss")
  .forEach((b) => (b.onclick = () => b.closest("dialog").close()));
$("import-dialog").addEventListener("cancel", (e) => {
  if (busy) e.preventDefault();
});
$("import-dialog").addEventListener("close", () => {
  $("pasted").value = "";
});
for (const id of ["clear", "mobile-clear"])
  $(id).onclick = () => $("clear-dialog").showModal();
$("confirm-clear").onclick = () => {
  ++epoch;
  entries = [];
  selected = 0;
  view = "clean";
  $("clear-dialog").close();
  $("feedback").hidden = true;
  render();
};
$("samples").onclick = examples;
for (const mode of ["clean", "source", "fields"]) {
  $(mode + "-tab").onclick = () => {
    view = mode;
    renderReader(current());
  };
}
for (const action of ["copy", "cut"]) {
  document.addEventListener(action, (event) => {
    if (!clipboardEnabled || onFlows) event.preventDefault();
  });
}
$("copy").onclick = async () => {
  const doc = current();
  if (!clipboardEnabled || !doc || view !== "clean" || !ready(doc)) return;
  const contents = task === "pharma" ? JSON.stringify(doc.approvals[task].row, null, 2) : doc.row.clean;
  try {
    await navigator.clipboard.writeText(contents);
    notify("Approved text copied. Clipboard history can persist after clearing the session.");
  } catch {
    notify("Clipboard unavailable. Use the approved export.");
  }
};
$("export").onclick = () => {
  const rows = approvedRows().map((doc) => doc.approvals[task]);
  if (!rows.length) return;
  if (task === "pharma") {
    if ($("pharma-format").value === "csv") {
      saveFile("reviewed-pharma.csv", rows[0].header + rows.map((item) => item.csv).join(""), "text/csv;charset=utf-8");
    } else {
      saveFile("reviewed-pharma.json", JSON.stringify(rows.map((item) => item.row), null, 2), "application/json");
    }
  } else {
    saveFile(
      task === "notes" ? "reviewed-medgemma.jsonl" : "reviewed-" + task + ".jsonl",
      rows.map((item) => JSON.stringify(item.row)).join("\n") + "\n",
      "application/x-ndjson",
    );
  }
};
$("file-tab").onclick = () => mode(false);
$("paste-tab").onclick = () => mode(true);
$("choose").onclick = () => $("files").click();
$("files").onchange = (e) => importFiles(Array.from(e.target.files));
$("extract-paste").onclick = () =>
  importFiles([
    new File([$("pasted").value], "Pasted note.txt", { type: "text/plain" }),
  ]);
for (const area of [$("small-drop"), $("choose")]) {
  area.ondragover = (e) => {
    e.preventDefault();
    area.classList.add("drag");
  };
  area.ondragleave = () => area.classList.remove("drag");
  area.ondrop = (e) => {
    e.preventDefault();
    area.classList.remove("drag");
    importFiles(Array.from(e.dataTransfer.files));
  };
}
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => e.preventDefault());
setPage(false);
examples();
