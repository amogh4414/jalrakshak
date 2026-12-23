/* Project JalRakshak — Contextual Scientific AI Analyst Drawer (v3) */
/* Strictly same-origin POST /api/v1/analyst. Never accesses Gemini API from the browser. */
(function () {
  "use strict";

  const SECTION_LABELS = {
    review: "Screening summary",
    measurements: "Measured inputs",
    classification: "Classifier assessment",
    anomaly: "Anomaly & rarity check",
    disagreement: "Model disagreement",
    regression: "pH estimate context",
    profile: "Water profile cluster",
    batch: "Batch overview",
    performance: "Holdout performance context",
    followup: "Laboratory follow-up guidance",
    insufficient_evidence: "Evidence limitation",
  };

  const MODE_LABELS = {
    sample: "Explain Results",
    disagreement: "Explain Model Disagreement",
    lab_report: "Generate Screening Report",
    question: "Question",
    batch: "Batch Screening Summary",
  };

  const FALLBACK_NOTES = {
    gemini_not_configured: "Server running without GEMINI_API_KEY; showing deterministic verified evidence.",
    gemini_unavailable: "Gemini temporarily unavailable; showing deterministic verified evidence.",
    gemini_busy: "Gemini rate limit active; showing deterministic verified evidence.",
    gemini_timeout: "Gemini timed out; showing deterministic verified evidence.",
    gemini_model_unavailable: "Configured Gemini model unavailable; showing deterministic verified evidence.",
    gemini_invalid_selection: "Gemini returned an invalid selection; showing deterministic verified evidence.",
    gemini_disabled_for_request: "Deterministic evidence mode requested.",
  };

  const SUGGESTIONS = [
    "Why do the two models disagree?",
    "Which measurements deviate most?",
    "How reliable is the pH estimate?",
    "Should this go to a laboratory?",
    "What does the cluster profile mean?",
  ];

  const state = {
    samplePayload: null,
    sampleResult: null,
    batchPayloads: null,
    controller: null,
    hasEntries: false,
  };

  const $ = s => document.querySelector(s);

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

  function isOpen() {
    const d = $("#analyst-drawer");
    return d && d.classList.contains("is-open");
  }

  function open(focusInput) {
    $("#analyst-drawer").classList.add("is-open");
    $("#analyst-backdrop").classList.add("is-open");
    $("#analyst-drawer").setAttribute("aria-hidden", "false");
    $("#analyst-backdrop").setAttribute("aria-hidden", "false");
    renderContextBar();
    if (!state.hasEntries) renderWelcome();
    if (focusInput) setTimeout(() => $("#analyst-input").focus(), 180);
  }

  function close() {
    $("#analyst-drawer").classList.remove("is-open");
    $("#analyst-backdrop").classList.remove("is-open");
    $("#analyst-drawer").setAttribute("aria-hidden", "true");
    $("#analyst-backdrop").setAttribute("aria-hidden", "true");
  }

  function setContext(payload, result) {
    state.samplePayload = payload;
    state.sampleResult = result || null;
    state.batchPayloads = null;
    renderContextBar();
    if (!state.hasEntries) renderWelcome();
  }

  function setBatchContext(payloads) {
    state.batchPayloads = payloads ? payloads.slice(0, 100) : null;
    renderContextBar();
  }

  function renderContextBar() {
    const bar = $("#analyst-ctx");
    if (!bar) return;
    if (!state.samplePayload && !state.batchPayloads) {
      bar.replaceChildren(
        el("span", { text: "No active sample. Screen a sample or select any held-out record to ground Analyst responses." })
      );
      return;
    }
    if (state.samplePayload) {
      const id = state.samplePayload.sample_id || "Unnamed sample";
      const items = [el("span", {}, ["Sample ", el("strong", { class: "mono", text: id })])];
      if (state.sampleResult) {
        const r = state.sampleResult;
        if (r.classification && r.classification.status === "ok") {
          items.push(el("span", {}, ["cls ", el("strong", { class: "mono", text: r.classification.score.toFixed(3) })]));
        }
        if (r.anomaly && r.anomaly.status === "ok") {
          items.push(el("span", {}, ["ano ", el("strong", { class: "mono", text: r.anomaly.score.toFixed(3) })]));
        }
        if (r.regression && r.regression.status === "ok") {
          items.push(el("span", {}, ["pH ", el("strong", { class: "mono", text: r.regression.estimate.toFixed(2) })]));
        }
        if (r.cluster && r.cluster.status === "ok") {
          items.push(el("span", { class: "mono", text: `C${r.cluster.id}` }));
        }
      }
      bar.replaceChildren(...items);
      return;
    }
    bar.replaceChildren(
      el("span", {}, ["Batch ", el("strong", { class: "mono", text: `${state.batchPayloads.length} records` })])
    );
  }

  function renderWelcome() {
    const stream = $("#analyst-stream");
    if (!stream) return;
    const disabled = !state.samplePayload;
    stream.replaceChildren(
      el("div", { class: "analyst-welcome" }, [
        el("h3", { text: "Evidence-grounded screening assistant" }),
        el("p", { text: "Every statement cites backend screening outputs and holdout evaluation metrics. In Gemini mode, the model only selects approved evidence sections; numeric statements come from server templates." }),
        el("div", { class: "analyst-action-list" }, [
          el("button", { class: "btn btn-secondary", type: "button", disabled, text: "Explain results", onclick: () => run("sample") }),
          el("button", { class: "btn btn-secondary", type: "button", disabled, text: "Explain model disagreement", onclick: () => run("disagreement") }),
          el("button", { class: "btn btn-secondary", type: "button", disabled, text: "Generate lab follow-up report", onclick: () => run("lab_report") }),
        ]),
        disabled ? el("p", { class: "analyst-hint", text: "Screen a sample in Manual entry first to enable contextual briefings." }) : null,
      ])
    );
  }

  function scrollBottom() {
    const stream = $("#analyst-stream");
    if (stream) stream.scrollTop = stream.scrollHeight;
  }

  function updateModeStatus(source, model) {
    const dot = $("#analyst-mode-dot");
    const txt = $("#analyst-mode-text");
    if (!dot || !txt) return;
    if (source === "gemini") {
      dot.classList.add("is-ready");
      dot.classList.remove("is-down");
      txt.textContent = `Gemini-assisted · ${model || "evidence"}`;
    } else if (source === "deterministic") {
      dot.classList.add("is-ready");
      dot.classList.remove("is-down");
      txt.textContent = "Verified evidence engine";
    } else {
      dot.classList.remove("is-ready");
      dot.classList.add("is-down");
      txt.textContent = "Endpoint unavailable";
    }
  }

  function briefToMarkdown(data) {
    const lines = [
      `# ${data.title}`,
      `Sample IDs: ${(data.sample_ids || []).filter(Boolean).join(", ") || "Unnamed"}`,
      `Source: ${data.source === "gemini" ? `Gemini (${data.model || "assisted"})` : "Deterministic screening evidence"}`,
      "",
    ];
    (data.sections || []).forEach(sec => {
      lines.push(`## ${SECTION_LABELS[sec.id] || sec.id}`);
      lines.push(sec.text);
      lines.push("");
    });
    lines.push(`> ${data.limitation}`);
    return lines.join("\n");
  }

  function downloadReport(data) {
    const id = (data.sample_ids && data.sample_ids[0]) || "sample";
    const blob = new Blob([briefToMarkdown(data)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `jalrakshak_${id}_screening_report.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function appendQuery(modeLabel, text) {
    const stream = $("#analyst-stream");
    if (!state.hasEntries) {
      stream.replaceChildren();
      state.hasEntries = true;
    }
    stream.appendChild(el("div", { class: "analyst-query" }, [
      el("span", { class: "analyst-query-kind", text: modeLabel }),
      el("p", { text }),
    ]));
    scrollBottom();
  }

  function createLoadingBlock() {
    const node = el("article", { class: "analyst-brief" }, [
      el("div", { class: "brief-loading" }, [
        el("span", { class: "pulse-line", "aria-hidden": "true" }),
        el("span", { text: "Querying /api/v1/analyst…" }),
      ]),
    ]);
    $("#analyst-stream").appendChild(node);
    scrollBottom();
    return node;
  }

  function renderBriefBlock(node, data) {
    const isGemini = data.source === "gemini";
    const srcLabel = isGemini ? `Gemini · ${data.model || "selected"}` : "Deterministic evidence";
    const fallbackNote = data.fallback_reason && !isGemini
      ? FALLBACK_NOTES[data.fallback_reason] || "Showing verified local screening evidence."
      : null;

    const copyBtn = el("button", {
      class: "btn btn-link",
      type: "button",
      text: "Copy",
      onclick: async () => {
        try {
          await navigator.clipboard.writeText(briefToMarkdown(data));
          copyBtn.textContent = "Copied";
          setTimeout(() => { copyBtn.textContent = "Copy"; }, 1400);
        } catch {
          copyBtn.textContent = "Select text";
        }
      },
    });

    const dlBtn = (data.mode === "lab_report" || data.mode === "sample" || data.mode === "batch")
      ? el("button", { class: "btn btn-secondary btn-sm", type: "button", text: "Download .md", onclick: () => downloadReport(data) })
      : null;

    node.className = "analyst-brief";
    node.replaceChildren(
      el("div", { class: "analyst-brief-head" }, [
        el("h3", { class: "analyst-brief-title", text: data.title }),
        el("span", { class: `analyst-source${isGemini ? " is-accent" : ""}`, text: srcLabel }),
      ]),
      el("div", { class: "analyst-sections" }, (data.sections || []).map(sec =>
        el("div", { class: "analyst-section" }, [
          el("span", { class: "analyst-section-label", text: SECTION_LABELS[sec.id] || sec.id }),
          el("p", { text: sec.text }),
        ])
      )),
      fallbackNote ? el("p", { class: "analyst-fallback", text: fallbackNote }) : null,
      el("div", { class: "analyst-brief-foot" }, [
        el("span", { class: "analyst-limit", text: data.limitation }),
        el("div", { class: "analyst-brief-actions" }, [copyBtn, dlBtn]),
      ])
    );
    node.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderErrorBlock(node, status, message) {
    node.className = "analyst-brief is-error";
    node.replaceChildren(
      el("div", { class: "analyst-brief-head" }, [
        el("h3", { class: "analyst-brief-title", text: "Request could not complete" }),
        status ? el("span", { class: "mono", style: "font-size:11px;color:var(--critical)", text: `HTTP ${status}` }) : null,
      ]),
      el("p", { style: "margin:0;font-size:13px;color:var(--ink-2);line-height:1.5", text: message }),
      status === 409 ? el("p", { style: "margin:6px 0 0;font-size:12px;color:var(--muted)", text: "In authenticated workspace mode, screen this sample inside the active job before asking the Analyst." }) : null,
      el("p", { class: "analyst-limit", style: "margin-top:8px;", text: "Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water." })
    );
    scrollBottom();
  }

  async function run(mode, optionalQuestion, explicitSample, explicitBatch) {
    if (explicitSample) setContext(explicitSample.payload, explicitSample.result || null);
    if (explicitBatch) setBatchContext(explicitBatch);
    if (!isOpen()) open(false);

    if (mode === "batch") {
      if (!state.batchPayloads || !state.batchPayloads.length) return;
    } else if (!state.samplePayload) {
      renderWelcome();
      return;
    }

    const q = (optionalQuestion || "").trim();
    if (mode === "question" && !q) {
      $("#analyst-input").focus();
      return;
    }

    const body = mode === "batch"
      ? { mode: "batch", samples: state.batchPayloads, use_gemini: true }
      : { mode, sample: state.samplePayload, use_gemini: true, ...(mode === "question" ? { question: q } : {}) };

    const label = MODE_LABELS[mode] || mode;
    const text = mode === "question"
      ? q
      : mode === "batch"
        ? `Summarize ${state.batchPayloads.length} screened batch records`
        : `${label} — ${state.samplePayload.sample_id || "current sample"}`;

    appendQuery(label, text);
    const loadingNode = createLoadingBlock();

    if (state.controller) state.controller.abort();
    const controller = new AbortController();
    state.controller = controller;
    $("#analyst-send-btn").disabled = true;

    try {
      const res = await fetch("/api/v1/analyst", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: controller.signal,
      });

      let data = null;
      const ctype = res.headers.get("content-type") || "";
      if (ctype.includes("application/json")) data = await res.json();

      if (!res.ok) {
        if (res.status === 404) {
          updateModeStatus("offline");
          throw Object.assign(new Error("The backend route POST /api/v1/analyst is not mounted on this server instance."), { status: 404 });
        }
        const detail = data && Array.isArray(data.detail)
          ? data.detail.map(d => `${d.field}: ${d.message}`).join(" ")
          : (data && data.detail) || `Server returned status ${res.status}.`;
        throw Object.assign(new Error(detail), { status: res.status });
      }
      if (!data) throw new Error("Unexpected non-JSON response from /api/v1/analyst.");
      updateModeStatus(data.source, data.model);
      renderBriefBlock(loadingNode, data);
    } catch (err) {
      if (err.name === "AbortError") {
        loadingNode.remove();
        return;
      }
      if (!err.status) updateModeStatus("offline");
      renderErrorBlock(loadingNode, err.status, err.message || "Could not reach /api/v1/analyst.");
    } finally {
      if (state.controller === controller) state.controller = null;
      $("#analyst-send-btn").disabled = false;
    }
  }

  function wire() {
    $("#open-analyst-btn").addEventListener("click", () => open(false));
    const mob = $("#mobile-analyst-btn");
    if (mob) mob.addEventListener("click", () => open(false));
    $("#analyst-close-btn").addEventListener("click", close);
    $("#analyst-backdrop").addEventListener("click", close);
    document.addEventListener("keydown", e => {
      if (e.key === "Escape" && isOpen()) close();
    });

    $("#analyst-clear-btn").addEventListener("click", () => {
      state.hasEntries = false;
      renderWelcome();
    });

    const suggestHost = $("#analyst-suggest");
    SUGGESTIONS.forEach(text => {
      suggestHost.appendChild(el("button", {
        type: "button",
        class: "suggest-btn",
        text,
        onclick: () => run("question", text),
      }));
    });

    const input = $("#analyst-input");
    $("#analyst-form").addEventListener("submit", e => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      input.value = "";
      run("question", q);
    });
    input.addEventListener("keydown", e => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        const q = input.value.trim();
        if (!q) return;
        input.value = "";
        run("question", q);
      }
    });

    renderContextBar();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire);
  else wire();

  window.JalAnalyst = { open, close, setContext, setBatchContext, run };
})();
