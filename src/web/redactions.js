"use strict";
async function revise(doc, terms, decisions = {}, edits = doc.row.edits) {
  const text = doc.row.parts.map(([before, value]) => before + value).join("") + doc.row.tail;
  const identity = Object.fromEntries(doc.row.privacy_hints);
  const response = await fetch("/api/review/revise", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Wardnote-Request": "review" },
    body: JSON.stringify({
      text, patient_id: identity.UHID || "", patient_name: identity.PERSON || "",
      source_terms: doc.row.source_terms, manual_terms: terms, decisions, edits,
    }),
  });
  const row = await response.json();
  if (!response.ok) throw Error(row.error || "Could not prepare the preview.");
  return row;
}

(() => {
  const dialog = $("redact-dialog");
  let revision = 0;
  let proposed = null;

  const resolver = $("resolve-dialog");
  const items = $("resolve-items");
  const apply = $("resolve-apply");
  const decisionStatus = $("resolve-status");
  let saving = false;
  $("resolve-open").onclick = () => {
    const doc = current();
    const words = reviewLabels()?.decisions;
    if (!doc?.row.questions.length || !words) return;
    const update = () => {
      apply.disabled = saving || [...items.querySelectorAll("select")].some((s) => !s.value);
    };
    for (const q of doc.row.questions) {
      const label = el("label");
      const context = el("span");
      context.dir = "auto";
      context.append(q.before, el("mark", "", q.value), q.after);
      const select = el("select");
      select.dataset.position = q.id;
      select.add(new Option(words.choose, ""));
      select.add(new Option(words.mask, "mask"));
      if (q.kind !== "OCCUPATION")
        select.add(new Option(words.keep, "clinical"));
      select.value = q.decision || "";
      select.onchange = update;
      label.append(el("b", "", categories[q.kind] || q.kind), context, select);
      items.append(label);
    }
    update();
    resolver.showModal();
  };
  resolver.addEventListener("cancel", (event) => { if (saving) event.preventDefault(); });
  resolver.addEventListener("close", () => {
    items.replaceChildren();
    decisionStatus.textContent = "";
  });
  apply.onclick = async () => {
    if (saving) return;
    const doc = current();
    const decisions = Object.fromEntries([...items.querySelectorAll("select")].map(
      (s) => [s.dataset.position, s.value],
    ));
    saving = true;
    const controls = resolver.querySelectorAll("button,select");
    controls.forEach((c) => (c.disabled = true));
    try {
      const row = await revise(doc, doc.manualTerms, decisions);
      if (doc !== current() || !resolver.open) return;
      doc.row = row;
      doc.approvals = {};
      resolver.close();
      view = "clean";
      render();
      notify("Decisions applied. Review the revised text before approving.");
    } catch (e) {
      decisionStatus.textContent = e.message;
    } finally {
      saving = false;
      controls.forEach((c) => (c.disabled = false));
    }
  };

  function invalidate() {
    revision++;
    proposed = null;
    $("redact-confirm").disabled = true;
    $("redact-preview").hidden = true;
    $("redact-example").textContent = "";
    $("redact-status").textContent = "";
  }

  $("redact-open").onclick = () => {
    const selection = window.getSelection();
    const fromNote =
      view !== "fields" &&
      selection?.rangeCount &&
      $("note").contains(selection.getRangeAt(0).commonAncestorContainer);
    const selectedText = fromNote ? selection.toString().trim() : "";
    $("redact-term").value = selectedText.length <= 500 ? selectedText : "";
    $("redact-undo").hidden = !current().manualTerms.length;
    invalidate();
    dialog.showModal();
    $("redact-term").focus();
  };

  async function preview(undo) {
    invalidate();
    const version = revision;
    const doc = current();
    const term = $("redact-term").value.trim();
    if (!undo && !term) {
      $("redact-status").textContent = "Select or enter the text to mask.";
      return;
    }
    const terms = undo
      ? doc.manualTerms.slice(0, -1)
      : [...doc.manualTerms, term];
    $("redact-status").textContent = "Preparing local preview…";
    try {
      const row = await revise(doc, terms);
      if (version !== revision || doc !== current() || !dialog.open) return;
      if (!undo && row.clean === doc.row.clean) {
        $("redact-status").textContent =
          "No change to the note. Select visible identifying text or check the spelling.";
        return;
      }
      proposed = { doc, row, terms };
      $("redact-example").textContent = row.clean;
      $("redact-preview").hidden = false;
      $("redact-confirm").disabled = false;
      $("redact-status").textContent = undo
        ? "Preview with the last manual mask removed. Check any restored text before applying."
        : "Review the masked note before applying.";
      if (row.issue)
        $("redact-status").textContent +=
          " This version fails the training export quality filter.";
    } catch (e) {
      if (version === revision) $("redact-status").textContent = e.message;
    }
  }

  $("redact-term").oninput = invalidate;
  $("redact-find").onclick = () => preview(false);
  $("redact-undo").onclick = () => preview(true);
  $("redact-confirm").onclick = () => {
    if (!proposed || proposed.doc !== current()) return;
    const { doc, row, terms } = proposed;
    doc.row = row;
    doc.manualTerms = terms;
    doc.approvals = {};
    view = "clean";
    dialog.close();
    render();
    notify(
      "Record updated. Review this version before export or AI extraction.",
    );
  };
  dialog.addEventListener("close", () => {
    invalidate();
    $("redact-term").value = "";
  });
})();
