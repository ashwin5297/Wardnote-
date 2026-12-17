"use strict";

async function evidenceRequest(action, doc, extra = {}) {
  const response = await fetch("/api/evidence/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Wardnote-Request": "review" },
    body: JSON.stringify({ ...reviewReceipt(doc), ...extra }),
  });
  const data = await response.json();
  if (!response.ok) throw Error(data.error || "Could not review the evidence.");
  return data;
}

const reviewEvidence = (() => {
  const dialog = $("evidence-dialog");
  const list = $("evidence-list");
  const status = $("evidence-status");
  const confirm = $("evidence-confirm");
  const category = $("evidence-category");
  let revision = 0;
  let groups = new Map();
  let saving = false;

  function updateCount() {
    const count = list.querySelectorAll("input:checked").length;
    status.textContent = count === 1 ? "1 quotation selected" : count + " quotations selected";
    confirm.disabled = !count || saving;
  }

  function addQuote(key, quote, selected) {
    const group = groups.get(key);
    if (group.items.has(quote)) {
      if (selected) group.items.get(quote).checked = true;
      return;
    }
    const label = el("label", "evidence-item");
    const checkbox = el("input");
    checkbox.type = "checkbox";
    checkbox.checked = selected;
    checkbox.onchange = updateCount;
    label.append(checkbox, el("span", "", quote));
    group.node.append(label);
    group.node.hidden = false;
    group.items.set(quote, checkbox);
  }

  $("evidence-add").onclick = () => {
    const quote = $("evidence-quote").value.trim();
    if (!quote || !current().row.clean.includes(quote)) {
      status.textContent = "Copy an exact passage from the de-identified note.";
      return;
    }
    addQuote(category.value, quote, true);
    $("evidence-quote").value = "";
    updateCount();
    groups.get(category.value).items.get(quote).focus();
  };

  function draw(fields, facts, saved) {
    for (const [key, title] of Object.entries(fields)) {
      category.add(new Option(title, key));
      const node = el("fieldset");
      node.hidden = true;
      node.append(el("legend", "", title));
      list.append(node);
      groups.set(key, { node, items: new Map() });
      for (const q of facts[key]) addQuote(key, q, false);
      for (const q of saved?.[key] || []) addQuote(key, q, true);
    }
    $("evidence-add").disabled = false;
    updateCount();
    if (![...groups.values()].some((group) => group.items.size)) {
      status.textContent = "No suggestions found. Add an exact quotation from the note.";
    }
  }

  async function open(aiFacts = null) {
    const doc = current();
    if (!doc?.approved || task === "notes") return;
    const version = ++revision;
    const research = task === "pharma";
    $("evidence-title").textContent = taskNames[task];
    $("evidence-heading").textContent = aiFacts ? "AI suggestions" : "Local suggestions";
    $("evidence-guide").textContent = research
      ? "Select only authorized passages. Keep denials and uncertainty. A reported event alone cannot establish drug causality."
      : "Select exact quotations for the model’s answer. The training input includes the whole de-identified note.";
    $("evidence-note").textContent = doc.row.clean;
    $("evidence-add").disabled = true;
    confirm.textContent = research ? "Approve for research" : "Approve for training";
    confirm.disabled = true;
    status.textContent = "Preparing quotations locally…";
    dialog.showModal();
    try {
      const data = await evidenceRequest("suggest", doc);
      if (version !== revision || !dialog.open || current() !== doc) return;
      draw(data.fields, aiFacts || data.facts, doc.approvals[task].facts);
    } catch (error) {
      if (version === revision) status.textContent = error.message;
    }
  }

  confirm.onclick = async () => {
    const doc = current();
    if (!doc?.approved || saving) return;
    const facts = {};
    for (const [key, group] of groups) {
      facts[key] = [...group.items].filter(([, input]) => input.checked).map(([quote]) => quote);
    }
    saving = true;
    const controls = dialog.querySelectorAll("input,button,textarea,select");
    controls.forEach((control) => (control.disabled = true));
    status.textContent = "Checking the export on this laptop…";
    try {
      const output = await evidenceRequest("approve", doc, {
        facts, record: selected + 1, known: knownIdentifiers(doc), confirmed: true,
      });
      doc.approvals[task] = { ...output, approval: doc.approvals[task].approval };
      dialog.close();
      render();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      saving = false;
      controls.forEach((control) => (control.disabled = false));
    }
  };

  dialog.addEventListener("cancel", (event) => { if (saving) event.preventDefault(); });
  dialog.addEventListener("close", () => {
    ++revision;
    groups.clear();
    category.replaceChildren();
    list.replaceChildren();
    $("evidence-quote").value = "";
    $("evidence-note").textContent = "";
    status.textContent = "";
  });
  $("evidence-open").onclick = () => open();
  return open;
})();
