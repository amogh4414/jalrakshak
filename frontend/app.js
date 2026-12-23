/* Project JalRakshak — Editorial Scientific Application (v3) */
(function () {
  "use strict";

  const FIELDS = [
    { key: "ph", label: "pH", unit: "pH (0–14)", nullable: true, max: 14, desc: "Acidity or alkalinity level; also the regression target." },
    { key: "Hardness", label: "Hardness", unit: "mg/L", nullable: false, desc: "Dissolved calcium and magnesium concentration." },
    { key: "Solids", label: "Dissolved solids", unit: "source ppm", nullable: false, desc: "Total dissolved minerals and organic salts." },
    { key: "Chloramines", label: "Chloramines", unit: "source scale", nullable: false, desc: "Disinfectant residual used during treatment." },
    { key: "Sulfate", label: "Sulfate", unit: "mg/L", nullable: true, desc: "Naturally occurring dissolved sulfate ions." },
    { key: "Conductivity", label: "Conductivity", unit: "µS/cm", nullable: false, desc: "Electrical conductance indicating ionic strength." },
    { key: "Organic_carbon", label: "Organic carbon", unit: "source scale", nullable: false, desc: "Total organic carbon from decaying matter." },
    { key: "Trihalomethanes", label: "Trihalomethanes", unit: "source scale", nullable: true, desc: "Disinfection byproduct concentration." },
    { key: "Turbidity", label: "Turbidity", unit: "NTU", nullable: false, desc: "Optical cloudiness from suspended particles." },
  ];

  const WORKSHEET_GROUPS = [
    {
      title: "Acidity and mineral balance",
      desc: "Electrochemical acidity and major dissolved mineral ions.",
      keys: ["ph", "Hardness", "Sulfate"],
    },
    {
      title: "Solids and ionic strength",
      desc: "Total dissolved matter and electrical conductance.",
      keys: ["Solids", "Conductivity"],
    },
    {
      title: "Disinfection and organics",
      desc: "Treatment residuals, organic carbon, and disinfection byproducts.",
      keys: ["Chloramines", "Organic_carbon", "Trihalomethanes"],
    },
    {
      title: "Optical clarity",
      desc: "Suspended particulate scattering.",
      keys: ["Turbidity"],
    },
  ];

  const UNITS = Object.fromEntries(FIELDS.map(f => [f.key, f.unit.replace(" (0–14)", "")]));
  const NULLABLE = new Set(FIELDS.filter(f => f.nullable).map(f => f.key));
  const FIELD_MAP = Object.fromEntries(FIELDS.map(f => [f.key, f]));

  const CLUSTER_AXES = {
    solids_sulfate: { xIdx: 2, yIdx: 4, xKey: "Solids", yKey: "Sulfate", xLabel: "Dissolved solids (source ppm)", yLabel: "Sulfate (mg/L)", xFmt: v => `${Math.round(v / 1000)}k`, yFmt: v => String(Math.round(v)) },
    solids_ph: { xIdx: 2, yIdx: 0, xKey: "Solids", yKey: "ph", xLabel: "Dissolved solids (source ppm)", yLabel: "pH", xFmt: v => `${Math.round(v / 1000)}k`, yFmt: v => v.toFixed(1) },
    cond_hard: { xIdx: 5, yIdx: 1, xKey: "Conductivity", yKey: "Hardness", xLabel: "Conductivity (µS/cm)", yLabel: "Hardness (mg/L)", xFmt: v => String(Math.round(v)), yFmt: v => String(Math.round(v)) },
  };

  const PRIORITY_TEXT = {
    verify_measurements: "Verify measurements",
    review_for_followup: "Review for follow-up",
    no_model_flag: "No model flag",
  };

  const VIEWS = new Set(["overview", "entry", "results", "disagreements", "analytics", "batch", "admin"]);

  const state = {
    snap: null,
    p3: null,
    presets: [],
    view: "overview",
    lastResult: null,
    queueFilter: "priority",
    disFilter: "disagree",
    disSort: { key: "gap", dir: -1 },
    disSearch: "",
    disPage: 0,
    selectedDis: null,
    split: "test",
    cmModel: "random_forest",
    clusterAxes: "solids_sulfate",
    batchRows: [],
    batchFilter: "all",
    portalMode: "local",
  };

  const $ = s => document.querySelector(s);
  const $$ = s => Array.from(document.querySelectorAll(s));

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = v;
        else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
        else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : String(v));
      }
    }
    if (children !== undefined && children !== null) {
      const list = (Array.isArray(children) ? children : [children]).flat(Infinity);
      list.forEach(c => {
        if (c === null || c === undefined || c === false) return;
        node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
      });
    }
    return node;
  }

  const fmt = (v, d = 3) => (v === null || v === undefined || Number.isNaN(v)) ? "—" : Number(v).toFixed(d);
  const pct = (a, b, d = 1) => b ? ((a / b) * 100).toFixed(d) + "%" : "0.0%";
  const sigCat = s => (s.cf && s.af) ? "dual" : s.cf ? "cls_only" : s.af ? "ano_only" : "agree";
  const clusterShort = id => id === 0 ? "Higher solids (C0)" : "Lower solids (C1)";

  /* Restrained typographic signal indicator — tiny dot + text, zero pill soup */
  function sigInline(cat) {
    const map = {
      dual: { cls: "is-dual", label: "Dual flagged" },
      cls_only: { cls: "is-warn", label: "Classifier only" },
      ano_only: { cls: "is-crit", label: "Anomaly only" },
      agree: { cls: "is-ok", label: "Below cutoffs" },
    };
    const m = map[cat] || map.agree;
    return el("span", { class: `sig ${m.cls}` }, [el("i", { class: "sig-dot", "aria-hidden": "true" }), m.label]);
  }

  function divergence(s) {
    const cCut = state.snap.classification.thresholds.random_forest;
    const aCut = state.snap.anomaly.cutoff;
    return Math.abs((s.cs - cCut) / 0.16 - (s.as - aCut) / 0.04);
  }

  /* -------------------- MOBILE NAV DRAWER -------------------- */

  function setMenuOpen(open) {
    const sb = $("#sidebar");
    const bd = $("#sidebar-backdrop");
    const btn = $("#mobile-menu-btn");
    if (!sb || !bd || !btn) return;
    sb.classList.toggle("is-open", open);
    bd.classList.toggle("is-open", open);
    btn.setAttribute("aria-expanded", String(open));
    document.body.classList.toggle("is-locked", open);
  }

  function switchView(view, skipHash) {
    if (!VIEWS.has(view)) view = "overview";
    if (view === "admin" && $("#nav-admin").hidden) view = "overview";
    state.view = view;
    $$(".view").forEach(v => v.classList.toggle("is-active", v.id === `view-${view}`));
    $$(".nav-item").forEach(b => {
      if (b.dataset.view === view) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    setMenuOpen(false);
    if (!skipHash && window.location.hash !== `#${view}`) {
      history.replaceState(null, "", `#${view}`);
    }
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  /* -------------------- HEALTH (SAME-ORIGIN) -------------------- */

  async function probeHealth() {
    const dot = $("#api-dot");
    const txt = $("#api-text");
    try {
      const r = await fetch("/health", { cache: "no-store" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = await r.json();
      const ready = d.status === "ready";
      dot.classList.toggle("is-ready", ready);
      dot.classList.toggle("is-down", d.status === "unavailable");
      txt.textContent = ready ? "API live · 4/4" : d.status === "partial" ? "API partial" : "API unavailable";
      if (d.limitation) $("#limitation-text").textContent = d.limitation;
    } catch {
      dot.classList.remove("is-ready");
      dot.classList.add("is-down");
      txt.textContent = "API offline";
    }
  }

  /* -------------------- VIEW 1: OVERVIEW -------------------- */

  function renderOverview() {
    const snap = state.snap;
    const samples = snap.samples;
    const n = samples.length;
    const nDual = samples.filter(s => s.cf && s.af).length;
    const nCls = samples.filter(s => s.cf && !s.af).length;
    const nAno = samples.filter(s => !s.cf && s.af).length;
    const nClr = samples.filter(s => !s.cf && !s.af).length;

    $("#nav-dis-count").textContent = String(nCls + nAno);

    // Hairline-divided editorial ledger strip (not 4 identical SaaS cards)
    $("#ov-metrics").replaceChildren(
      el("div", { class: "ledger-item" }, [
        el("span", { class: "ledger-label", text: "Held-out records" }),
        el("span", { class: "ledger-num mono", text: String(n) }),
        el("span", { class: "ledger-note", text: `of ${snap.meta.clean_rows.toLocaleString()} cleaned` }),
      ]),
      el("div", { class: "ledger-item" }, [
        el("span", { class: "ledger-label", text: "Flagged by either model" }),
        el("span", { class: "ledger-num mono is-warn", text: String(nDual + nCls + nAno) }),
        el("span", { class: "ledger-note", text: pct(nDual + nCls + nAno, n) }),
      ]),
      el("div", { class: "ledger-item" }, [
        el("span", { class: "ledger-label", text: "Model disagreements" }),
        el("span", { class: "ledger-num mono is-accent", text: String(nCls + nAno) }),
        el("span", { class: "ledger-note", text: `${pct(nCls + nAno, n)} diverge` }),
      ]),
      el("div", { class: "ledger-item" }, [
        el("span", { class: "ledger-label", text: "Dual-flagged priority" }),
        el("span", { class: "ledger-num mono is-crit", text: String(nDual) }),
        el("span", { class: "ledger-note", text: `${pct(nDual, n)} lab priority` }),
      ])
    );

    window.JalCharts.renderDecisionScatter($("#ov-scatter"), samples, {
      clsCutoff: snap.classification.thresholds.random_forest,
      anoCutoff: snap.anomaly.cutoff,
      onSelect: s => loadSampleIntoEntry(s, true),
    });

    const [c0, c1] = snap.cluster.test.counts;
    $("#ov-breakdowns").replaceChildren(
      el("div", { class: "rail-group" }, [
        el("div", { class: "rail-head" }, [
          el("h3", { text: "Signal split" }),
          el("span", { class: "mono", text: `n=${n}` }),
        ]),
        el("div", { class: "stack-bar", role: "img", "aria-label": `Dual ${nDual}, classifier only ${nCls}, anomaly only ${nAno}, below cutoffs ${nClr}` }, [
          el("div", { style: `width:${(nDual / n) * 100}%;background:#7A2020` }),
          el("div", { style: `width:${(nCls / n) * 100}%;background:#B7791F` }),
          el("div", { style: `width:${(nAno / n) * 100}%;background:#C34444` }),
          el("div", { style: `width:${(nClr / n) * 100}%;background:#087F73` }),
        ]),
        el("dl", { class: "rail-list" }, [
          el("div", {}, [el("dt", {}, [el("i", { class: "dot-sq", style: "background:#7A2020" }), "Dual flagged"]), el("dd", { class: "mono", text: `${nDual} (${pct(nDual, n)})` })]),
          el("div", {}, [el("dt", {}, [el("i", { class: "dot-sq", style: "background:#B7791F" }), "Classifier only"]), el("dd", { class: "mono", text: `${nCls} (${pct(nCls, n)})` })]),
          el("div", {}, [el("dt", {}, [el("i", { class: "dot-sq", style: "background:#C34444" }), "Anomaly only"]), el("dd", { class: "mono", text: `${nAno} (${pct(nAno, n)})` })]),
          el("div", {}, [el("dt", {}, [el("i", { class: "dot-sq", style: "background:#087F73" }), "Below cutoffs"]), el("dd", { class: "mono", text: `${nClr} (${pct(nClr, n)})` })]),
        ]),
      ]),
      el("div", { class: "rail-group" }, [
        el("div", { class: "rail-head" }, [
          el("h3", { text: "Water profiles (k=2)" }),
          el("span", { class: "mono", text: `sil ${snap.cluster.test.silhouette.toFixed(3)}` }),
        ]),
        el("div", { class: "rail-profile" }, [
          el("div", { class: "rail-profile-top" }, [
            el("span", {}, [el("i", { class: "dot-sq", style: "background:#3F5B58" }), "C0 · Higher solids"]),
            el("span", { class: "mono", text: `${c0} (${pct(c0, n)})` }),
          ]),
          el("p", { text: "Solids 26,931 ppm · Sulfate 314.8 mg/L · pH 6.60" }),
        ]),
        el("div", { class: "rail-profile" }, [
          el("div", { class: "rail-profile-top" }, [
            el("span", {}, [el("i", { class: "dot-sq", style: "background:#087F73" }), "C1 · Lower solids"]),
            el("span", { class: "mono", text: `${c1} (${pct(c1, n)})` }),
          ]),
          el("p", { text: "Solids 16,717 ppm · Sulfate 349.9 mg/L · pH 7.46" }),
        ]),
        el("p", { class: "rail-footnote", text: "Signals remain independent — no composite risk percentage is invented. No profile carries a safety label." }),
      ])
    );

    renderOverviewQueue();
  }

  function renderOverviewQueue() {
    const f = state.queueFilter;
    const samples = state.snap.samples;
    let rows = [];
    if (f === "priority") {
      rows = samples.filter(s => s.cf && s.af).sort((a, b) => (b.cs + b.as * 2) - (a.cs + a.as * 2));
    } else if (f === "cls_only") {
      const ref = samples.find(s => s.id === "WQ-0047");
      const rest = samples.filter(s => s.cf && !s.af && s.id !== "WQ-0047").sort((a, b) => (b.cs - b.as) - (a.cs - a.as)).slice(0, 11);
      rows = ref ? [ref, ...rest] : rest;
    } else {
      const ref = samples.find(s => s.id === "WQ-0113");
      const rest = samples.filter(s => !s.cf && s.af && s.id !== "WQ-0113").sort((a, b) => (b.as - b.cs) - (a.as - a.cs)).slice(0, 11);
      rows = ref ? [ref, ...rest] : rest;
    }

    const tbody = $("#ov-queue-table tbody");
    tbody.replaceChildren(...rows.map(s => {
      const isRef = s.id === "WQ-0047" || s.id === "WQ-0113";
      return el("tr", { class: isRef ? "is-highlight" : "" }, [
        el("td", { class: "mono", style: "font-weight:500" }, [
          s.id,
          isRef ? el("span", { class: "ref-mark", text: "ref" }) : null,
        ]),
        el("td", {}, sigInline(sigCat(s))),
        el("td", { class: "r mono", text: s.cs.toFixed(3) }),
        el("td", { class: "r mono", text: s.as.toFixed(3) }),
        el("td", { text: clusterShort(s.cl) }),
        el("td", { class: "r mono", text: s.f[0] === null ? "blank" : s.f[0].toFixed(2) }),
        el("td", { class: "r mono", text: Math.round(s.f[2]).toLocaleString() }),
        el("td", { class: "r" }, el("button", { class: "btn btn-link", type: "button", text: "Analyse", onclick: () => loadSampleIntoEntry(s, true) })),
      ]);
    }));
  }

  /* -------------------- VIEW 2: MANUAL SAMPLE ENTRY (WORKSHEET) -------------------- */

  function buildEntryForm() {
    const byId = Object.fromEntries(state.snap.samples.map(s => [s.id, s]));
    state.presets = [
      { key: "ano_only", label: "Anomaly only", id: "WQ-0113", sample: byId["WQ-0113"] },
      { key: "cls_only", label: "Classifier only", id: "WQ-0047", sample: byId["WQ-0047"] },
      { key: "dual", label: "Dual flagged", id: "WQ-2750", sample: byId["WQ-2750"] },
      { key: "missing", label: "Missing sulfate", id: "WQ-0015", sample: byId["WQ-0015"] },
      { key: "below", label: "Below cutoffs", id: "WQ-0315", sample: byId["WQ-0315"] },
    ].filter(p => p.sample);

    $("#preset-row").replaceChildren(...state.presets.map(p => el("button", {
      type: "button",
      class: "preset-tab",
      "data-preset": p.key,
      text: `${p.id} · ${p.label}`,
      onclick: () => {
        $$(".preset-tab").forEach(b => b.classList.toggle("is-active", b.dataset.preset === p.key));
        loadSampleIntoEntry(p.sample, false);
        $("#entry-status").className = "form-status";
        $("#entry-status").textContent = `Loaded ${p.id}. Click Analyse Sample to submit.`;
      },
    })));

    const groupsHost = $("#entry-groups");
    groupsHost.replaceChildren(...WORKSHEET_GROUPS.map(g => {
      const fields = g.keys.map(key => {
        const f = FIELD_MAP[key];
        const range = state.snap.meta.training_ranges[f.key];
        const rTxt = range
          ? `Train ${f.key === "Solids" ? Math.round(range[0]).toLocaleString() : range[0].toFixed(1)}–${f.key === "Solids" ? Math.round(range[1]).toLocaleString() : range[1].toFixed(1)}`
          : "";
        const inp = el("input", {
          id: `in-${f.key}`,
          name: f.key,
          type: "number",
          inputmode: "decimal",
          step: "any",
          min: "0",
          max: f.max !== undefined ? String(f.max) : null,
          class: "mono",
          placeholder: f.nullable ? "Blank allowed" : "Required",
        });
        inp.addEventListener("input", () => clearFieldErr(f.key));

        const shortUnit = f.unit.replace("source scale", "source").replace("pH (0–14)", "pH 0–14");
        return el("div", { class: "ws-field" }, [
          el("div", { class: "ws-field-head" }, [
            el("label", { for: `in-${f.key}`, text: f.label }),
            el("span", { class: `ws-unit mono${f.nullable ? " is-opt" : ""}`, title: `${f.unit}${f.nullable ? " (optional)" : " (required)"}`, text: f.nullable ? `${shortUnit} · opt` : shortUnit }),
          ]),
          inp,
          el("span", { class: "ws-hint", text: `${f.desc} ${rTxt}` }),
          el("span", { class: "ws-err", id: `err-${f.key}`, hidden: true }),
        ]);
      });

      return el("fieldset", { class: "ws-group" }, [
        el("div", { class: "ws-group-meta" }, [
          el("legend", { text: g.title }),
          el("p", { text: g.desc }),
        ]),
        el("div", { class: "ws-group-fields" }, fields),
      ]);
    }));
  }

  function clearFieldErr(key) {
    const inp = $(`#in-${key}`);
    const err = $(`#err-${key}`);
    if (inp) inp.classList.remove("is-invalid");
    if (err) { err.hidden = true; err.textContent = ""; }
  }

  function showFieldErr(key, msg) {
    const inp = $(`#in-${key}`);
    const err = $(`#err-${key}`);
    if (inp) inp.classList.add("is-invalid");
    if (err) { err.hidden = false; err.textContent = msg; }
  }

  function loadSampleIntoEntry(sample, autoRun) {
    $("#in-sample-id").value = sample.id || "";
    FIELDS.forEach((f, idx) => {
      clearFieldErr(f.key);
      const val = sample.f[idx];
      $(`#in-${f.key}`).value = val === null || val === undefined ? "" : String(val);
    });
    if (autoRun) submitEntryForm();
    else switchView("entry");
  }

  function clearEntryForm() {
    $("#in-sample-id").value = "";
    $$(".preset-tab").forEach(b => b.classList.remove("is-active"));
    FIELDS.forEach(f => {
      clearFieldErr(f.key);
      $(`#in-${f.key}`).value = "";
    });
    const st = $("#entry-status");
    st.className = "form-status";
    st.textContent = "Form cleared.";
  }

  function readEntryPayload() {
    FIELDS.forEach(f => clearFieldErr(f.key));
    const payload = { sample_id: $("#in-sample-id").value.trim() || null };
    const missing = [];
    let valid = true;

    FIELDS.forEach(f => {
      const raw = $(`#in-${f.key}`).value.trim();
      if (raw === "") {
        payload[f.key] = null;
        missing.push(f.key);
      } else {
        const n = Number(raw);
        if (!Number.isFinite(n) || n < 0 || (f.key === "ph" && n > 14)) {
          showFieldErr(f.key, f.key === "ph" ? "Enter a pH between 0 and 14." : "Enter a finite nonnegative number.");
          valid = false;
        } else {
          payload[f.key] = n;
        }
      }
    });

    if (missing.some(k => !NULLABLE.has(k))) {
      missing.filter(k => !NULLABLE.has(k)).forEach(k => showFieldErr(k, "Required measurement."));
      valid = false;
    }
    if (missing.length > 1) {
      missing.forEach(k => showFieldErr(k, "Leave at most one nullable field blank."));
      valid = false;
    }
    return { payload, valid };
  }

  async function submitEntryForm(ev) {
    if (ev) ev.preventDefault();
    const status = $("#entry-status");
    const btn = $("#btn-analyse");
    const { payload, valid } = readEntryPayload();
    if (!valid) {
      status.className = "form-status is-error";
      status.textContent = "Correct the highlighted measurements before submitting.";
      return;
    }

    btn.disabled = true;
    const orig = btn.textContent;
    btn.textContent = "Analysing…";
    status.className = "form-status";
    status.textContent = "Running /api/v1/screen…";

    try {
      const res = await fetch("/api/v1/screen", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        if (Array.isArray(data.detail)) {
          data.detail.forEach(d => { if (FIELD_MAP[d.field]) showFieldErr(d.field, d.message); });
          throw new Error(data.detail.map(d => `${d.field}: ${d.message}`).join(" "));
        }
        throw new Error(data.detail || `Server error (${res.status})`);
      }
      state.lastResult = { data, payload };
      $("#nav-results-meta").textContent = data.sample_id ? data.sample_id : "live";
      renderResults(data, payload);
      switchView("results");
      status.textContent = `Completed ${data.sample_id || "sample"}.`;
    } catch (err) {
      status.className = "form-status is-error";
      status.textContent = err.message || "Screening request failed.";
    } finally {
      btn.disabled = false;
      btn.textContent = orig;
    }
  }

  /* -------------------- VIEW 3: ANALYSIS RESULTS (FLAGSHIP DEMO SCREEN) -------------------- */

  function renderAxisScale(value, marker, min, max, color, ticks) {
    const pos = v => Math.max(0, Math.min(100, ((v - min) / (max - min)) * 100));
    return el("div", { class: "axis-scale" }, [
      el("div", { class: "axis-track" }, [
        el("div", { class: "axis-fill", style: `width:${pos(value)}%;background:${color}` }),
        marker !== null && marker !== undefined
          ? el("div", { class: "axis-cutoff", style: `left:${pos(marker)}%` })
          : null,
      ]),
      el("div", { class: "axis-ticks mono" }, ticks.map(t => el("span", { text: t }))),
    ]);
  }

  function renderResults(data, payload) {
    const { regression, classification, anomaly, cluster, summary } = data;
    const clsOk = classification.status === "ok";
    const anoOk = anomaly.status === "ok";
    const clsFlag = clsOk && classification.dataset_label === 0;
    const anoFlag = anoOk && anomaly.flag === true;
    const cat = clsFlag && anoFlag ? "dual" : clsFlag ? "cls_only" : anoFlag ? "ano_only" : "agree";
    const toneClass = cat === "dual" || cat === "ano_only" ? "is-crit" : cat === "cls_only" || summary.priority === "verify_measurements" ? "is-warn" : "is-ok";
    const disagrees = clsOk && anoOk && (clsFlag !== anoFlag);

    if (window.JalAnalyst) window.JalAnalyst.setContext(payload, data);

    // 1. Sample identity & screening summary header
    const header = el("header", { class: `result-hero ${toneClass}` }, [
      el("div", { class: "result-hero-top" }, [
        el("div", {}, [
          el("div", { class: "result-id-line mono" }, [
            el("strong", { text: data.sample_id || "Unnamed sample" }),
            el("span", { text: `schema v${data.schema_version} · live API response` }),
          ]),
          el("h1", { id: "res-title", class: "result-headline", text: summary.action }),
          el("div", { class: "result-signal-row" }, [
            sigInline(cat),
            el("span", { class: "result-sep", text: "·" }),
            el("span", { text: PRIORITY_TEXT[summary.priority] || summary.priority }),
          ]),
        ]),
        el("div", { class: "head-actions" }, [
          el("button", { class: "btn btn-secondary btn-sm", type: "button", text: "Edit measurements", onclick: () => switchView("entry") }),
        ]),
      ]),
      summary.reasons.length ? el("ul", { class: "result-reasons" }, summary.reasons.map(r => el("li", { text: r }))) : null,
      summary.data_quality_flags.length ? el("div", { class: "result-flags" }, summary.data_quality_flags.map(f => el("span", { text: `Measurement note: ${f}` }))) : null,
      el("div", { class: "result-actions", role: "group", "aria-label": "AI Analyst contextual actions" }, [
        el("button", { class: `btn ${disagrees ? "btn-secondary" : "btn-primary"} btn-sm`, type: "button", text: "Explain Results", onclick: () => window.JalAnalyst && window.JalAnalyst.run("sample", null, { payload, result: data }) }),
        el("button", { class: `btn ${disagrees ? "btn-primary" : "btn-secondary"} btn-sm`, type: "button", text: "Explain Model Disagreement", onclick: () => window.JalAnalyst && window.JalAnalyst.run("disagreement", null, { payload, result: data }) }),
        el("button", { class: "btn btn-secondary btn-sm", type: "button", text: "Generate Screening Report", onclick: () => window.JalAnalyst && window.JalAnalyst.run("lab_report", null, { payload, result: data }) }),
        el("button", { class: "btn btn-ghost btn-sm", type: "button", text: "Ask a Question", onclick: () => { if (window.JalAnalyst) { window.JalAnalyst.setContext(payload, data); window.JalAnalyst.open(true); } } }),
      ]),
      el("p", { class: "result-limit", text: summary.limitation }),
    ]);

    // 2. Four-column hairline-divided readout ledger (no floating card boxes)
    const ledger = el("div", { class: "readout-ledger" }, [
      el("div", { class: "readout-col" }, [
        el("span", { class: "readout-k", text: "pH regression estimate · Ridge" }),
        regression.status === "ok" ? [
          el("div", { class: "readout-v mono", text: `${fmt(regression.estimate, 2)} pH` }),
          el("p", { class: "readout-sub", text: `Measured: ${regression.observed === null ? "blank (estimated)" : fmt(regression.observed, 2)} · Residual: ${regression.residual === null ? "—" : (regression.residual >= 0 ? "+" : "") + fmt(regression.residual, 2)}` }),
          renderAxisScale(regression.estimate, regression.observed, 0, 14, "#3F5B58", ["0", "7.0", "14"]),
          el("p", { class: "readout-caveat", text: "Weak model signal (test R² = 0.007). Always rely on measured pH." }),
        ] : el("p", { class: "readout-sub", text: regression.reason || "Unavailable" }),
      ]),
      el("div", { class: "readout-col" }, [
        el("span", { class: "readout-k", text: "Dataset category · Random Forest" }),
        clsOk ? [
          el("div", { class: `readout-v mono${clsFlag ? " is-warn" : ""}`, text: fmt(classification.score, 3) }),
          el("p", { class: "readout-sub", text: `Label ${classification.dataset_label} · Class-0 review score vs cutoff ${fmt(classification.threshold, 3)}` }),
          renderAxisScale(classification.score, classification.threshold, 0, 1, clsFlag ? "#B7791F" : "#087F73", ["0.00", `cut ${fmt(classification.threshold, 2)}`, "1.00"]),
          el("p", { class: "readout-caveat", text: "Review score only — not a calibrated probability." }),
        ] : el("p", { class: "readout-sub", text: classification.reason || "Unavailable" }),
      ]),
      el("div", { class: "readout-col" }, [
        el("span", { class: "readout-k", text: "Anomaly detection · Isolation Forest" }),
        anoOk ? [
          el("div", { class: `readout-v mono${anoFlag ? " is-crit" : ""}`, text: fmt(anomaly.score, 3) }),
          el("p", { class: "readout-sub", text: `${anoFlag ? "Unusual pattern" : "Typical spread"} vs cutoff ${fmt(anomaly.cutoff, 3)} (higher = rarer)` }),
          renderAxisScale(anomaly.score, anomaly.cutoff, 0.30, 0.65, anoFlag ? "#C34444" : "#087F73", ["0.30", `cut ${fmt(anomaly.cutoff, 2)}`, "0.65"]),
          el("p", { class: "readout-caveat", text: "Independent of Potability labels; flags rare combinations." }),
        ] : el("p", { class: "readout-sub", text: anomaly.reason || "Unavailable" }),
      ]),
      el("div", { class: "readout-col" }, [
        el("span", { class: "readout-k", text: "Water-profile cluster · K-Means (k=2)" }),
        cluster.status === "ok" ? [
          el("div", { class: "readout-cluster-title", text: cluster.label }),
          el("dl", { class: "cluster-dl" }, cluster.comparisons.map(c => el("div", {}, [
            el("dt", { text: c.feature === "ph" ? "pH" : c.feature }),
            el("dd", { class: "mono", text: `${c.observed === null ? "blank" : c.feature === "Solids" ? Math.round(c.observed).toLocaleString() : c.observed.toFixed(1)} vs ${c.feature === "Solids" ? Math.round(c.median).toLocaleString() : c.median.toFixed(1)}` }),
          ]))),
          el("p", { class: "readout-caveat", text: "Descriptive grouping only (test sil. 0.075)." }),
        ] : el("p", { class: "readout-sub", text: cluster.reason || "Unavailable" }),
      ]),
    ]);

    // 3. Dedicated disagreement explanation band
    const disTitle = disagrees
      ? (clsFlag ? "Classifier flagged; anomaly detector did not" : "Anomaly detector flagged; classifier did not")
      : (clsFlag && anoFlag ? "Both screening models flagged this sample" : "Both screening models remained below cutoffs");
    const disBody = disagrees
      ? (clsFlag
          ? `The class-0 review score (${fmt(classification.score, 3)}) sits above the ${fmt(classification.threshold, 3)} cutoff, suggesting resemblance to historical dataset label-0 records. However, the Isolation Forest rarity score (${fmt(anomaly.score, 3)}) stays below ${fmt(anomaly.cutoff, 3)}, meaning the combination is not statistically rare. Verify field context before escalation.`
          : `The Random Forest class-0 review score (${fmt(classification.score, 3)}) stays below the ${fmt(classification.threshold, 3)} cutoff, yet Isolation Forest flagged a statistically rare measurement combination (${fmt(anomaly.score, 3)} vs cutoff ${fmt(anomaly.cutoff, 3)}). Because unusual readings can fall outside label patterns, verify units and consider confirmatory lab testing.`)
      : (clsFlag && anoFlag
          ? `Both independent signals exceeded their thresholds simultaneously (class-0 score ${fmt(classification.score, 3)} ≥ ${fmt(classification.threshold, 3)}; anomaly score ${fmt(anomaly.score, 3)} ≥ ${fmt(anomaly.cutoff, 3)}). Prioritize this record for laboratory verification.`
          : `Neither signal exceeded its screening threshold (class-0 ${fmt(classification.score, 3)} vs ${fmt(classification.threshold, 3)}; anomaly ${fmt(anomaly.score, 3)} vs ${fmt(anomaly.cutoff, 3)}). Absence of a model flag does not establish drinking-water safety.`);

    const disBand = el("section", { class: "disagree-explain" }, [
      el("div", { class: "disagree-explain-head" }, [
        el("h2", { class: "block-title", text: disTitle }),
        el("span", { class: "mono meta-note", text: disagrees ? "Disagreement" : "Agreement" }),
      ]),
      el("p", { text: disBody }),
    ]);

    // 4. Two relationship charts: deviation profile + live cohort position
    const devHost = el("div", { class: "chart-frame" });
    const scatterHost = el("div", { class: "chart-frame" });
    const chartsRow = el("section", { class: "split-two sheet-section" }, [
      el("div", {}, [
        el("div", { class: "block-head" }, [
          el("div", {}, [
            el("h2", { class: "block-title", text: "Parameter deviation profile (±σ)" }),
            el("p", { class: "block-sub", text: "Observed values compared against training mean. Bars outside ±2σ highlight extreme individual measurements." }),
          ]),
        ]),
        devHost,
      ]),
      el("div", {}, [
        el("div", { class: "block-head" }, [
          el("div", {}, [
            el("h2", { class: "block-title", text: "Position in held-out decision space" }),
            el("p", { class: "block-sub", text: "This live sample pinned against all 656 held-out records across both independent model cutoffs." }),
          ]),
        ]),
        scatterHost,
      ]),
    ]);

    // 5. Phase 3 IQR deviations table (when returned)
    const devs = Array.isArray(anomaly.deviations) ? anomaly.deviations : [];
    const iqrBlock = devs.length ? el("section", { class: "sheet-section" }, [
      el("div", { class: "block-head" }, [
        el("div", {}, [
          el("h2", { class: "block-title", text: "Top reference differences (training IQR)" }),
          el("p", { class: "block-sub", text: "Descriptive distances from training medians. Distinct from joint Isolation Forest tree attribution." }),
        ]),
      ]),
      el("div", { class: "table-wrap table-ruled" }, [
        el("table", { class: "tbl tbl-compact" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "Parameter" }),
            el("th", { class: "r", text: "Observed" }),
            el("th", { class: "r", text: "Training median" }),
            el("th", { class: "r", text: "Offset (IQR)" }),
          ])),
          el("tbody", {}, devs.map(d => el("tr", {}, [
            el("td", { style: "font-weight:500", text: d.feature === "Organic_carbon" ? "Organic carbon" : d.feature === "ph" ? "pH" : d.feature }),
            el("td", { class: "r mono", text: d.feature === "Solids" ? Math.round(d.observed).toLocaleString() : d.observed.toFixed(2) }),
            el("td", { class: "r mono", text: d.feature === "Solids" ? Math.round(d.training_median).toLocaleString() : d.training_median.toFixed(2) }),
            el("td", { class: "r mono", style: `font-weight:600;color:${Math.abs(d.offset_in_iqrs) >= 1.25 ? "var(--critical)" : "var(--ink)"}`, text: `${d.offset_in_iqrs >= 0 ? "+" : ""}${d.offset_in_iqrs.toFixed(2)} IQR` }),
          ]))),
        ]),
      ]),
    ]) : null;

    // 6. Measured inputs summary + Follow-up recommendations
    const followup = el("section", { class: "sheet-section split-two" }, [
      el("div", {}, [
        el("h2", { class: "block-title", text: "Follow-up recommendations" }),
        el("ol", { class: "followup-list" }, [
          el("li", { text: "Confirm sample identity, collection time, and instrument calibration notes before scheduling laboratory retesting." }),
          el("li", { text: "Verify source units for Solids, Chloramines, Organic carbon, and Trihalomethanes — no unit conversion is applied automatically." }),
          el("li", { text: "Forward the measured values and both independent model flags (not only a summary label) to the responsible laboratory." }),
          el("li", { text: "Run confirmatory microbiological and chemical testing appropriate for local drinking-water standards." }),
        ]),
      ]),
      el("div", {}, [
        el("h2", { class: "block-title", text: "Submitted measurements" }),
        el("div", { class: "table-wrap table-ruled", style: "margin-top:8px" }, [
          el("table", { class: "tbl tbl-compact" }, [
            el("thead", {}, el("tr", {}, [el("th", { text: "Parameter" }), el("th", { class: "r", text: "Value" }), el("th", { class: "r", text: "Unit" })])),
            el("tbody", {}, FIELDS.map(f => el("tr", {}, [
              el("td", { text: f.label }),
              el("td", { class: "r mono", text: payload[f.key] === null ? "blank" : (f.key === "Solids" ? Math.round(payload[f.key]).toLocaleString() : Number(payload[f.key]).toFixed(2)) }),
              el("td", { class: "r mono", style: "color:var(--muted)", text: UNITS[f.key] }),
            ]))),
          ]),
        ]),
      ]),
    ]);

    $("#results-host").replaceChildren(header, ledger, disBand, chartsRow, iqrBlock, followup);

    window.JalCharts.renderDeviationChart(
      devHost,
      state.snap.meta.features,
      FIELDS.map(f => payload[f.key]),
      state.snap.meta.training_stats,
      UNITS
    );

    if (clsOk && anoOk) {
      window.JalCharts.renderDecisionScatter(scatterHost, state.snap.samples, {
        clsCutoff: classification.threshold,
        anoCutoff: anomaly.cutoff,
        compact: true,
        highlightPoint: {
          id: data.sample_id || "Live",
          cs: classification.score,
          as: anomaly.score,
          cf: clsFlag ? 1 : 0,
          af: anoFlag ? 1 : 0,
        },
      });
    } else {
      scatterHost.replaceChildren(el("p", { style: "color:var(--muted);font-size:13px", text: "Cohort overlay unavailable because one screening model did not return a score." }));
    }
  }

  /* -------------------- VIEW 4: DISAGREEMENTS -------------------- */

  function renderDisagreements() {
    const samples = state.snap.samples;
    const n = samples.length;
    const cnt = {
      dual: samples.filter(s => s.cf && s.af).length,
      cls_only: samples.filter(s => s.cf && !s.af).length,
      ano_only: samples.filter(s => !s.cf && s.af).length,
      agree: samples.filter(s => !s.cf && !s.af).length,
    };
    const mk = (key, cls, title, val, sub) => el("button", {
      type: "button",
      class: `mx-cell ${cls}${state.disFilter === key ? " is-active" : ""}`,
      onclick: () => { state.disFilter = key; state.disPage = 0; renderDisagreements(); },
    }, [
      el("span", { class: "mx-title", text: title }),
      el("span", { class: "mx-count mono", text: String(val) }),
      el("span", { class: "mx-pct", text: `${pct(val, n)} · ${sub}` }),
    ]);

    $("#dis-matrix").replaceChildren(
      el("div"),
      el("div", { class: "mx-col", text: "Class-0 flagged" }),
      el("div", { class: "mx-col", text: "Below class-0" }),
      el("div", { class: "mx-row", text: "Anomaly flagged" }),
      mk("dual", "is-dual", "Dual flagged", cnt.dual, "both agree"),
      mk("ano_only", "is-ano", "Anomaly only", cnt.ano_only, "disagreement"),
      el("div", { class: "mx-row", text: "Typical spread" }),
      mk("cls_only", "is-cls", "Classifier only", cnt.cls_only, "disagreement"),
      mk("agree", "is-agree", "Below cutoffs", cnt.agree, "both agree")
    );

    if (!state.selectedDis) {
      state.selectedDis = samples.find(s => s.id === "WQ-0113") || samples.filter(s => !s.cf && s.af)[0] || samples[0];
    }
    renderDisInspector(state.selectedDis);
    renderDisTable();
  }

  function renderDisInspector(s) {
    state.selectedDis = s;
    const cat = sigCat(s);
    $("#dis-insp-title").textContent = `${s.id} · ${cat === "ano_only" ? "Anomaly only" : cat === "cls_only" ? "Classifier only" : cat === "dual" ? "Dual flagged" : "Below cutoffs"}`;
    const btn = $("#dis-run-live");
    btn.hidden = false;
    btn.onclick = () => loadSampleIntoEntry(s, true);

    const exBtn = $("#dis-explain-btn");
    if (exBtn) {
      exBtn.hidden = false;
      exBtn.onclick = () => {
        const p = { sample_id: s.id };
        FIELDS.forEach((f, idx) => { p[f.key] = s.f[idx]; });
        if (window.JalAnalyst) window.JalAnalyst.run("disagreement", null, { payload: p, result: null });
      };
    }

    const why = cat === "ano_only"
      ? "Low class-0 review score, yet Isolation Forest flagged a rare joint measurement pattern. Verify readings and units, then consider confirmatory lab testing."
      : cat === "cls_only"
      ? "Measurements sit inside typical training spread (no anomaly flag), yet their combination resembles historical class-0 records."
      : cat === "dual"
      ? "Both independent screening models triggered simultaneously — highest priority for laboratory follow-up."
      : "Neither model exceeded its screening threshold on this record.";

    $("#dis-insp-meta").replaceChildren(
      el("div", { class: "insp-stats" }, [
        sigInline(cat),
        el("span", { class: "mono", text: `cls ${s.cs.toFixed(3)}` }),
        el("span", { class: "mono", text: `ano ${s.as.toFixed(3)}` }),
        el("span", { text: clusterShort(s.cl) }),
      ]),
      el("p", { text: why })
    );

    window.JalCharts.renderDeviationChart($("#dis-dev-chart"), state.snap.meta.features, s.f, state.snap.meta.training_stats, UNITS);
  }

  function renderDisTable() {
    let rows = state.snap.samples.filter(s => {
      const cat = sigCat(s);
      if (state.disFilter === "disagree") return cat === "cls_only" || cat === "ano_only";
      if (state.disFilter === "all") return true;
      return cat === state.disFilter;
    });
    if (state.disSearch.trim()) {
      const q = state.disSearch.trim().toLowerCase();
      rows = rows.filter(s => s.id.toLowerCase().includes(q));
    }
    const { key, dir } = state.disSort;
    rows = [...rows].sort((a, b) => ((key === "gap" ? divergence(a) : a[key]) - (key === "gap" ? divergence(b) : b[key])) * dir);

    const ps = 14;
    const pages = Math.max(1, Math.ceil(rows.length / ps));
    state.disPage = Math.max(0, Math.min(state.disPage, pages - 1));
    const slice = rows.slice(state.disPage * ps, (state.disPage + 1) * ps);

    const tbody = $("#dis-table tbody");
    tbody.replaceChildren(...slice.map(s => {
      const cat = sigCat(s);
      const interp = cat === "ano_only" ? "Rare joint pattern" : cat === "cls_only" ? "Class-0 pattern, typical spread" : cat === "dual" ? "Both signals flagged" : "Below thresholds";
      const tr = el("tr", {
        class: state.selectedDis && state.selectedDis.id === s.id ? "is-selected" : "",
        style: "cursor:pointer",
        onclick: () => {
          renderDisInspector(s);
          $$("#dis-table tbody tr").forEach(r => r.classList.remove("is-selected"));
          tr.classList.add("is-selected");
        },
      }, [
        el("td", { class: "mono", style: "font-weight:500", text: s.id }),
        el("td", {}, sigInline(cat)),
        el("td", { class: "r mono", text: s.cs.toFixed(3) }),
        el("td", { class: "r mono", text: s.as.toFixed(3) }),
        el("td", { class: "r mono", text: divergence(s).toFixed(2) }),
        el("td", { text: clusterShort(s.cl) }),
        el("td", { style: "color:var(--ink-2)", text: interp }),
        el("td", { class: "r" }, el("button", { class: "btn btn-link", type: "button", text: "Analyse", onclick: e => { e.stopPropagation(); loadSampleIntoEntry(s, true); } })),
      ]);
      return tr;
    }));

    $("#dis-pagination").replaceChildren(
      el("span", { text: `Showing ${slice.length} of ${rows.length} samples` }),
      el("div", { class: "pager-actions" }, [
        el("button", { class: "btn btn-secondary btn-sm", type: "button", disabled: state.disPage === 0, text: "Prev", onclick: () => { state.disPage--; renderDisTable(); } }),
        el("span", { class: "mono", text: `${state.disPage + 1}/${pages}` }),
        el("button", { class: "btn btn-secondary btn-sm", type: "button", disabled: state.disPage >= pages - 1, text: "Next", onclick: () => { state.disPage++; renderDisTable(); } }),
      ])
    );
  }

  /* -------------------- VIEW 5: MODEL ANALYTICS -------------------- */

  function renderAnalytics() {
    const snap = state.snap;
    const split = state.split;

    const regData = snap.regression[split];
    $("#reg-n-tag").textContent = `n = ${regData.ridge.n}`;
    $("#reg-table tbody").replaceChildren(...[
      { key: "median", label: "Median baseline" },
      { key: "ridge", label: "Ridge (selected)" },
      { key: "random_forest", label: "Random Forest" },
    ].map(m => {
      const d = regData[m.key];
      return el("tr", { class: m.key === "ridge" ? "is-highlight" : "" }, [
        el("td", { style: m.key === "ridge" ? "font-weight:600" : "", text: m.label }),
        el("td", { class: "r mono", text: d.mae.toFixed(4) }),
        el("td", { class: "r mono", text: d.rmse.toFixed(4) }),
        el("td", { class: "r mono", text: d.r2.toFixed(4) }),
      ]);
    }));
    window.JalCharts.renderRegressionBars($("#reg-bar-chart"), regData);
    window.JalCharts.renderObservedVsPredicted($("#reg-scatter"), snap.reg_preds, snap.meta.training_stats.ph["50%"]);

    const clsData = snap.classification[split];
    $("#cls-table tbody").replaceChildren(...[
      { key: "prior", label: "Prior baseline" },
      { key: "logistic", label: "Logistic Regression" },
      { key: "random_forest", label: "Random Forest (selected)" },
    ].map(m => {
      const d = clsData[m.key];
      const c0 = d.per_class["0"];
      return el("tr", { class: m.key === "random_forest" ? "is-highlight" : "" }, [
        el("td", { style: m.key === "random_forest" ? "font-weight:600" : "", text: m.label }),
        el("td", { class: "r mono", text: c0.precision.toFixed(3) }),
        el("td", { class: "r mono", text: c0.recall.toFixed(3) }),
        el("td", { class: "r mono", text: c0["f1-score"].toFixed(3) }),
        el("td", { class: "r mono", text: d.average_precision_class_0.toFixed(3) }),
        el("td", { class: "r mono", text: d.roc_auc_class_0.toFixed(3) }),
      ]);
    }));

    renderConfusionMatrix();

    if (state.p3) {
      $("#p3-cls-table tbody").replaceChildren(...state.p3.validation.classification.models.map(m =>
        el("tr", { class: m.selected ? "is-highlight" : "" }, [
          el("td", { style: m.selected ? "font-weight:600" : "" }, [m.label, m.selected ? el("span", { class: "ref-mark", text: "retained" }) : null]),
          el("td", { class: "r mono", text: m.precision.toFixed(4) }),
          el("td", { class: "r mono", text: m.recall.toFixed(4) }),
          el("td", { class: "r mono", text: m.ap.toFixed(4) }),
        ])
      ));

      $("#p3-budget-table tbody").replaceChildren(...state.p3.validation.classification.review_budget.map(b =>
        el("tr", { class: b.active ? "is-highlight" : "" }, [
          el("td", { style: b.active ? "font-weight:600" : "" }, [`${Math.round(b.cap * 100)}%`, b.active ? el("span", { class: "ref-mark", text: "active" }) : null]),
          el("td", { class: "r mono", text: b.cutoff.toFixed(4) }),
          el("td", { class: "r mono", text: b.precision.toFixed(3) }),
          el("td", { class: "r mono", text: b.recall.toFixed(3) }),
          el("td", { class: "r mono", text: b.f1.toFixed(3) }),
        ])
      ));
    }

    const sil = split === "test" ? snap.cluster.test.silhouette : snap.cluster.validation[String(snap.cluster.selected_k)].silhouette;
    $("#clu-sil-tag").textContent = `${split === "test" ? "Test" : "Val"} ${sil.toFixed(3)}`;
    window.JalCharts.renderClusterKChart($("#clu-k-chart"), snap.cluster.validation, snap.cluster.selected_k);
    renderClusterMap();
  }

  function renderConfusionMatrix() {
    const d = state.snap.classification[state.split][state.cmModel];
    const cm = d.confusion_matrix_labels_0_1;
    const r0 = cm[0][0] + cm[0][1];
    const r1 = cm[1][0] + cm[1][1];
    const st = (val, tot, diag) => {
      const a = Math.max(0.08, Math.min(0.84, val / (tot || 1)));
      const bg = diag ? `rgba(8,127,115,${a})` : `rgba(183,121,31,${a * 0.62})`;
      const fg = a > 0.52 ? "#FFFFFF" : "#142823";
      return `background:${bg};color:${fg};`;
    };
    $("#cm-host").replaceChildren(
      el("div", { class: "cm-grid" }, [
        el("div"),
        el("div", { class: "mx-col", text: "Pred: 0 (review)" }),
        el("div", { class: "mx-col", text: "Pred: 1 (below)" }),
        el("div", { class: "mx-row", text: "Actual: 0" }),
        el("div", { class: "cm-cell", style: st(cm[0][0], r0, true) }, [el("span", { class: "cm-val mono", text: String(cm[0][0]) }), el("span", { class: "cm-pct", text: `${pct(cm[0][0], r0)} recall` })]),
        el("div", { class: "cm-cell", style: st(cm[0][1], r0, false) }, [el("span", { class: "cm-val mono", text: String(cm[0][1]) }), el("span", { class: "cm-pct", text: `${pct(cm[0][1], r0)} missed` })]),
        el("div", { class: "mx-row", text: "Actual: 1" }),
        el("div", { class: "cm-cell", style: st(cm[1][0], r1, false) }, [el("span", { class: "cm-val mono", text: String(cm[1][0]) }), el("span", { class: "cm-pct", text: `${pct(cm[1][0], r1)} extra` })]),
        el("div", { class: "cm-cell", style: st(cm[1][1], r1, true) }, [el("span", { class: "cm-val mono", text: String(cm[1][1]) }), el("span", { class: "cm-pct", text: `${pct(cm[1][1], r1)} specificity` })]),
      ]),
      el("div", { class: "cm-foot mono" }, [
        el("span", { text: `Flag rate ${(d.flag_fraction * 100).toFixed(1)}%` }),
        el("span", { text: `Balanced acc ${(d.balanced_accuracy * 100).toFixed(1)}%` }),
        el("span", { text: `n=${d.n}` }),
      ])
    );
  }

  function renderClusterMap() {
    window.JalCharts.renderClusterScatter($("#clu-scatter"), state.snap.samples, CLUSTER_AXES[state.clusterAxes], state.snap.cluster.training_profiles, s => loadSampleIntoEntry(s, true));
    $("#clu-legend").replaceChildren(
      el("span", {}, [el("i", { class: "dot-sq", style: "background:#3F5B58" }), "Cluster 0 · Higher solids"]),
      el("span", {}, [el("i", { class: "dot-sq", style: "background:#087F73" }), "Cluster 1 · Lower solids"]),
      el("span", { text: "◆ Training median" })
    );
  }

  /* -------------------- VIEW 6: BATCH CSV -------------------- */

  async function submitBatchCsv(csvText, label) {
    const st = $("#bt-status");
    st.className = "form-status";
    st.textContent = `Submitting ${label} to /api/v1/screen-csv…`;

    try {
      const res = await fetch("/api/v1/screen-csv", {
        method: "POST",
        headers: { "Content-Type": "text/csv" },
        body: csvText,
      });
      const data = await res.json();
      if (!res.ok) {
        const msg = Array.isArray(data.detail) ? data.detail.map(d => `${d.field}: ${d.message}`).join(" ") : data.detail;
        throw new Error(msg || `HTTP ${res.status}`);
      }
      state.batchRows = data.rows.map(row => ({
        ...row,
        inputs: row.measurements ? FIELDS.map(field => row.measurements[field.key]) : null,
      }));
      $("#bt-results").hidden = false;
      st.textContent = `Processed ${data.rows.length} records via /api/v1/screen-csv.`;
      renderBatch();
    } catch (err) {
      st.className = "form-status is-error";
      st.textContent = err.message || "Batch upload failed.";
    }
  }

  function renderBatch() {
    const rows = state.batchRows;
    const ok = rows.filter(r => r.result && (!r.errors || !r.errors.length));
    const errs = rows.filter(r => !r.result || (r.errors && r.errors.length));
    const flagged = ok.filter(r => r.result.classification.dataset_label === 0 || r.result.anomaly.flag);
    const disagree = ok.filter(r => (r.result.classification.dataset_label === 0) !== Boolean(r.result.anomaly.flag));

    $("#bt-metrics").replaceChildren(
      el("div", { class: "ledger-item" }, [el("span", { class: "ledger-label", text: "Records processed" }), el("span", { class: "ledger-num mono", text: String(rows.length) }), el("span", { class: "ledger-note", text: `${ok.length} valid` })]),
      el("div", { class: "ledger-item" }, [el("span", { class: "ledger-label", text: "Flagged" }), el("span", { class: "ledger-num mono is-warn", text: String(flagged.length) }), el("span", { class: "ledger-note", text: pct(flagged.length, ok.length || 1) })]),
      el("div", { class: "ledger-item" }, [el("span", { class: "ledger-label", text: "Disagreements" }), el("span", { class: "ledger-num mono is-accent", text: String(disagree.length) }), el("span", { class: "ledger-note", text: "models diverge" })]),
      el("div", { class: "ledger-item" }, [el("span", { class: "ledger-label", text: "Row errors" }), el("span", { class: `ledger-num mono${errs.length ? " is-crit" : ""}`, text: String(errs.length) }), el("span", { class: "ledger-note", text: errs.length ? "see below" : "none" })])
    );

    const filtered = rows.filter(r => {
      if (state.batchFilter === "error") return !r.result;
      if (!r.result) return state.batchFilter === "all";
      const c = r.result.classification.dataset_label === 0;
      const a = r.result.anomaly.flag === true;
      if (state.batchFilter === "flagged") return c || a;
      if (state.batchFilter === "disagree") return c !== a;
      return true;
    });

    $("#bt-table tbody").replaceChildren(...filtered.map(r => {
      if (!r.result) {
        return el("tr", {}, [
          el("td", { class: "mono", text: String(r.record) }),
          el("td", { class: "mono", text: r.sample_id || "—" }),
          el("td", {}, el("span", { class: "sig is-crit" }, [el("i", { class: "sig-dot" }), "Invalid row"])),
          el("td", { colspan: 5, style: "color:var(--critical);font-size:12.5px", text: r.errors.map(e => `${e.field}: ${e.message}`).join(" · ") }),
        ]);
      }
      const d = r.result;
      const cat = d.classification.dataset_label === 0 && d.anomaly.flag ? "dual" : d.classification.dataset_label === 0 ? "cls_only" : d.anomaly.flag ? "ano_only" : "agree";
      return el("tr", {
        style: r.inputs ? "cursor:pointer" : "",
        onclick: () => {
          if (r.inputs) {
            const payload = { sample_id: r.sample_id };
            FIELDS.forEach((f, idx) => { payload[f.key] = r.inputs[idx]; });
            state.lastResult = { data: d, payload };
            $("#nav-results-meta").textContent = r.sample_id || "batch";
            renderResults(d, payload);
            switchView("results");
          }
        },
      }, [
        el("td", { class: "mono", text: String(r.record) }),
        el("td", { class: "mono", style: "font-weight:500", text: r.sample_id || "—" }),
        el("td", {}, sigInline(cat)),
        el("td", { class: "r mono", text: fmt(d.regression.estimate, 2) }),
        el("td", { class: "r mono", text: fmt(d.classification.score, 3) }),
        el("td", { class: "r mono", text: fmt(d.anomaly.score, 3) }),
        el("td", { text: clusterShort(d.cluster.id) }),
        el("td", { style: "font-size:12.5px;color:var(--ink-2)", text: PRIORITY_TEXT[d.summary.priority] || d.summary.priority }),
      ]);
    }));
  }

  function downloadFile(name, text, mime) {
    const blob = new Blob([text], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  }

  function wireBatch() {
    const drop = $("#bt-drop");
    const fileIn = $("#bt-file");
    drop.addEventListener("click", () => fileIn.click());
    drop.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileIn.click(); } });
    drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("is-dragover"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("is-dragover"));
    drop.addEventListener("drop", async e => {
      e.preventDefault(); drop.classList.remove("is-dragover");
      const f = e.dataTransfer.files[0];
      if (f) submitBatchCsv(await f.text(), f.name);
    });
    fileIn.addEventListener("change", async () => {
      if (fileIn.files[0]) submitBatchCsv(await fileIn.files[0].text(), fileIn.files[0].name);
      fileIn.value = "";
    });

    $("#bt-template").addEventListener("click", () => {
      const hdr = ["sample_id", ...FIELDS.map(f => f.key)].join(",");
      const ex = state.snap.samples.find(s => s.id === "WQ-0113") || state.snap.samples[0];
      downloadFile("jalrakshak_template.csv", `${hdr}\n${ex.id},${ex.f.map(v => v ?? "").join(",")}\n`, "text/csv;charset=utf-8");
    });

    $("#bt-demo").addEventListener("click", () => {
      const pool = state.snap.samples.filter(s => s.f.filter(v => v === null).length <= 1);
      const pick = [
        ...pool.filter(s => s.cf && s.af).slice(0, 3),
        state.snap.samples.find(s => s.id === "WQ-0047"),
        ...pool.filter(s => s.cf && !s.af && s.id !== "WQ-0047").slice(0, 2),
        state.snap.samples.find(s => s.id === "WQ-0113"),
        ...pool.filter(s => !s.cf && s.af && s.id !== "WQ-0113").slice(0, 2),
        ...pool.filter(s => !s.cf && !s.af).slice(0, 3),
      ].filter(Boolean);
      const lines = [["sample_id", ...FIELDS.map(f => f.key)].join(",")];
      pick.forEach(s => lines.push([s.id, ...s.f.map(v => v ?? "")].join(",")));
      submitBatchCsv(lines.join("\n") + "\n", "12-sample demo CSV");
    });

    $("#bt-explain").addEventListener("click", () => {
      const valid = state.batchRows.filter(r => r.result && r.inputs).slice(0, 100).map(r => {
        const obj = { sample_id: r.sample_id };
        FIELDS.forEach((f, idx) => { obj[f.key] = r.inputs[idx]; });
        return obj;
      });
      if (valid.length && window.JalAnalyst) window.JalAnalyst.run("batch", null, null, valid);
    });

    $("#bt-export").addEventListener("click", () => {
      const lines = ["record,sample_id,priority,ph_estimate,class0_score,dataset_label,anomaly_score,anomaly_flag,cluster_id,errors"];
      state.batchRows.forEach(r => {
        if (!r.result) {
          lines.push([r.record, r.sample_id || "", "error", "", "", "", "", "", "", `"${r.errors.map(e => `${e.field}: ${e.message}`).join("; ").replace(/"/g, '""')}"`].join(","));
        } else {
          const d = r.result;
          lines.push([r.record, r.sample_id || "", d.summary.priority, d.regression.estimate ?? "", d.classification.score ?? "", d.classification.dataset_label ?? "", d.anomaly.score ?? "", d.anomaly.flag ?? "", d.cluster.id ?? "", ""].join(","));
        }
      });
      downloadFile("jalrakshak_batch_results.csv", lines.join("\n"), "text/csv;charset=utf-8");
    });

    $$("#bt-filter button").forEach(b => b.addEventListener("click", () => {
      state.batchFilter = b.dataset.bf;
      $$("#bt-filter button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderBatch();
    }));
  }

  /* -------------------- EVENTS & BOOT -------------------- */

  function wire() {
    $$(".nav-item").forEach(b => b.addEventListener("click", () => switchView(b.dataset.view)));
    $$("[data-goto]").forEach(b => b.addEventListener("click", () => switchView(b.dataset.goto)));

    const mBtn = $("#mobile-menu-btn");
    const cBtn = $("#sidebar-close-btn");
    const bd = $("#sidebar-backdrop");
    if (mBtn) mBtn.addEventListener("click", () => setMenuOpen(true));
    if (cBtn) cBtn.addEventListener("click", () => setMenuOpen(false));
    if (bd) bd.addEventListener("click", () => setMenuOpen(false));
    document.addEventListener("keydown", e => {
      if (e.key === "Escape") setMenuOpen(false);
    });

    $$("#ov-queue-filter button").forEach(b => b.addEventListener("click", () => {
      state.queueFilter = b.dataset.q;
      $$("#ov-queue-filter button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderOverviewQueue();
    }));

    $("#entry-form").addEventListener("submit", submitEntryForm);
    ["#btn-clear-form", "#btn-clear-bottom"].forEach(s => $(s).addEventListener("click", clearEntryForm));
    const loadDemo = () => {
      const p = state.presets.find(x => x.key === "ano_only") || state.presets[0];
      if (p) loadSampleIntoEntry(p.sample, true);
    };
    $("#btn-load-demo").addEventListener("click", () => {
      const p = state.presets.find(x => x.key === "ano_only") || state.presets[0];
      if (p) loadSampleIntoEntry(p.sample, false);
    });
    $("#empty-demo-btn").addEventListener("click", loadDemo);

    $("#dis-search").addEventListener("input", e => { state.disSearch = e.target.value; state.disPage = 0; renderDisTable(); });
    $("#dis-reset").addEventListener("click", () => { state.disFilter = "disagree"; state.disSearch = ""; $("#dis-search").value = ""; state.disPage = 0; renderDisagreements(); });
    $$("#dis-table .sort-btn").forEach(b => b.addEventListener("click", () => {
      const k = b.dataset.sort;
      state.disSort = state.disSort.key === k ? { key: k, dir: -state.disSort.dir } : { key: k, dir: -1 };
      renderDisTable();
    }));

    $$("#split-toggle button").forEach(b => b.addEventListener("click", () => {
      state.split = b.dataset.split;
      $$("#split-toggle button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderAnalytics();
    }));
    $$("#cm-toggle button").forEach(b => b.addEventListener("click", () => {
      state.cmModel = b.dataset.cm;
      $$("#cm-toggle button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderConfusionMatrix();
    }));
    $$("#clu-axis-toggle button").forEach(b => b.addEventListener("click", () => {
      state.clusterAxes = b.dataset.ax;
      $$("#clu-axis-toggle button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderClusterMap();
    }));

    wireBatch();
  }

  async function init() {
    wire();
    const portal = window.JalPortalReady ? await window.JalPortalReady : { mode: "local" };
    state.portalMode = portal.mode;
    if (portal.mode === "login" || portal.mode === "job") {
      // Do not request protected snapshots or health while unauthenticated or before selecting a job.
      return;
    }

    const h = window.location.hash.replace("#", "");
    if (VIEWS.has(h)) switchView(h, true);
    probeHealth();

    try {
      const [sRes, p3Res] = await Promise.all([
        fetch("/evaluation_snapshot.json", { cache: "no-store" }),
        fetch("/phase3_snapshot.json", { cache: "no-store" }),
      ]);
      if (!sRes.ok) throw new Error("Failed to load evaluation_snapshot.json");
      state.snap = await sRes.json();
      if (p3Res.ok) state.p3 = await p3Res.json();
      $("#limitation-text").textContent = state.snap.meta.limitation;
      buildEntryForm();
      renderOverview();
      renderDisagreements();
      renderAnalytics();
    } catch (err) {
      $("#ov-metrics").replaceChildren(
        el("div", { class: "ledger-item", style: "grid-column:1/-1;color:var(--critical)", text: `Snapshot load error: ${err.message}` })
      );
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
