/* Project JalRakshak — Core Screening, Job-Scoped Overview & Global Evidence App (v4) */
(function () {
  "use strict";

  const FIELDS = [
    { key: "ph", label: "pH", unit: "pH (0–14)", nullable: true, max: 14, desc: "Acidity or alkalinity level; regression target." },
    { key: "Hardness", label: "Hardness", unit: "mg/L", nullable: false, desc: "Dissolved calcium and magnesium." },
    { key: "Solids", label: "Dissolved solids", unit: "source ppm", nullable: false, desc: "Total dissolved minerals and salts." },
    { key: "Chloramines", label: "Chloramines", unit: "source scale", nullable: false, desc: "Disinfectant residual." },
    { key: "Sulfate", label: "Sulfate", unit: "mg/L", nullable: true, desc: "Dissolved sulfate ions." },
    { key: "Conductivity", label: "Conductivity", unit: "µS/cm", nullable: false, desc: "Electrical conductance / ionic strength." },
    { key: "Organic_carbon", label: "Organic carbon", unit: "source scale", nullable: false, desc: "Total organic carbon." },
    { key: "Trihalomethanes", label: "Trihalomethanes", unit: "source scale", nullable: true, desc: "Disinfection byproduct concentration." },
    { key: "Turbidity", label: "Turbidity", unit: "NTU", nullable: false, desc: "Optical cloudiness from particulates." },
  ];

  const WORKSHEET_GROUPS = [
    { title: "Acidity & minerals", keys: ["ph", "Hardness", "Sulfate"] },
    { title: "Solids & ionic strength", keys: ["Solids", "Conductivity"] },
    { title: "Disinfection, organics & clarity", keys: ["Chloramines", "Organic_carbon", "Trihalomethanes", "Turbidity"] },
  ];

  const UNITS = Object.fromEntries(FIELDS.map(f => [f.key, f.unit.replace(" (0–14)", "")]));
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

  const ALL_VIEWS = new Set([
    "overview", "entry", "results", "batch", "disagreements", "analytics",
    "v-complaints", "v-submit", "v-account",
    "adm-overview", "adm-approvals", "adm-complaints", "adm-jobs", "adm-requests",
    "op-jobs", "op-requests",
  ]);

  const state = {
    snap: null,
    p3: null,
    presets: [],
    view: "overview",
    portalMode: "local",
    activeJob: null,
    lastResult: null,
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

  function sigTag(cat) {
    const map = {
      dual: { cls: "bad", label: "Dual flagged" },
      cls_only: { cls: "warn", label: "Classifier only" },
      ano_only: { cls: "bad", label: "Anomaly only" },
      agree: { cls: "", label: "Below cutoffs" },
      insufficient: { cls: "warn", label: "Insufficient data" },
    };
    const m = map[cat] || map.agree;
    return el("span", { class: `tag ${m.cls}`, text: m.label });
  }

  function divergence(s) {
    const cCut = state.snap.classification.thresholds.random_forest;
    const aCut = state.snap.anomaly.cutoff;
    return Math.abs((s.cs - cCut) / 0.16 - (s.as - aCut) / 0.04);
  }

  function setMenuOpen(open) {
    $("#rail").classList.toggle("open", open);
    $("#rail-backdrop").classList.toggle("open", open);
    $("#mobile-menu-btn").setAttribute("aria-expanded", String(open));
    document.body.classList.toggle("is-locked", open);
  }

  function switchView(view) {
    if (!ALL_VIEWS.has(view)) view = "overview";
    state.view = view;
    $$(".view").forEach(v => v.classList.toggle("is-active", v.id === `view-${view}`));
    $$(".rail-link").forEach(b => {
      if (b.dataset.view === view) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    setMenuOpen(false);
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  /* ==================== JOB-SCOPED OVERVIEW (NO STALE DATA / EMPTY STATE) ==================== */

  async function onJobChanged(job) {
    state.activeJob = job;
    state.lastResult = null;
    state.batchRows = [];
    $("#bt-results").hidden = true;
    clearEntryForm(true);
    $("#results-host").replaceChildren(
      el("div", { class: "empty" }, [
        el("div", { class: "empty-mark", text: "≈" }),
        el("div", {}, [
          el("h3", { id: "res-title", text: "No sample analysed in this job yet" }),
          el("p", { text: "Submit measurements in Manual entry or upload a CSV to populate results for the active job." }),
        ]),
        el("button", { class: "btn", type: "button", text: "Open manual entry", onclick: () => switchView("entry") }),
      ])
    );
    await renderOverview();
  }

  async function renderOverview() {
    const host = $("#ov-dynamic-host");
    if (!host) return;

    // 1. Authenticated workspace mode — strictly job-scoped data!
    if (state.portalMode === "workspace") {
      if (!state.activeJob) {
        host.replaceChildren(
          el("div", { class: "page-head" }, [
            el("div", {}, [
              el("span", { class: "eyebrow", text: "Current job" }),
              el("h1", { id: "ov-title", text: "Select a job to begin" }),
              el("p", { text: "Operational screening jobs remain completely isolated from one another and from the Default Demo Job." }),
            ]),
          ]),
          el("div", { class: "empty" }, [
            el("div", { class: "empty-mark", text: "∅" }),
            el("div", {}, [
              el("h3", { text: "No job currently open" }),
              el("p", { text: "Open an assigned operational job or the clearly labelled Default Demo Job." }),
            ]),
            el("button", {
              class: "btn", type: "button", text: "View jobs",
              onclick: () => window.JalPortal.navigate(window.JalPortal.getUser().role === "admin" ? "adm-jobs" : "op-jobs"),
            }),
          ])
        );
        return;
      }

      try {
        const [sumRes, histRes] = await Promise.all([
          fetch("/api/v1/jobs/summary", { cache: "no-store" }),
          fetch("/api/v1/jobs/history", { cache: "no-store" }),
        ]);
        const summary = sumRes.ok ? await sumRes.json() : null;
        const history = histRes.ok ? await histRes.json() : { samples: [], analyst: [] };
        if (!summary) throw new Error("Could not load job summary.");

        const isDemo = Boolean(summary.is_demo);
        const samples = history.samples || [];

        const head = el("div", { class: "page-head" }, [
          el("div", {}, [
            el("span", { class: "eyebrow", text: isDemo ? "DEFAULT DEMO JOB · PRELOADED REFERENCE" : "OPERATIONAL SCREENING JOB" }),
            el("h1", { id: "ov-title", text: summary.job_name }),
            el("p", { text: isDemo ? "Separated demonstration workspace containing preloaded reference records screened with genuine model outputs." : "Strictly scoped to samples submitted inside this job. Offline model metrics live separately in Model evidence." }),
          ]),
          el("div", { class: "head-actions" }, [
            el("button", { class: "btn secondary", type: "button", text: "Batch CSV", onclick: () => switchView("batch") }),
            el("button", { class: "btn", type: "button", text: "Manual sample entry", onclick: () => switchView("entry") }),
          ]),
        ]);

        const banner = isDemo
          ? el("div", { class: "banner" }, [
              el("span", {}, [el("strong", { text: "Demonstration data. " }), "These records belong exclusively to the Default Demo Job and never appear inside newly created operational jobs."]),
              el("span", { class: "tag pending", text: "DEMO JOB" }),
            ])
          : el("div", { class: "banner is-mineral" }, [
              el("span", {}, [el("strong", { text: "Job-specific statistics. " }), "Every count below reflects only samples saved in this job."]),
              el("span", { class: "tag", text: "OPERATIONAL" }),
            ]);

        const ledger = el("div", { class: "ledger" }, [
          el("div", { class: "ledger-item" }, [el("span", { text: "Submitted samples" }), el("strong", { text: String(summary.sample_count) }), el("small", { text: isDemo ? "Demo job records" : "Job-scoped only" })]),
          el("div", { class: "ledger-item" }, [el("span", { text: "Flagged for follow-up" }), el("strong", { class: summary.flagged_count ? "warn" : "", text: String(summary.flagged_count) }), el("small", { text: `${summary.dual_flagged_count} dual flagged` })]),
          el("div", { class: "ledger-item" }, [el("span", { text: "Model disagreements" }), el("strong", { class: summary.disagreement_count ? "mineral" : "", text: String(summary.disagreement_count) }), el("small", { text: `${summary.classifier_only_count} cls · ${summary.anomaly_only_count} ano` })]),
          el("div", { class: "ledger-item" }, [el("span", { text: "Analyst briefings" }), el("strong", { text: String(summary.analyst_count) }), el("small", { text: `${summary.open_operator_requests} open requests` })]),
        ]);

        if (!samples.length) {
          host.replaceChildren(
            head,
            banner,
            ledger,
            el("div", { class: "empty" }, [
              el("div", { class: "empty-mark", text: "0" }),
              el("div", {}, [
                el("h3", { text: "No samples submitted yet" }),
                el("p", { text: "This operational job is completely empty—zero preloaded samples, zero predictions, and zero analysis history. Submit a manual sample or upload a CSV file to begin screening." }),
              ]),
              el("div", { class: "head-actions" }, [
                el("button", { class: "btn", type: "button", text: "Analyse first sample", onclick: () => switchView("entry") }),
              ]),
            ])
          );
          return;
        }

        const table = el("div", { class: "panel" }, [
          el("div", { class: "panel-head" }, [
            el("div", {}, [
              el("h2", { text: "Job screening history" }),
              el("p", { class: "panel-sub", text: `${samples.length} screened sample(s) saved in this job. Click any row to inspect its full Analysis Results view.` }),
            ]),
          ]),
          el("div", { class: "table-wrap" }, [
            el("table", {}, [
              el("thead", {}, el("tr", {}, [
                el("th", { text: "Sample ID" }),
                el("th", { text: "Signal" }),
                el("th", { class: "r", text: "pH est." }),
                el("th", { class: "r", text: "Class-0" }),
                el("th", { class: "r", text: "Anomaly" }),
                el("th", { text: "Profile" }),
                el("th", { class: "r", text: "Action" }),
              ])),
              el("tbody", {}, samples.slice().reverse().map(row => {
                const r = row.result;
                const cf = r.classification && r.classification.dataset_label === 0;
                const af = r.anomaly && r.anomaly.flag === true;
                const cat = cf && af ? "dual" : cf ? "cls_only" : af ? "ano_only" : "agree";
                const payload = { sample_id: r.sample_id, ...(row.measurements || {}) };
                return el("tr", {
                  style: "cursor:pointer",
                  onclick: () => {
                    state.lastResult = { data: r, payload };
                    renderResults(r, payload);
                    switchView("results");
                  },
                }, [
                  el("td", { class: "mono", style: "font-weight:600", text: r.sample_id || `#${row.id}` }),
                  el("td", {}, sigTag(cat)),
                  el("td", { class: "r mono", text: fmt(r.regression && r.regression.estimate, 2) }),
                  el("td", { class: "r mono", text: fmt(r.classification && r.classification.score, 3) }),
                  el("td", { class: "r mono", text: fmt(r.anomaly && r.anomaly.score, 3) }),
                  el("td", { text: r.cluster && r.cluster.status === "ok" ? clusterShort(r.cluster.id) : "—" }),
                  el("td", { class: "r" }, el("button", { type: "button", class: "text-btn", text: "Inspect" })),
                ]);
              })),
            ]),
          ]),
        ]);

        host.replaceChildren(head, banner, ledger, table);
      } catch (err) {
        host.replaceChildren(el("div", { class: "banner", text: `Could not load job data: ${err.message}` }));
      }
      return;
    }

    // 2. Local unauthenticated mode (member4_api:app) — full global observatory view!
    if (!state.snap) return;
    const snap = state.snap;
    const samples = snap.samples;
    const n = samples.length;
    const nDual = samples.filter(s => s.cf && s.af).length;
    const nCls = samples.filter(s => s.cf && !s.af).length;
    const nAno = samples.filter(s => !s.cf && s.af).length;

    const scatterHost = el("div", { class: "chart-frame" });
    host.replaceChildren(
      el("div", { class: "page-head" }, [
        el("div", {}, [
          el("span", { class: "eyebrow", text: "Local unauthenticated demo · offline cohort n=656" }),
          el("h1", { id: "ov-title", text: "Water screening overview" }),
          el("p", { text: "Four independent screening signals across 656 held-out water records—highlighting classifier–anomaly disagreements for confirmatory lab testing." }),
        ]),
        el("div", { class: "head-actions" }, [
          el("button", { class: "btn secondary", type: "button", text: "Model disagreements", onclick: () => switchView("disagreements") }),
          el("button", { class: "btn", type: "button", text: "Analyse a sample", onclick: () => switchView("entry") }),
        ]),
      ]),
      el("div", { class: "ledger" }, [
        el("div", { class: "ledger-item" }, [el("span", { text: "Held-out records" }), el("strong", { text: String(n) }), el("small", { text: `of ${snap.meta.clean_rows.toLocaleString()} cleaned` })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Flagged by either model" }), el("strong", { class: "warn", text: String(nDual + nCls + nAno) }), el("small", { text: pct(nDual + nCls + nAno, n) })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Model disagreements" }), el("strong", { class: "mineral", text: String(nCls + nAno) }), el("small", { text: `${pct(nCls + nAno, n)} diverge` })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Dual-flagged priority" }), el("strong", { class: "crit", text: String(nDual) }), el("small", { text: `${pct(nDual, n)} priority` })]),
      ]),
      el("div", { class: "panel" }, [
        el("div", { class: "panel-head" }, [
          el("div", {}, [
            el("h2", { text: "Classification vs. anomaly decision space" }),
            el("p", { class: "panel-sub", text: "Click any point to load it into Manual entry and run live inference." }),
          ]),
        ]),
        scatterHost,
        el("div", { class: "chart-legend" }, [
          el("span", {}, [el("i", { class: "dot-sq", style: "background:#6f1d1b" }), `Dual (${nDual})`]),
          el("span", {}, [el("i", { class: "dot-sq", style: "background:#a66a12" }), `Classifier only (${nCls})`]),
          el("span", {}, [el("i", { class: "dot-sq", style: "background:#a83a32" }), `Anomaly only (${nAno})`]),
          el("span", {}, [el("i", { class: "dot-sq", style: "background:#16776b" }), `Below cutoffs (${n - nDual - nCls - nAno})`]),
        ]),
      ])
    );

    window.JalCharts.renderDecisionScatter(scatterHost, samples, {
      clsCutoff: snap.classification.thresholds.random_forest,
      anoCutoff: snap.anomaly.cutoff,
      onSelect: s => loadSampleIntoEntry(s, true),
    });
  }

  /* ==================== MANUAL ENTRY WORKSHEET ==================== */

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
        $("#entry-status").textContent = `Loaded ${p.id}. Click Analyse Sample to submit.`;
      },
    })));

    $("#entry-groups").replaceChildren(...WORKSHEET_GROUPS.map(g =>
      el("div", { class: "measure-group" }, [
        el("h3", { text: g.title }),
        el("div", { class: "measure-fields" }, g.keys.map(key => {
          const f = FIELD_MAP[key];
          const range = state.snap.meta.training_ranges[f.key];
          const rTxt = range
            ? `Train: ${f.key === "Solids" ? Math.round(range[0]).toLocaleString() : range[0].toFixed(1)}–${f.key === "Solids" ? Math.round(range[1]).toLocaleString() : range[1].toFixed(1)}`
            : "";
          const inp = el("input", {
            id: `in-${f.key}`,
            class: "input mono",
            type: "number",
            inputmode: "decimal",
            step: "any",
            min: "0",
            max: f.max !== undefined ? String(f.max) : null,
            placeholder: "Leave empty if unavailable",
          });
          inp.addEventListener("input", () => clearFieldErr(f.key));
          return el("div", { class: "field" }, [
            el("label", { for: `in-${f.key}`, text: `${f.label} · ${f.unit}` }),
            inp,
            el("small", { text: `${f.desc} ${rTxt}` }),
            el("span", { class: "field-err", id: `err-${f.key}`, hidden: true }),
          ]);
        })),
      ])
    ));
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

  function clearEntryForm(silent) {
    if (!$("#in-sample-id")) return;
    $("#in-sample-id").value = "";
    $$(".preset-tab").forEach(b => b.classList.remove("is-active"));
    FIELDS.forEach(f => {
      clearFieldErr(f.key);
      const inp = $(`#in-${f.key}`);
      if (inp) inp.value = "";
    });
    if (!silent) {
      $("#entry-status").className = "status-msg";
      $("#entry-status").textContent = "Form cleared.";
    }
  }

  function readEntryPayload() {
    FIELDS.forEach(f => clearFieldErr(f.key));
    const payload = { sample_id: $("#in-sample-id").value.trim() || null };
    let valid = true;

    FIELDS.forEach(f => {
      const raw = $(`#in-${f.key}`).value.trim();
      if (raw === "") {
        payload[f.key] = null;
      } else {
        const n = Number(raw);
        if (!Number.isFinite(n) || n < 0 || (f.key === "ph" && n > 14)) {
          showFieldErr(f.key, f.key === "ph" ? "Enter a pH between 0 and 14." : "Enter a finite nonnegative number.");
          valid = false;
        } else payload[f.key] = n;
      }
    });

    return { payload, valid };
  }

  async function submitEntryForm(ev) {
    if (ev) ev.preventDefault();
    const status = $("#entry-status");
    const btn = $("#btn-analyse");
    const { payload, valid } = readEntryPayload();
    if (!valid) {
      status.className = "status-msg error";
      status.textContent = "Correct the highlighted measurements before submitting.";
      return;
    }

    btn.disabled = true;
    btn.textContent = "Analysing…";
    status.className = "status-msg";
    status.textContent = "Running /api/v1/screen…";

    try {
      const res = await fetch("/api/v1/screen?missing_policy=validated", {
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
      renderResults(data, payload);
      switchView("results");
      if (window.JalPortal) window.JalPortal.toast(`Screened ${data.sample_id || "sample"}.`);
      status.textContent = `Completed ${data.sample_id || "sample"}.`;
    } catch (err) {
      status.className = "status-msg error";
      status.textContent = err.message || "Screening request failed.";
    } finally {
      btn.disabled = false;
      btn.textContent = "Analyse Sample";
    }
  }

  /* ==================== ANALYSIS RESULTS ==================== */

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
    const disagrees = clsOk && anoOk && (clsFlag !== anoFlag);
    const cat = data.measurement_evidence?.status === "insufficient" ? "insufficient" : clsFlag && anoFlag ? "dual" : clsFlag ? "cls_only" : anoFlag ? "ano_only" : "agree";

    if (window.JalAnalyst) window.JalAnalyst.setContext(payload, data);

    const hero = el("header", { class: "result-hero" }, [
      el("div", {}, [
        el("span", { class: "eyebrow", text: `${data.sample_id || "Unnamed sample"} · Live screening output` }),
        el("h1", { id: "res-title", text: summary.action }),
        el("p", { text: `${disagrees ? "Signals disagree — review both components separately. " : ""}${summary.limitation}` }),
        summary.reasons.length ? el("ul", {}, summary.reasons.map(r => el("li", { text: r }))) : null,
        data.measurement_evidence?.message ? el("p", { text: data.measurement_evidence.message }) : null,
        ...Object.entries(data.measurement_evidence?.estimated || {}).map(([key, value]) =>
          el("p", { text: `${FIELD_MAP[key]?.label || key}: ${fmt(value.value,3)} ${FIELD_MAP[key]?.unit || ""} estimated. ${value.nominal_coverage*100}% nominal interval ${fmt(value.lower,3)}?${fmt(value.upper,3)}.` })),

      ]),
      el("div", { class: "result-hero-side" }, [
        el("div", {}, [
          sigTag(cat),
          el("div", { class: "mono", style: "font-size:11.5px;color:rgba(255,255,255,.7);margin-top:8px", text: `Priority: ${PRIORITY_TEXT[summary.priority] || summary.priority}` }),
        ]),
        el("div", { class: "result-hero-actions" }, [
          el("button", { class: "btn light small", type: "button", text: disagrees ? "Explain disagreement" : "Explain results", onclick: () => window.JalAnalyst.run(disagrees ? "disagreement" : "sample", null, { payload, result: data }) }),
          el("button", { class: "btn ghost-light small", type: "button", text: "Lab follow-up report", onclick: () => window.JalAnalyst.run("lab_report", null, { payload, result: data }) }),
          el("button", { class: "btn ghost-light small", type: "button", text: "Edit measurements", onclick: () => switchView("entry") }),
        ]),
      ]),
    ]);

    const readouts = el("div", { class: "readouts" }, [
      el("div", { class: "readout" }, [
        el("span", { text: "pH estimate · Ridge" }),
        el("strong", { text: regression.status === "ok" ? `${fmt(regression.estimate, 2)}` : "—" }),
        regression.status === "ok" ? [
          el("small", { text: `Observed: ${regression.observed === null ? "blank" : fmt(regression.observed, 2)} · Residual: ${regression.residual === null ? "—" : (regression.residual >= 0 ? "+" : "") + fmt(regression.residual, 2)}` }),
          renderAxisScale(regression.estimate, regression.observed, 0, 14, "#0b3b36", ["0", "7.0", "14"]),
          el("div", { class: "caveat", text: "Weak signal (test R² 0.007). Always measure pH directly." }),
        ] : null,
      ]),
      el("div", { class: "readout" }, [
        el("span", { text: "Class-0 review score · RF" }),
        el("strong", { class: clsFlag ? "warn" : "", text: clsOk ? fmt(classification.score, 3) : "—" }),
        clsOk ? [
          el("small", { text: `Label ${classification.dataset_label} vs cutoff ${fmt(classification.threshold, 3)}` }),
          renderAxisScale(classification.score, classification.threshold, 0, 1, clsFlag ? "#a66a12" : "#16776b", ["0.00", `cut ${fmt(classification.threshold, 2)}`, "1.00"]),
          el("div", { class: "caveat", text: "Review score — not a calibrated probability." }),
        ] : null,
      ]),
      el("div", { class: "readout" }, [
        el("span", { text: "Anomaly score · IsoForest" }),
        el("strong", { class: anoFlag ? "crit" : "", text: anoOk ? fmt(anomaly.score, 3) : "—" }),
        anoOk ? [
          el("small", { text: `${anoFlag ? "Unusual pattern" : "Typical spread"} vs cutoff ${fmt(anomaly.cutoff, 3)}` }),
          renderAxisScale(anomaly.score, anomaly.cutoff, 0.30, 0.65, anoFlag ? "#a83a32" : "#16776b", ["0.30", `cut ${fmt(anomaly.cutoff, 2)}`, "0.65"]),
          el("div", { class: "caveat", text: "Independent of historical labels." }),
        ] : null,
      ]),
      el("div", { class: "readout" }, [
        el("span", { text: "Water profile · K-Means" }),
        el("strong", { style: "font-size:22px;margin-top:14px", text: cluster.status === "ok" ? cluster.label : "—" }),
        cluster.status === "ok" ? [
          ...cluster.comparisons.map(c => el("small", { class: "mono", text: `${c.feature}: ${c.observed === null ? "blank" : c.feature === "Solids" ? Math.round(c.observed).toLocaleString() : c.observed.toFixed(1)} vs ${c.feature === "Solids" ? Math.round(c.median).toLocaleString() : c.median.toFixed(1)}` })),
          el("div", { class: "caveat", text: "Descriptive only (test sil. 0.075)." }),
        ] : null,
      ]),
    ]);

    const devHost = el("div", { class: "chart-frame" });
    const scatterHost = el("div", { class: "chart-frame" });
    const charts = el("div", { class: "split-even" }, [
      el("div", { class: "panel" }, [
        el("h3", { text: "Parameter deviation profile (±σ)" }),
        el("p", { class: "panel-sub", text: "Observed values compared with training distribution." }),
        devHost,
      ]),
      el("div", { class: "panel" }, [
        el("h3", { text: "Reference cohort position" }),
        el("p", { class: "panel-sub", text: "This live sample pinned against 656 offline holdout records (reference context, not job counts)." }),
        scatterHost,
      ]),
    ]);

    const devs = Array.isArray(anomaly.deviations) ? anomaly.deviations : [];
    const iqrBlock = devs.length ? el("div", { class: "panel" }, [
      el("h3", { text: "Top reference differences (training IQR)" }),
      el("p", { class: "panel-sub", text: "Descriptive distances from training medians (distinct from joint Isolation Forest attribution)." }),
      el("div", { class: "table-wrap", style: "margin-top:12px" }, [
        el("table", {}, [
          el("thead", {}, el("tr", {}, [el("th", { text: "Parameter" }), el("th", { class: "r", text: "Observed" }), el("th", { class: "r", text: "Training median" }), el("th", { class: "r", text: "Offset (IQR)" })])),
          el("tbody", {}, devs.map(d => el("tr", {}, [
            el("td", { style: "font-weight:600", text: d.feature }),
            el("td", { class: "r mono", text: d.feature === "Solids" ? Math.round(d.observed).toLocaleString() : d.observed.toFixed(2) }),
            el("td", { class: "r mono", text: d.feature === "Solids" ? Math.round(d.training_median).toLocaleString() : d.training_median.toFixed(2) }),
            el("td", { class: "r mono", style: "color:var(--red);font-weight:600", text: `${d.offset_in_iqrs >= 0 ? "+" : ""}${d.offset_in_iqrs.toFixed(2)} IQR` }),
          ]))),
        ]),
      ]),
    ]) : null;

    $("#results-host").replaceChildren(...[hero, readouts, charts, iqrBlock].filter(Boolean));

    if (state.snap) {
      window.JalCharts.renderDeviationChart(devHost, state.snap.meta.features, FIELDS.map(f => payload[f.key]), state.snap.meta.training_stats, UNITS);
      if (clsOk && anoOk) {
        window.JalCharts.renderDecisionScatter(scatterHost, state.snap.samples, {
          clsCutoff: classification.threshold,
          anoCutoff: anomaly.cutoff,
          compact: true,
          highlightPoint: { id: data.sample_id || "Live", cs: classification.score, as: anomaly.score, cf: clsFlag ? 1 : 0, af: anoFlag ? 1 : 0 },
        });
      }
    }
  }

  /* ==================== DISAGREEMENTS & GLOBAL ANALYTICS ==================== */

  function renderDisagreements() {
    if (!state.snap) return;
    const samples = state.snap.samples;
    const n = samples.length;
    const cnt = {
      dual: samples.filter(s => s.cf && s.af).length,
      cls_only: samples.filter(s => s.cf && !s.af).length,
      ano_only: samples.filter(s => !s.cf && s.af).length,
      agree: samples.filter(s => !s.cf && !s.af).length,
    };
    const mk = (key, cls, title, val) => el("button", {
      type: "button",
      class: `mx-cell ${cls}${state.disFilter === key ? " is-active" : ""}`,
      onclick: () => { state.disFilter = key; state.disPage = 0; renderDisagreements(); },
    }, [
      el("span", { class: "mx-title", text: title }),
      el("span", { class: "mx-count", text: String(val) }),
      el("span", { class: "mx-pct mono", text: pct(val, n) }),
    ]);

    $("#dis-matrix").replaceChildren(
      el("div"),
      el("div", { class: "mx-col", text: "Class-0 flagged" }),
      el("div", { class: "mx-col", text: "Below class-0" }),
      el("div", { class: "mx-row", text: "Anomaly" }),
      mk("dual", "is-dual", "Dual flagged", cnt.dual),
      mk("ano_only", "is-ano", "Anomaly only", cnt.ano_only),
      el("div", { class: "mx-row", text: "Typical" }),
      mk("cls_only", "is-cls", "Classifier only", cnt.cls_only),
      mk("agree", "is-agree", "Below cutoffs", cnt.agree)
    );

    if (!state.selectedDis) state.selectedDis = samples.find(s => s.id === "WQ-0113") || samples[0];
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
    exBtn.hidden = false;
    exBtn.onclick = () => {
      const p = { sample_id: s.id };
      FIELDS.forEach((f, idx) => { p[f.key] = s.f[idx]; });
      window.JalAnalyst.run("disagreement", null, { payload: p, result: null });
    };
    $("#dis-insp-meta").replaceChildren(
      el("div", { style: "display:flex;gap:14px;flex-wrap:wrap;font-size:12.5px" }, [sigTag(cat), el("span", { class: "mono", text: `cls ${s.cs.toFixed(3)}` }), el("span", { class: "mono", text: `ano ${s.as.toFixed(3)}` })])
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
    if (state.disSearch.trim()) rows = rows.filter(s => s.id.toLowerCase().includes(state.disSearch.trim().toLowerCase()));
    const { key, dir } = state.disSort;
    rows = [...rows].sort((a, b) => ((key === "gap" ? divergence(a) : a[key]) - (key === "gap" ? divergence(b) : b[key])) * dir);
    const ps = 12;
    const pages = Math.max(1, Math.ceil(rows.length / ps));
    state.disPage = Math.max(0, Math.min(state.disPage, pages - 1));
    const slice = rows.slice(state.disPage * ps, (state.disPage + 1) * ps);

    $("#dis-table tbody").replaceChildren(...slice.map(s => el("tr", {
      style: "cursor:pointer",
      onclick: () => renderDisInspector(s),
    }, [
      el("td", { class: "mono", style: "font-weight:600", text: s.id }),
      el("td", {}, sigTag(sigCat(s))),
      el("td", { class: "r mono", text: s.cs.toFixed(3) }),
      el("td", { class: "r mono", text: s.as.toFixed(3) }),
      el("td", { class: "r mono", text: divergence(s).toFixed(2) }),
      el("td", { text: clusterShort(s.cl) }),
      el("td", { class: "r" }, el("button", { type: "button", class: "text-btn", text: "Analyse", onclick: e => { e.stopPropagation(); loadSampleIntoEntry(s, true); } })),
    ])));

    $("#dis-pagination").replaceChildren(
      el("span", { text: `Showing ${slice.length} of ${rows.length} samples` }),
      el("div", { class: "head-actions" }, [
        el("button", { class: "btn secondary small", type: "button", disabled: state.disPage === 0, text: "Prev", onclick: () => { state.disPage--; renderDisTable(); } }),
        el("span", { class: "mono", text: `${state.disPage + 1}/${pages}` }),
        el("button", { class: "btn secondary small", type: "button", disabled: state.disPage >= pages - 1, text: "Next", onclick: () => { state.disPage++; renderDisTable(); } }),
      ])
    );
  }

  function renderAnalytics() {
    if (!state.snap) return;
    const snap = state.snap;
    const split = state.split;
    const regData = snap.regression[split];
    $("#reg-n-tag").textContent = `n = ${regData.ridge.n}`;
    $("#reg-table tbody").replaceChildren(...[{ key: "median", label: "Median baseline" }, { key: "ridge", label: "Ridge (selected)" }, { key: "random_forest", label: "Random Forest" }].map(m => {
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
    $("#cls-table tbody").replaceChildren(...[{ key: "prior", label: "Prior baseline" }, { key: "logistic", label: "Logistic Regression" }, { key: "random_forest", label: "Random Forest (selected)" }].map(m => {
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
      $("#p3-cls-table tbody").replaceChildren(...state.p3.validation.classification.models.map(m => el("tr", { class: m.selected ? "is-highlight" : "" }, [
        el("td", { style: m.selected ? "font-weight:600" : "", text: m.label + (m.selected ? " (retained)" : "") }),
        el("td", { class: "r mono", text: m.precision.toFixed(4) }),
        el("td", { class: "r mono", text: m.recall.toFixed(4) }),
        el("td", { class: "r mono", text: m.ap.toFixed(4) }),
      ])));
      $("#p3-budget-table tbody").replaceChildren(...state.p3.validation.classification.review_budget.map(b => el("tr", { class: b.active ? "is-highlight" : "" }, [
        el("td", { style: b.active ? "font-weight:600" : "", text: `${Math.round(b.cap * 100)}%${b.active ? " (active)" : ""}` }),
        el("td", { class: "r mono", text: b.cutoff.toFixed(4) }),
        el("td", { class: "r mono", text: b.precision.toFixed(3) }),
        el("td", { class: "r mono", text: b.recall.toFixed(3) }),
        el("td", { class: "r mono", text: b.f1.toFixed(3) }),
      ])));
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
      const a = Math.max(0.1, Math.min(0.84, val / (tot || 1)));
      const bg = diag ? `rgba(22,119,107,${a})` : `rgba(184,92,56,${a * 0.62})`;
      const fg = a > 0.5 ? "#fff" : "#10201c";
      return `background:${bg};color:${fg};`;
    };
    $("#cm-host").replaceChildren(
      el("div", { class: "cm-grid" }, [
        el("div"), el("div", { class: "mx-col", text: "Pred 0" }), el("div", { class: "mx-col", text: "Pred 1" }),
        el("div", { class: "mx-row", text: "Act 0" }),
        el("div", { class: "cm-cell", style: st(cm[0][0], r0, true) }, [el("span", { class: "cm-val", text: String(cm[0][0]) }), el("span", { class: "cm-pct mono", text: `${pct(cm[0][0], r0)} recall` })]),
        el("div", { class: "cm-cell", style: st(cm[0][1], r0, false) }, [el("span", { class: "cm-val", text: String(cm[0][1]) }), el("span", { class: "cm-pct mono", text: `${pct(cm[0][1], r0)} missed` })]),
        el("div", { class: "mx-row", text: "Act 1" }),
        el("div", { class: "cm-cell", style: st(cm[1][0], r1, false) }, [el("span", { class: "cm-val", text: String(cm[1][0]) }), el("span", { class: "cm-pct mono", text: `${pct(cm[1][0], r1)} extra` })]),
        el("div", { class: "cm-cell", style: st(cm[1][1], r1, true) }, [el("span", { class: "cm-val", text: String(cm[1][1]) }), el("span", { class: "cm-pct mono", text: `${pct(cm[1][1], r1)} spec.` })]),
      ]),
      el("div", { class: "cm-foot mono" }, [el("span", { text: `Flag ${(d.flag_fraction * 100).toFixed(1)}%` }), el("span", { text: `Bal. acc ${(d.balanced_accuracy * 100).toFixed(1)}%` }), el("span", { text: `n=${d.n}` })])
    );
  }

  function renderClusterMap() {
    window.JalCharts.renderClusterScatter($("#clu-scatter"), state.snap.samples, CLUSTER_AXES[state.clusterAxes], state.snap.cluster.training_profiles, s => loadSampleIntoEntry(s, true));
    $("#clu-legend").replaceChildren(
      el("span", {}, [el("i", { class: "dot-sq", style: "background:#b85c38" }), "Cluster 0 · Higher solids"]),
      el("span", {}, [el("i", { class: "dot-sq", style: "background:#16776b" }), "Cluster 1 · Lower solids"]),
      el("span", { text: "◆ Training median" })
    );
  }

  /* ==================== BATCH CSV ==================== */

  async function submitBatchCsv(csvText, label) {
    const st = $("#bt-status");
    st.className = "status-msg";
    st.textContent = `Submitting ${label} to /api/v1/screen-csv…`;
    try {
      const res = await fetch("/api/v1/screen-csv?missing_policy=validated", { method: "POST", headers: { "Content-Type": "text/csv" }, body: csvText });
      const data = await res.json();
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${res.status}`);
      state.batchRows = data.rows.map(row => ({ ...row, inputs: row.measurements ? FIELDS.map(f => row.measurements[f.key]) : null }));
      $("#bt-results").hidden = false;
      st.textContent = `Processed ${data.rows.length} records via /api/v1/screen-csv.`;
      renderBatch();
    } catch (err) {
      st.className = "status-msg error";
      st.textContent = err.message;
    }
  }

  function renderBatch() {
    const rows = state.batchRows;
    const ok = rows.filter(r => r.result && (!r.errors || !r.errors.length));
    const errs = rows.filter(r => !r.result || (r.errors && r.errors.length));
    const flagged = ok.filter(r => r.result.classification.dataset_label === 0 || r.result.anomaly.flag);
    const disagree = ok.filter(r => (r.result.classification.dataset_label === 0) !== Boolean(r.result.anomaly.flag));

    $("#bt-metrics").replaceChildren(
      el("div", { class: "ledger-item" }, [el("span", { text: "Records processed" }), el("strong", { text: String(rows.length) }), el("small", { text: `${ok.length} valid` })]),
      el("div", { class: "ledger-item" }, [el("span", { text: "Flagged" }), el("strong", { class: "warn", text: String(flagged.length) }), el("small", { text: pct(flagged.length, ok.length || 1) })]),
      el("div", { class: "ledger-item" }, [el("span", { text: "Disagreements" }), el("strong", { class: "mineral", text: String(disagree.length) }), el("small", { text: "models diverge" })]),
      el("div", { class: "ledger-item" }, [el("span", { text: "Row errors" }), el("strong", { class: errs.length ? "crit" : "", text: String(errs.length) }), el("small", { text: errs.length ? "see below" : "none" })])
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
          el("td", {}, el("span", { class: "tag bad", text: "Invalid row" })),
          el("td", { colspan: 5, style: "color:var(--red)", text: r.errors.map(e => `${e.field}: ${e.message}`).join(" · ") }),
        ]);
      }
      const d = r.result;
      const cat = d.measurement_evidence?.status === "insufficient" ? "insufficient" : d.classification.dataset_label === 0 && d.anomaly.flag ? "dual" : d.classification.dataset_label === 0 ? "cls_only" : d.anomaly.flag ? "ano_only" : "agree";
      return el("tr", {
        style: "cursor:pointer",
        onclick: () => {
          const payload = { sample_id: r.sample_id };
          FIELDS.forEach((f, idx) => { payload[f.key] = r.inputs[idx]; });
          state.lastResult = { data: d, payload };
          renderResults(d, payload);
          switchView("results");
        },
      }, [
        el("td", { class: "mono", text: String(r.record) }),
        el("td", { class: "mono", style: "font-weight:600", text: r.sample_id || "—" }),
        el("td", {}, sigTag(cat)),
        el("td", { class: "r mono", text: fmt(d.regression.estimate, 2) }),
        el("td", { class: "r mono", text: fmt(d.classification.score, 3) }),
        el("td", { class: "r mono", text: fmt(d.anomaly.score, 3) }),
        el("td", { text: clusterShort(d.cluster.id) }),
        el("td", { text: PRIORITY_TEXT[d.summary.priority] || d.summary.priority }),
      ]);
    }));
  }

  function downloadFile(name, text, mime) {
    const url = URL.createObjectURL(new Blob([text], { type: mime }));
    const a = document.createElement("a");
    a.href = url; a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  }

  async function probeHealth() {
    const dot = $("#api-dot");
    const txt = $("#api-text");
    try {
      const r = await fetch("/health", { cache: "no-store" });
      if (!r.ok) throw new Error();
      const d = await r.json();
      dot.classList.toggle("ready", d.status === "ready");
      dot.classList.toggle("down", d.status === "unavailable");
      txt.textContent = d.status === "ready" ? "API ready · 4/4" : d.status === "partial" ? "API partial" : "API unavailable";
    } catch {
      dot.classList.remove("ready");
      dot.classList.add("down");
      txt.textContent = "API offline";
    }
  }

  function wire() {
    $$("[data-view]").forEach(b => b.addEventListener("click", () => {
      if (window.JalPortal && window.JalPortal.navigate) window.JalPortal.navigate(b.dataset.view);
      else switchView(b.dataset.view);
    }));
    $("#mobile-menu-btn").addEventListener("click", () => setMenuOpen(true));
    $("#rail-close-btn").addEventListener("click", () => setMenuOpen(false));
    $("#rail-backdrop").addEventListener("click", () => setMenuOpen(false));
    document.addEventListener("keydown", e => { if (e.key === "Escape") setMenuOpen(false); });

    $("#entry-form").addEventListener("submit", submitEntryForm);
    ["#btn-clear-form", "#btn-clear-bottom"].forEach(s => $(s).addEventListener("click", () => clearEntryForm(false)));
    $("#btn-load-demo").addEventListener("click", () => {
      const p = state.presets.find(x => x.key === "ano_only") || state.presets[0];
      if (p) loadSampleIntoEntry(p.sample, false);
    });

    $("#dis-search").addEventListener("input", e => { state.disSearch = e.target.value; state.disPage = 0; renderDisTable(); });
    $("#dis-reset").addEventListener("click", () => { state.disFilter = "disagree"; state.disSearch = ""; $("#dis-search").value = ""; state.disPage = 0; renderDisagreements(); });

    $$("#split-toggle .tab").forEach(b => b.addEventListener("click", () => {
      state.split = b.dataset.split;
      $$("#split-toggle .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderAnalytics();
    }));
    $$("#cm-toggle .tab").forEach(b => b.addEventListener("click", () => {
      state.cmModel = b.dataset.cm;
      $$("#cm-toggle .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderConfusionMatrix();
    }));
    $$("#clu-axis-toggle .tab").forEach(b => b.addEventListener("click", () => {
      state.clusterAxes = b.dataset.ax;
      $$("#clu-axis-toggle .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderClusterMap();
    }));

    const drop = $("#bt-drop");
    const fileIn = $("#bt-file");
    drop.addEventListener("click", () => fileIn.click());
    drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("is-dragover"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("is-dragover"));
    drop.addEventListener("drop", async e => {
      e.preventDefault(); drop.classList.remove("is-dragover");
      if (e.dataTransfer.files[0]) submitBatchCsv(await e.dataTransfer.files[0].text(), e.dataTransfer.files[0].name);
    });
    fileIn.addEventListener("change", async () => {
      if (fileIn.files[0]) submitBatchCsv(await fileIn.files[0].text(), fileIn.files[0].name);
      fileIn.value = "";
    });
    $("#bt-template").addEventListener("click", () => {
      if (!state.snap) return;
      const hdr = ["sample_id", ...FIELDS.map(f => f.key)].join(",");
      const ex = state.snap.samples.find(s => s.id === "WQ-0113") || state.snap.samples[0];
      downloadFile("jalrakshak_template.csv", `${hdr}\n${ex.id},${ex.f.map(v => v ?? "").join(",")}\n`, "text/csv;charset=utf-8");
    });
    $("#bt-demo").addEventListener("click", () => {
      if (!state.snap) return;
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
        if (!r.result) lines.push([r.record, r.sample_id || "", "error", "", "", "", "", "", "", `"${r.errors.map(e => `${e.field}: ${e.message}`).join("; ").replace(/"/g, '""')}"`].join(","));
        else {
          const d = r.result;
          lines.push([r.record, r.sample_id || "", d.summary.priority, d.regression.estimate ?? "", d.classification.score ?? "", d.classification.dataset_label ?? "", d.anomaly.score ?? "", d.anomaly.flag ?? "", d.cluster.id ?? "", ""].join(","));
        }
      });
      downloadFile("jalrakshak_batch_results.csv", lines.join("\n"), "text/csv;charset=utf-8");
    });
    $$("#bt-filter .tab").forEach(b => b.addEventListener("click", () => {
      state.batchFilter = b.dataset.bf;
      $$("#bt-filter .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      renderBatch();
    }));
  }

  async function init() {
    wire();
    const portal = window.JalPortalReady ? await window.JalPortalReady : { mode: "local", job: null };
    state.portalMode = portal.mode;
    state.activeJob = portal.job || null;
    if (portal.mode === "landing" || portal.mode === "village") {
      // Village accounts never fetch global ML snapshots or staff health routes.
      if (portal.mode === "village") probeHealth();
      return;
    }

    probeHealth();
    try {
      const [sRes, p3Res] = await Promise.all([
        fetch("/evaluation_snapshot.json", { cache: "no-store" }),
        fetch("/phase3_snapshot.json", { cache: "no-store" }),
      ]);
      if (sRes.ok) state.snap = await sRes.json();
      if (p3Res.ok) state.p3 = await p3Res.json();
      if (state.snap) {
        buildEntryForm();
        renderDisagreements();
        renderAnalytics();
      }
      await renderOverview();
    } catch (err) {
      console.error(err);
    }
  }

  window.JalApp = { switchView, onJobChanged, renderOverview };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
