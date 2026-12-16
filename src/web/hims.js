// Hospital imports always enter the existing per-record review and approval flow.
(() => {
  const dialog = $("hospital-dialog");
  const field = (name) => $("hospital-" + name);
  const status = (message) => (field("status").textContent = message);
  let options, supported = [], searchable = [], columns = [], checking = false, generation = 0;

  function patientSearch() {
    return searchable.includes(field("type").value) && field("find").value === "patient";
  }

  function clearResults() {
    field("result").replaceChildren();
    field("result-label").hidden = true;
    status("");
  }

  function resetLookup() {
    field("find").value = "direct";
    field("id").value = "";
    field("patient").value = "";
    clearResults();
    update();
  }

  function choices(select, pairs) {
    select.replaceChildren(...pairs.map(([value, label]) => new Option(label, value)));
  }

  function update() {
    const mode = field("method").value;
    const file = field("file").files[0];
    const live = mode === "live";
    field("file-pane").hidden = live;
    field("live-pane").hidden = !live;
    field("mapping").hidden = mode !== "csv" || !columns.length;
    field("setup").hidden = Boolean(options?.configured);
    field("check").hidden = !options?.configured;
    field("lookup").hidden = !supported.length;
    field("lookup-label").hidden = !searchable.includes(field("type").value);
    field("direct").hidden = patientSearch();
    field("by-patient").hidden = !patientSearch();
    field("search").disabled = checking || !field("patient").value.trim();
    const record = patientSearch() ? field("result").value : field("id").value.trim();
    const canRead = supported.includes(field("type").value) && record;
    const mapped = mode !== "csv" || (columns.length && field("text").value !== "");
    field("import").disabled = checking || (live ? !canRead : !(file && mapped));
  }

  function resetMethod() {
    ++generation;
    columns = [];
    field("file").value = "";
    for (const name of ["text", "id-col", "name-col"]) field(name).replaceChildren();
    const extensions = { bundle: ".json", csv: ".csv", hl7: ".hl7" };
    field("file").accept = extensions[field("method").value] || "";
    resetLookup();
    status(field("method").value === "hl7"
      ? "Choose a UTF-8 .hl7 export with final or corrected text observations in ORU R01 or MDM T02 messages."
      : "");
  }

  function selectSystem() {
    const system = options.systems[field("system").value];
    field("hint").textContent = system.hint;
    const live = options.types.includes(system.preferred);
    field("method").value = live ? (options.configured ? "live" : "bundle") : system.preferred;
    if (supported.includes(system.preferred)) field("type").value = system.preferred;
    resetMethod();
  }

  function selectRegion() {
    const region = options.regions.find((r) => r.id === field("region").value);
    field("evidence").textContent = region.evidence;
    field("context").hidden = !region.evidence;
    field("context").open = false;
    choices(field("system"), region.systems.map((id) => [id, options.systems[id].name]));
    selectSystem();
  }

  async function post(path, body, headers = {}) {
    const res = await fetch(path, {method: "POST", body, headers: {"X-Wardnote-Request": "review", ...headers}});
    const data = await res.json();
    if (!res.ok) throw Error(data.error || "Hospital import failed.");
    return data;
  }

  field("open").onclick = async () => {
    const button = field("open");
    button.disabled = true;
    try {
      const res = await fetch("/api/hims/options");
      if (!res.ok) throw Error();
      options = await res.json();
      if (!$("import-dialog").open) return;
      supported = [];
      searchable = [];
      choices(field("type"), []);
      const previousRegion = field("region").value;
      const previousSystem = field("system").value;
      choices(field("region"), options.regions.map((r) => [r.id, r.name]));
      if (previousRegion) field("region").value = previousRegion;
      selectRegion();
      if (previousSystem) {
        field("system").value = previousSystem;
        selectSystem();
      }
      $("import-dialog").close();
      dialog.showModal();
    } catch {
      $("import-message").textContent = "Could not load hospital systems. Check the local server.";
    } finally {
      button.disabled = false;
    }
  };
  field("region").onchange = selectRegion;
  field("system").onchange = selectSystem;
  field("method").onchange = resetMethod;
  field("type").onchange = resetLookup;
  field("find").onchange = () => {
    field("id").value = "";
    field("patient").value = "";
    clearResults();
    update();
  };
  field("patient").oninput = () => {
    clearResults();
    update();
  };
  field("result").onchange = update;
  field("id").oninput = update;
  field("text").onchange = update;
  field("back").onclick = () => { dialog.close(); openImport(); };
  dialog.addEventListener("close", resetMethod);

  field("file").onchange = async () => {
    const version = ++generation;
    columns = [];
    status("");
    const file = field("file").files[0];
    if (file && (!file.size || file.size > 12 * 1024 * 1024)) {
      field("file").value = "";
      status("Choose a nonempty file up to 12 MiB.");
    } else if (file && field("method").value === "csv") {
      update();
      try {
        const data = await post("/api/hims/columns", file);
        if (generation !== version) return;
        columns = data.columns.map((name, i) => [String(i), name]);
        choices(field("text"), [["", "Choose a column"], ...columns]);
        choices(field("id-col"), [["", "Skip"], ...columns]);
        choices(field("name-col"), [["", "Skip"], ...columns]);
        for (const [name, header] of [["text", "text"], ["id-col", "patient_id"], ["name-col", "patient_name"]]) {
          field(name).value = columns.find(([, label]) => label === header)?.[0] || "";
        }
      } catch (error) {
        if (generation === version) status(error.message);
      }
    }
    update();
  };

  // Keep form selections fixed while a live read or import is in flight.
  async function pending(action) {
    if (checking) return;
    checking = true;
    const controls = [...dialog.querySelectorAll("button, input, select")];
    controls.forEach((control) => (control.disabled = true));
    try {
      await action();
    } catch (error) {
      status(error.message);
    } finally {
      checking = false;
      controls.forEach((control) => (control.disabled = false));
      update();
    }
  }
  dialog.addEventListener("cancel", (event) => { if (checking) event.preventDefault(); });
  field("check").onclick = () => pending(async () => {
    supported = [];
    searchable = [];
    choices(field("type"), []);
    resetLookup();
    status("Checking the hospital’s advertised read capabilities…");
    const data = await post("/api/hims/check", "{}");
    supported = data.types;
    searchable = data.searchable || [];
    choices(field("type"), supported.map((t) => [t, t]));
    const preferred = options.systems[field("system").value].preferred;
    if (supported.includes(preferred)) field("type").value = preferred;
    status(supported.length ? "Connected to the hospital’s FHIR service." : "This endpoint advertises no supported clinical read types.");
  });
  field("search").onclick = async () => {
    await pending(searchRecords);
    if (field("result").options.length > 1) field("result").focus();
  };
  async function searchRecords() {
    clearResults();
    status("Checking records for this patient…");
    const { results, more } = await post("/api/hims/search", JSON.stringify({
      type: field("type").value, patient: field("patient").value.trim(),
    }));
    const labels = results.map(({id, date}) => [id, date ? date + " · " + id : id]);
    choices(field("result"), [["", "Choose a record"], ...labels]);
    field("result-label").hidden = !results.length;
    let summary = results.length
      ? "Check the date and resource ID before importing."
      : "No eligible records on this page.";
    if (more) summary += " More records are available. Use a direct resource ID for later pages.";
    status(summary);
  }
  field("import").onclick = () => pending(async () => {
    const method = field("method").value;
    const file = field("file").files[0];
    status("Preparing the note for local review…");
    let data;
    if (method === "live") {
      const lookup = patientSearch()
        ? {id: field("result").value, patient: field("patient").value.trim()}
        : {id: field("id").value.trim()};
      data = await post("/api/hims/read", JSON.stringify({type: field("type").value, ...lookup}));
    } else if (method === "csv") {
      const mapping = {text: Number(field("text").value)};
      for (const [name, key] of [["id-col", "patient_id"], ["name-col", "patient_name"]]) {
        if (field(name).value !== "") mapping[key] = Number(field(name).value);
      }
      data = await post("/api/hims/csv", file, {"X-Wardnote-Columns": JSON.stringify(mapping)});
    } else {
      data = await post(method === "hl7" ? "/api/extract/hl7" : "/api/extract/json", file);
    }
    ++epoch;
    if (isSample()) entries = [];
    const first = entries.length;
    const names = { csv: "Hospital export.csv", hl7: "Clinical report.hl7" };
    addGroup(names[method] || "Clinical resource.fhir", data.rows, false);
    dialog.close();
    selectRecord(first);
    notify(data.rows.length === 1 ? "Hospital record ready for review." : data.rows.length + " hospital records ready for review.");
  });
})();
