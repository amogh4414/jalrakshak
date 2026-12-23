/* Project JalRakshak — Contextual AI Analyst Drawer (v4 Editorial Style) */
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
    sample: "Explain sample",
    disagreement: "Explain disagreement",
    lab_report: "Lab follow-up report",
    question: "Question",
    batch: "Explain batch",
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
    "Should this go to a lab?",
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
    renderContext();
    if (!state.hasEntries) renderReady();
    if (focusInput) setTimeout(() => $("#analyst-input").focus(), 200);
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
    renderContext();
  }

  function setBatchContext(payloads) {
    state.batchPayloads = payloads ? payloads.slice(0, 100) : null;
    renderContext();
  }

  function clearContext() {
    state.samplePayload = null;
    state.sampleResult = null;
    state.batchPayloads = null;
    state.hasEntries = false;
    renderContext();
    renderReady();
  }

  function renderContext() {
    const ctx = $("#analyst-ctx");
    const chips = $("#analyst-action-chips");
    if (!ctx || !chips) return;

    if (!state.samplePayload && !state.batchPayloads) {
      ctx.replaceChildren(
        el("strong", { text: "No active sample. " }),
        "Screen a sample in Manual entry (or run Batch CSV) inside the active job before asking the Analyst. Screening prototype only; this tool cannot certify drinking water."
      );
    } else if (state.samplePayload) {
      const id = state.samplePayload.sample_id || "Unnamed sample";
      const bits = [`Sample ${id}`];
      const r = state.sampleResult;
      if (r && r.classification && r.classification.status === "ok") bits.push(`cls ${r.classification.score.toFixed(3)}`);
      if (r && r.anomaly && r.anomaly.status === "ok") bits.push(`ano ${r.anomaly.score.toFixed(3)}`);
      if (r && r.regression && r.regression.status === "ok") bits.push(`pH ${r.regression.estimate.toFixed(2)}`);
      ctx.replaceChildren(
        el("strong", { text: "Context: " }),
        el("span", { class: "mono", text: bits.join(" · ") }),
        " — Evidence recomputed and validated server-side."
      );
    } else {
      ctx.replaceChildren(
        el("strong", { text: "Batch context: " }),
        el("span", { class: "mono", text: `${state.batchPayloads.length} screened rows` })
      );
    }

    const noSample = !state.samplePayload;
    const noBatch = !state.batchPayloads || !state.batchPayloads.length;
    chips.replaceChildren(
      el("button", { class: "chip", type: "button", disabled: noSample, text: "Explain sample", onclick: () => run("sample") }),
      el("button", { class: "chip", type: "button", disabled: noSample, text: "Explain disagreement", onclick: () => run("disagreement") }),
      el("button", { class: "chip", type: "button", disabled: noSample, text: "Lab follow-up report", onclick: () => run("lab_report") }),
      el("button", { class: "chip", type: "button", disabled: noBatch, text: "Explain batch", onclick: () => run("batch") })
    );
  }

  function renderReady() {
    const stream = $("#analyst-stream");
    if (!stream) return;
    stream.replaceChildren(
      el("div", { class: "message" }, [
        el("div", { class: "message-sec", style: "margin-top:0" }, [
          el("h4", { text: "Ready" }),
          el("p", { text: "Choose a briefing above or ask a question. The backend recomputes evidence from canonical measurements; client-supplied scores are rejected." }),
        ]),
      ])
    );
  }

  function updateModeTag(source, model) {
    const tag = $("#analyst-mode-tag");
    if (!tag) return;
    if (source === "gemini") {
      tag.className = "tag";
      tag.textContent = `GEMINI · ${model || "ASSISTED"}`;
    } else if (source === "deterministic") {
      tag.className = "tag";
      tag.textContent = "VERIFIED EVIDENCE ENGINE";
    } else {
      tag.className = "tag bad";
      tag.textContent = "ENDPOINT UNAVAILABLE";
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
      el("span", { text: modeLabel }),
      el("p", { text }),
    ]));
  }

  function createTyping() {
    const node = el("div", { class: "typing" }, [
      el("i"), el("i"), el("i"),
      el("span", { style: "margin-left:6px", text: "Querying /api/v1/analyst…" }),
    ]);
    $("#analyst-stream").appendChild(node);
    node.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return node;
  }

  function renderBrief(node, data) {
    const isGemini = data.source === "gemini";
    const srcLabel = isGemini ? `GEMINI · ${data.model || "SELECTED"}` : "DETERMINISTIC";
    const fallbackNote = data.fallback_reason && !isGemini
      ? FALLBACK_NOTES[data.fallback_reason] || "Showing verified local screening evidence."
      : null;

    const copyBtn = el("button", {
      class: "text-btn",
      type: "button",
      text: "Copy",
      onclick: async () => {
        try {
          await navigator.clipboard.writeText(briefToMarkdown(data));
          copyBtn.textContent = "Copied";
          setTimeout(() => { copyBtn.textContent = "Copy"; }, 1400);
        } catch { copyBtn.textContent = "Select text"; }
      },
    });
    const dlBtn = (data.mode === "lab_report" || data.mode === "sample" || data.mode === "batch")
      ? el("button", { class: "btn secondary small", type: "button", text: "Download .md", onclick: () => downloadReport(data) })
      : null;

    node.className = "message";
    node.replaceChildren(
      el("div", { class: "message-head" }, [
        el("h3", { text: data.title }),
        el("span", { class: `tag${isGemini ? "" : " muted-tag"}`, text: srcLabel }),
      ]),
      ...(data.sections || []).map(sec => el("div", { class: "message-sec" }, [
        el("h4", { text: SECTION_LABELS[sec.id] || sec.id }),
        el("p", { text: sec.text }),
      ])),
      fallbackNote ? el("p", { style: "margin:10px 0 0;font-size:11.5px;color:var(--muted)", text: fallbackNote }) : null,
      el("div", { class: "message-foot" }, [
        el("span", { text: data.limitation }),
        el("div", { style: "display:flex;gap:10px;align-items:center;flex-shrink:0" }, [copyBtn, dlBtn]),
      ])
    );
    node.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderError(node, status, message) {
    node.className = "message is-error";
    node.replaceChildren(
      el("div", { class: "message-head" }, [
        el("h3", { text: "Could not complete briefing" }),
        status ? el("span", { class: "tag bad", text: `HTTP ${status}` }) : null,
      ]),
      el("p", { style: "margin:0;font-size:13px;color:var(--ink-2);line-height:1.5", text: message }),
      status === 409 ? el("p", { style: "margin:8px 0 0;font-size:12px;color:var(--muted)", text: "Screen this exact sample inside the active job before asking the Analyst." }) : null
    );
    node.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function run(mode, optionalQuestion, explicitSample, explicitBatch) {
    if (explicitSample) setContext(explicitSample.payload, explicitSample.result || null);
    if (explicitBatch) setBatchContext(explicitBatch);
    if (!isOpen()) open(false);

    if (mode === "batch") {
      if (!state.batchPayloads || !state.batchPayloads.length) return;
    } else if (!state.samplePayload) {
      renderReady();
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

    appendQuery(
      MODE_LABELS[mode] || mode,
      mode === "question" ? q : mode === "batch" ? `Summarize ${state.batchPayloads.length} batch records` : `${MODE_LABELS[mode]} — ${state.samplePayload.sample_id || "current sample"}`
    );
    const loadingNode = createTyping();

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
      const ctype = res.headers.get("content-type") || "";
      const data = ctype.includes("application/json") ? await res.json() : null;
      if (!res.ok) {
        if (res.status === 404) updateModeTag("offline");
        const detail = data && Array.isArray(data.detail)
          ? data.detail.map(d => `${d.field}: ${d.message}`).join(" ")
          : (data && data.detail) || `Server returned status ${res.status}.`;
        throw Object.assign(new Error(detail), { status: res.status });
      }
      if (!data) throw new Error("Unexpected non-JSON response from /api/v1/analyst.");
      updateModeTag(data.source, data.model);
      renderBrief(loadingNode, data);
    } catch (err) {
      if (err.name === "AbortError") { loadingNode.remove(); return; }
      if (!err.status) updateModeTag("offline");
      renderError(loadingNode, err.status, err.message || "Could not reach /api/v1/analyst.");
    } finally {
      if (state.controller === controller) state.controller = null;
      $("#analyst-send-btn").disabled = false;
    }
  }

  function wire() {
    $("#open-analyst-btn").addEventListener("click", () => open(false));
    $("#analyst-close-btn").addEventListener("click", close);
    $("#analyst-backdrop").addEventListener("click", close);
    document.addEventListener("keydown", e => { if (e.key === "Escape" && isOpen()) close(); });
    $("#analyst-clear-btn").addEventListener("click", () => { state.hasEntries = false; renderReady(); });

    const suggestHost = $("#analyst-suggest");
    SUGGESTIONS.forEach(text => {
      suggestHost.appendChild(el("button", { type: "button", class: "chip", text, onclick: () => run("question", text) }));
    });

    $("#analyst-form").addEventListener("submit", e => {
      e.preventDefault();
      const input = $("#analyst-input");
      const q = input.value.trim();
      if (!q) return;
      input.value = "";
      run("question", q);
    });

    renderContext();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire);
  else wire();

  window.JalAnalyst = { open, close, setContext, setBatchContext, clearContext, run };
})();
