"use strict";
(() => {
  const dialog = $("compare-dialog");
  const output = $("compare-output");
  const phrase = $("detail-text");
  const action = $("detail-action");
  const status = $("detail-status");
  const confirm = $("compare-confirm");
  const cues = $("risk-cues");
  const checks = () => [...dialog.querySelectorAll('input[type="checkbox"]')];
  let review = null;
  let position = -1;
  let saving = false;

  const language = $("review-language");

  function setLanguage() {
    const words = reviewLabels();
    const localize = (element, text) => {
      element.textContent = text;
      element.lang = language.value;
      element.dir = words.dir;
    };
    localize($("compare-title"), words.compare);
    const decision = words.decisions;
    localize($("resolve-title"), decision.resolve);
    localize(document.querySelector("#resolve-dialog .support"), decision.help);
    localize(document.querySelector("#resolve-dialog .dialog-actions .dismiss"), decision.cancel);
    localize($("resolve-apply"), decision.apply);
    for (const element of [status, cues, $("resolve-items"), $("approve"), $("resolve-open")]) {
      element.lang = language.value;
      element.dir = words.dir;
    }
    localize($("detail-phrase-label"), words.phrase);
    localize($("detail-replace-label"), words.replace);
    localize($("detail-next"), words.next_match);
    localize($("detail-cancel"), words.clear);
    localize($("compare-back"), words.back);
    localize(document.querySelector("#hospital-banner p"), words.storage);
    phrase.placeholder = words.hint;
    localize(document.querySelector(".risk-review h3"), words.title);
    localize(document.querySelector(".risk-review p"), words.instructions);
    localize($("compare-source").previousElementSibling, words.source);
    localize(output.previousElementSibling, words.proposal);
    localize($("authorized-reviewer-text"), words.authorized);
    localize($("compared-text"), words.compared);
    localize($("hospital-title-policy"), words.hospital);
    localize($("download-safe-text"), words.download);
    localize($("detail-apply"), words.apply);
    localize($("detail-undo"), words.undo);
    localize(confirm, words.approve);
    action.replaceChildren();
    action.dir = words.dir;
    action.lang = language.value;
    $("risk-checks").replaceChildren();
    $("risk-checks").dir = words.dir;
    $("risk-checks").lang = language.value;
    for (const [key, label] of Object.entries(words.checks)) {
      const input = el("input");
      input.type = "checkbox";
      input.autocomplete = "off";
      input.id = "risk-" + key;
      const group = el("label", "compare-check");
      group.append(input, label);
      $("risk-checks").append(group);
    }
    for (const [key, replacement] of Object.entries(words.replacements)) {
      const label = key === "redact" ? words.redact : words.generalize;
      action.add(new Option(label + " · " + replacement, key));
    }
  }
  async function loadPolicy() {
    const response = await fetch("/api/session");
    if (!response.ok) throw Error();
    const policy = await response.json();
    if (typeof policy.hospital_mode !== "boolean" || !policy.languages.en) throw Error();
    const ocr = $("ocr-language");
    ocr.options[0].text = "Server default · " + policy.ocr;
    for (const [code, words] of Object.entries(policy.languages)) {
      if (Object.keys(words.checks).length !== 4 || !words.replacements.redact) throw Error();
      language.add(new Option(words.name, code));
      ocr.add(new Option(words.name + " · " + words.ocr, code));
    }
    $("hospital-banner").hidden = !policy.hospital_mode;
    sessionPolicy = policy;
    setLanguage();
    language.onchange = () => {
      setLanguage();
      if (current()) renderReader(current());
    };
    language.disabled = ocr.disabled = false;
    if (current()) render();
  }
  loadPolicy().catch(() => {
    sessionPolicy = null;
    notify("Could not load the review settings. Reload before approving or saving files.");
  });

  function active(request) {
    return dialog.open && request && request === review && request.doc === current() &&
      request.row === current().row && request.task === task;
  }
  function update() {
    confirm.disabled = saving || !active(review) || Boolean(phrase.value) ||
      !checks().every(box => box.checked);
    $("detail-apply").disabled = saving || position < 0;
    $("detail-cancel").hidden = !phrase.value;
  }
  dialog.onchange = update;
  dialog.oncancel = event => { if (saving) event.preventDefault(); };
  function lock(value) {
    saving = value;
    dialog.querySelectorAll("input,textarea,select,button").forEach(control => control.disabled = saving);
    update();
  }

  // Keep browser selection offsets in UTF-16 until the request crosses into Python.
  function select(text, start = 0, highlight = true) {
    if (saving || !active(review)) return;
    const note = review.row.clean;
    phrase.value = text;
    position = text.trim() ? note.indexOf(text, start) : -1;
    if (position < 0 && start && text.trim()) position = note.indexOf(text);
    const found = position >= 0;
    const multiple = found && (note.indexOf(text) !== position || note.indexOf(text, position + 1) >= 0);
    $("detail-next").hidden = !multiple;
    $("compare-error").textContent = "";
    const messages = reviewLabels().decisions;
    status.textContent = !text ? "" : !found ? messages.missing : multiple ? messages.multiple : messages.single;
    if (highlight) {
      if (found) {
        const mark = el("mark", "", text);
        output.replaceChildren(note.slice(0, position), mark, note.slice(position + text.length));
        output.scrollTop += mark.getBoundingClientRect().top - output.getBoundingClientRect().top - 20;
      } else output.textContent = note;
    }
    update();
  }
  document.addEventListener("selectionchange", () => {
    if (saving || !active(review)) return;
    const selection = window.getSelection();
    if (!selection?.rangeCount || selection.isCollapsed) return;
    const range = selection.getRangeAt(0);
    if (!output.contains(range.commonAncestorContainer)) return;
    const before = range.cloneRange();
    before.selectNodeContents(output);
    before.setEnd(range.startContainer, range.startOffset);
    select(range.toString(), before.toString().length, false);
  });
  phrase.oninput = () => select(phrase.value);
  $("detail-next").onclick = () => select(phrase.value, position + 1);
  $("detail-cancel").onclick = () => select("");

  function showVersion(message) {
    const {row} = review;
    $("compare-source").textContent = row.parts.map(([a, b]) => a + b).join("") + row.tail;
    output.textContent = row.clean;
    cues.replaceChildren(reviewLabels().decisions.nearby);
    cues.hidden = !row.place_cues.length;
    for (const word of row.place_cues) {
      const button = el("button", "link-button", word);
      button.onclick = () => select(word);
      cues.append(button);
    }
    $("detail-undo").hidden = !row.edits.length;
    $("detail-next").hidden = true;
    status.textContent = message;
    $("compare-error").textContent = "";
    checks().forEach(box => box.checked = false);
    action.value = "redact";
    phrase.value = "";
    position = -1;
    update();
    dialog.scrollTop = $("compare-source").scrollTop = output.scrollTop = 0;
  }
  $("approve").onclick = () => {
    const doc = current();
    if (!sessionPolicy || !doc?.row.candidate || doc.identityHold) return;
    if (doc.approved) {
      delete doc.approvals[task];
      render();
      return;
    }
    review = {doc, row: doc.row, task};
    $("compare-task").textContent = taskNames[task] + " · Unreviewed";
    dialog.showModal();
    showVersion(reviewLabels().hint);
  };
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    review = null;
    output.replaceChildren();
    cues.replaceChildren();
    $("compare-source").textContent = phrase.value = "";
    checks().forEach(box => box.checked = false);
    confirm.disabled = true;
  });

  async function edit(undo) {
    const request = review;
    if (!active(request) || saving || (!undo && position < 0)) return;
    const {doc, row} = request;
    const edits = undo ? row.edits.slice(0, -1) : [...row.edits, {
      start: Array.from(row.clean.slice(0, position)).length, text: phrase.value, action: action.value, language: language.value,
    }];
    lock(true);
    try {
      const decisions = Object.fromEntries(row.questions.map(q => [q.id, q.decision]));
      const revised = await revise(doc, doc.manualTerms, decisions, edits);
      if (!active(request)) return;
      if (!revised.candidate) throw Error("This change needs further review. Try a different selection.");
      doc.row = request.row = revised;
      doc.approvals = {};
      view = "clean";
      render();
      showVersion(reviewLabels().recheck);
    } catch (error) {
      if (active(request)) $("compare-error").textContent = error.message;
    } finally {
      lock(false);
    }
  }
  $("detail-apply").onclick = () => edit(false);
  $("detail-undo").onclick = () => edit(true);

  confirm.onclick = async () => {
    const request = review;
    update();
    if (confirm.disabled) return;
    lock(true);
    try {
      const risk_checks = Object.fromEntries(Object.keys(reviewLabels().checks).map(key =>
        [key, $("risk-" + key).checked]));
      const response = await fetch("/api/review/compare", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-Wardnote-Request": "review"},
        body: JSON.stringify({...reviewReceipt(request.doc), risk_checks,
          compared: $("compared").checked, authorized: $("authorized-reviewer").checked,
          source: $("compare-source").textContent}),
      });
      const result = await response.json();
      if (!response.ok || !result.approval) throw Error(result.error || "Review failed.");
      if (!active(request)) return;
      request.doc.approvals[task] = result;
      dialog.close();
      render();
    } catch (error) {
      if (active(request)) $("compare-error").textContent = error.message;
    } finally {
      lock(false);
    }
  };
})();
