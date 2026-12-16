"use strict";
(() => {
  const dialog = $("ai-dialog");
  const sites = {
    ChatGPT: "https://chatgpt.com/",
    Claude: "https://claude.ai/",
  };
  const labels = {
    symptoms: "Symptoms",
    diagnoses: "Diagnoses",
    medications: "Medications",
    investigations: "Investigations",
    follow_up: "Follow-up",
    regimens: "Dose, route and schedule",
    indications: "Indications",
    reported_events: "Reported events and tolerability",
    treatment_changes: "Treatment changes and adherence",
    outcomes: "Documented outcomes",
  };
  let revision = 0,
    checked = null,
    suggestion = null,
    result = null,
    sending = false;

  async function api(action, data) {
    const response = await fetch("/api/ai/" + action, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Wardnote-Request": "review",
      },
      body: JSON.stringify({ ...data, profile: profile() }),
    });
    const out = await response.json();
    if (!response.ok)
      throw Error(
        out.error || "The local AI workflow could not complete the request.",
      );
    return out;
  }
  function resetPreview() {
    revision++;
    checked = null;
    suggestion = null;
    result = null;
    $("ai-share").hidden = true;
    $("ai-mask").hidden = true;
    $("ai-confirm").checked = false;
    $("ai-transfer").disabled = true;
    $("ai-link").hidden = true;
    $("ai-preview").value = "";
    $("ai-reply").value = "";
    $("ai-activity").textContent = "";
    $("ai-output").hidden = true;
    $("ai-facts").replaceChildren();
    $("ai-status").textContent = "";
  }
  function destination() {
    const manual = Object.hasOwn(sites, $("ai-provider").value);
    $("ai-confirm").checked = false;
    $("ai-transfer").disabled = true;
    $("ai-transfer").textContent = manual
      ? "Copy reviewed prompt"
      : "Send preview to " + $("ai-provider").value + " API";
    $("ai-manual").hidden = !manual;
    $("ai-link").hidden = true;
    $("ai-reply").value = "";
    $("ai-activity").textContent = "";
    $("ai-output").hidden = true;
    $("ai-facts").replaceChildren();
    result = null;
  }
  function showFacts(data) {
    result = data;
    const list = el("dl");
    Object.entries(data).forEach(([key, quotes]) => {
      list.append(el("dt", "", labels[key]));
      if (!quotes.length) list.append(el("dd", "", "No evidence returned."));
      for (const quote of quotes) list.append(el("dd", "", quote));
    });
    $("ai-facts").replaceChildren(list);
    $("ai-output").hidden = false;
    $("ai-download").hidden = task !== "notes";
    $("ai-review").hidden = task === "notes";
    $("ai-review").disabled = !Object.values(data).flat().every(
      (quote) => current().row.clean.includes(quote),
    );
    $("ai-review").title = $("ai-review").disabled
      ? "The response contains material absent from the approved record."
      : "Check the evidence before including it in this dataset.";
  }
  async function scan() {
    resetPreview();
    const version = revision,
      doc = current();
    if (!doc?.approved || !dialog.open) return;
    $("ai-status").textContent = "Checking on this laptop…";
    // These values are used solely by the loopback privacy check. The provider
    // adapter accepts only the checked note and static skill instructions.
    const known = knownIdentifiers(doc);
    try {
      const note = $("ai-draft").value;
      const data = await api("check", {
        note, known, ...(note === doc.row.clean ? reviewReceipt(doc) : {}),
      });
      if (version !== revision || !dialog.open) return;
      const counts = Object.entries(data.findings);
      if (counts.length) {
        suggestion = data.suggested;
        $("ai-mask").hidden = false;
        $("ai-status").textContent =
          "Sharing blocked. Possible identifiers: " +
          counts.map(([k, n]) => k + " × " + n).join(", ") +
          ". Edit the note or apply the suggested redactions.";
        return;
      }
      checked = data;
      $("ai-draft").value = data.note;
      $("ai-preview").value = data.preview;
      $("ai-share").hidden = false;
      destination();
      const removed = Object.entries(doc.row.counts)
        .filter(([, n]) => n > 0)
        .map(([k, n]) => k + " × " + n)
        .join(", ");
      $("ai-status").textContent =
        (removed ? "Original redactions: " + removed + ". " : "") +
        "No remaining identifiers detected by this check. Review the full preview for missed details.";
    } catch (e) {
      if (version === revision) $("ai-status").textContent = e.message;
    }
  }
  $("ai-open").onclick = async () => {
    if (!current()?.approved) return;
    resetPreview();
    $("ai-draft").value = current().row.clean;
    const pharma = profile() === "pharma";
    $("ai-title").textContent = pharma ? "AI medication extraction" : "AI extraction";
    const archive = pharma ? "wardnote-pharma.zip" : "wardnote-extract.zip";
    $("ai-skill").href = "/" + archive;
    $("ai-skill").download = archive;
    const selector = $("ai-provider");
    selector.replaceChildren(
      new Option("ChatGPT · existing chat", "ChatGPT"),
      new Option("Claude · existing chat", "Claude"),
    );
    dialog.showModal();
    const doc = current();
    // The copy/paste route works even if API credentials have not been set up.
    scan();
    try {
      const res = await fetch("/api/ai/options");
      if (!res.ok) return;
      const { providers } = await res.json();
      if (dialog.open && doc === current()) {
        for (const [name, model] of Object.entries(providers))
          selector.add(new Option(name + " API · " + model, name));
      }
    } catch {
      /* Leave the two subscription choices available. */
    }
  };
  $("ai-check").onclick = scan;
  $("ai-mask").onclick = () => {
    if (suggestion !== null) {
      $("ai-draft").value = suggestion;
      scan();
    }
  };
  $("ai-draft").oninput = () => {
    resetPreview();
    $("ai-status").textContent =
      "Text changed. Check privacy again before sharing.";
  };
  $("ai-provider").onchange = destination;
  $("ai-confirm").onchange = () => {
    $("ai-transfer").disabled = !checked || !$("ai-confirm").checked || sending;
  };
  $("ai-transfer").onclick = async () => {
    if (!checked || !$("ai-confirm").checked || !current()?.approved || sending)
      return;
    const name = $("ai-provider").value,
      version = revision;
    const history = current().aiActivity;
    const event = {
      provider: name,
      task,
      at: new Date().toISOString(),
      preview_sha256: checked.sha256,
      remaining_matches: 0,
    };
    if (Object.hasOwn(sites, name)) {
      try {
        await navigator.clipboard.writeText(checked.preview);
        history.push({ ...event, action: "Copied for chat" });
        if (version !== revision) return;
        $("ai-activity").textContent =
          "Copied. Open a new chat and paste the reviewed message. Wardnote cannot see what you send in chat.";
      } catch {
        if (version !== revision) return;
        $("ai-preview").focus();
        $("ai-preview").select();
        $("ai-activity").textContent =
          "Copy the selected preview, then paste it into a new chat.";
      }
      $("ai-link").href = sites[name];
      $("ai-link").textContent = "Open " + name + " ↗";
      $("ai-link").hidden = false;
      return;
    }
    event.action = "API request attempted";
    history.push(event);
    sending = true;
    const controls = dialog.querySelectorAll("button,select,textarea,input");
    for (const c of controls) c.disabled = true;
    $("ai-output").hidden = true;
    result = null;
    $("ai-activity").textContent = "Requesting extraction from " + name + "…";
    try {
      const facts = await api("send", {
        provider: name,
        confirmed: true,
        note: checked.note,
        ticket: checked.ticket,
      });
      event.action = "API result received";
      showFacts(facts);
      $("ai-activity").textContent =
        "Response received. Check the clinical categories and context before use.";
    } catch (e) {
      $("ai-activity").textContent = e.message;
    } finally {
      sending = false;
      for (const c of controls) if (c !== $("ai-review")) c.disabled = false;
      $("ai-confirm").checked = false;
      $("ai-transfer").disabled = true;
    }
  };
  $("ai-validate").onclick = async () => {
    if (!checked) return;
    const version = revision,
      reply = $("ai-reply").value,
      name = $("ai-provider").value;
    const active = () =>
      version === revision &&
      reply === $("ai-reply").value &&
      name === $("ai-provider").value;
    try {
      const data = await api("validate", {
        note: checked.note,
        ticket: checked.ticket,
        reply,
      });
      if (!active()) return;
      showFacts(data);
      $("ai-activity").textContent =
        "Quotations matched the preview. Review their clinical categories and context.";
    } catch (e) {
      if (active()) {
        $("ai-output").hidden = true;
        result = null;
        $("ai-activity").textContent = e.message;
      }
    }
  };
  $("ai-reply").oninput = () => {
    result = null;
    $("ai-output").hidden = true;
    $("ai-facts").replaceChildren();
  };
  $("ai-review").onclick = () => {
    if (!result || !current()?.approved || task === "notes") return;
    const facts = result;
    dialog.close();
    reviewEvidence(facts);
  };
  $("ai-download").onclick = () => {
    if (result)
      saveFile(
        "clinical-extraction.json",
        JSON.stringify(result, null, 2),
        "application/json",
      );
  };
  dialog.addEventListener("cancel", (e) => {
    if (sending) e.preventDefault();
  });
  dialog.addEventListener("close", () => {
    resetPreview();
    $("ai-draft").value = "";
    $("ai-link").removeAttribute("href");
  });
})();
