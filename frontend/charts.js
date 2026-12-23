/* Project JalRakshak — Editorial River/Mineral Interactive SVG Chart Engine (v4) */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const PALETTE = {
    ink: "#10201c",
    ink2: "#40544d",
    muted: "#66756d",
    line: "#d8d2c4",
    lineStrong: "#b8b09d",
    mineral: "#16776b",
    mineralSoft: "#9cc9be",
    river: "#0b3b36",
    clay: "#b85c38",
    amber: "#a66a12",
    red: "#a83a32",
    dual: "#6f1d1b",
    band: "#ece7da",
  };

  const tooltip = () => document.getElementById("chart-tooltip");

  function svgEl(tag, attrs, parent) {
    const el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v !== null && v !== undefined) el.setAttribute(k, String(v));
      }
    }
    if (parent) parent.appendChild(el);
    return el;
  }

  function showTooltip(event, rows) {
    const tt = tooltip();
    if (!tt) return;
    tt.replaceChildren();
    rows.forEach(row => {
      const div = document.createElement("div");
      if (typeof row === "string") {
        const strong = document.createElement("strong");
        strong.textContent = row;
        div.appendChild(strong);
      } else {
        div.className = "tt-row";
        const k = document.createElement("span");
        k.className = "tt-k";
        k.textContent = row[0];
        const v = document.createElement("span");
        v.className = "mono";
        v.textContent = row[1];
        div.append(k, v);
      }
      tt.appendChild(div);
    });
    tt.classList.add("is-visible");
    tt.setAttribute("aria-hidden", "false");
    positionTooltip(event);
  }

  function positionTooltip(event) {
    const tt = tooltip();
    if (!tt || !event) return;
    const pad = 14;
    const rect = tt.getBoundingClientRect();
    let x = event.clientX + pad;
    let y = event.clientY + pad;
    if (x + rect.width > window.innerWidth - 10) x = event.clientX - rect.width - pad;
    if (y + rect.height > window.innerHeight - 10) y = event.clientY - rect.height - pad;
    tt.style.left = Math.max(8, x) + "px";
    tt.style.top = Math.max(8, y) + "px";
  }

  function hideTooltip() {
    const tt = tooltip();
    if (!tt) return;
    tt.classList.remove("is-visible");
    tt.setAttribute("aria-hidden", "true");
  }

  function niceTicks(min, max, count) {
    const span = max - min || 1;
    const step = span / count;
    const mag = Math.pow(10, Math.floor(Math.log10(step)));
    const norm = step / mag;
    const nice = norm > 7 ? 10 : norm > 3 ? 5 : norm > 1.5 ? 2 : 1;
    const s = nice * mag;
    const out = [];
    for (let v = Math.ceil(min / s) * s; v <= max + s * 1e-6; v += s) {
      out.push(Number(v.toFixed(6)));
    }
    return out;
  }

  function signalColor(s) {
    if (s.cf && s.af) return PALETTE.dual;
    if (s.cf) return PALETTE.amber;
    if (s.af) return PALETTE.red;
    return PALETTE.mineral;
  }

  function signalName(s) {
    if (s.cf && s.af) return "Dual flagged";
    if (s.cf) return "Classifier only";
    if (s.af) return "Anomaly only";
    return "Below cutoffs";
  }

  /* 1. Classification x Anomaly Decision Space */
  function renderDecisionScatter(container, samples, opts) {
    container.replaceChildren();
    const { clsCutoff, anoCutoff, onSelect, highlightPoint, compact } = opts;
    const W = compact ? 520 : 760;
    const H = compact ? 300 : 400;
    const m = { top: 24, right: 20, bottom: 44, left: 54 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const xs = samples.map(s => s.cs);
    const ys = samples.map(s => s.as);
    if (highlightPoint && typeof highlightPoint.cs === "number") xs.push(highlightPoint.cs);
    if (highlightPoint && typeof highlightPoint.as === "number") ys.push(highlightPoint.as);

    const xMin = Math.max(0, Math.floor((Math.min(...xs) - 0.03) * 10) / 10);
    const xMax = Math.min(1, Math.ceil((Math.max(...xs) + 0.03) * 10) / 10);
    const yMin = Math.floor((Math.min(...ys) - 0.02) * 20) / 20;
    const yMax = Math.ceil((Math.max(...ys) + 0.02) * 20) / 20;

    const sx = v => m.left + ((v - xMin) / (xMax - xMin)) * pw;
    const sy = v => m.top + ph - ((v - yMin) / (yMax - yMin)) * ph;

    const svg = svgEl("svg", {
      viewBox: `0 0 ${W} ${H}`,
      role: "img",
      "aria-label": highlightPoint
        ? `Current sample positioned against ${samples.length} offline holdout records`
        : `Classification review score versus anomaly rarity score across ${samples.length} records`,
    }, container);

    const cx = sx(clsCutoff);
    const cy = sy(anoCutoff);

    svgEl("rect", { x: m.left, y: m.top, width: Math.max(0, cx - m.left), height: Math.max(0, cy - m.top), fill: "#f6eae8", opacity: 0.72 }, svg);
    svgEl("rect", { x: cx, y: m.top, width: Math.max(0, m.left + pw - cx), height: Math.max(0, cy - m.top), fill: "#f0e1de", opacity: 0.85 }, svg);
    svgEl("rect", { x: cx, y: cy, width: Math.max(0, m.left + pw - cx), height: Math.max(0, m.top + ph - cy), fill: "#f3eadb", opacity: 0.65 }, svg);
    svgEl("rect", { x: m.left, y: cy, width: Math.max(0, cx - m.left), height: Math.max(0, m.top + ph - cy), fill: "#e6f0ec", opacity: 0.55 }, svg);

    niceTicks(xMin, xMax, compact ? 5 : 6).forEach(t => {
      const x = sx(t);
      svgEl("line", { x1: x, y1: m.top, x2: x, y2: m.top + ph, stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      const tx = svgEl("text", { x, y: m.top + ph + 16, "text-anchor": "middle", "font-size": 10, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      tx.textContent = t.toFixed(2);
    });
    niceTicks(yMin, yMax, 5).forEach(t => {
      const y = sy(t);
      svgEl("line", { x1: m.left, y1: y, x2: m.left + pw, y2: y, stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      const ty = svgEl("text", { x: m.left - 8, y: y + 3.5, "text-anchor": "end", "font-size": 10, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      ty.textContent = t.toFixed(2);
    });

    svgEl("rect", { x: m.left, y: m.top, width: pw, height: ph, fill: "none", stroke: PALETTE.lineStrong, "stroke-width": 1 }, svg);
    svgEl("line", { x1: cx, y1: m.top, x2: cx, y2: m.top + ph, stroke: PALETTE.ink, "stroke-width": 1.1, "stroke-dasharray": "4 3" }, svg);
    svgEl("line", { x1: m.left, y1: cy, x2: m.left + pw, y2: cy, stroke: PALETTE.ink, "stroke-width": 1.1, "stroke-dasharray": "4 3" }, svg);

    const fs = compact ? 9.2 : 10.2;
    [
      { x: m.left + 8, y: m.top + 15, text: "Anomaly only", anchor: "start", color: PALETTE.red },
      { x: m.left + pw - 8, y: m.top + 15, text: "Dual flagged", anchor: "end", color: PALETTE.dual },
      { x: m.left + 8, y: m.top + ph - 8, text: "Below cutoffs", anchor: "start", color: PALETTE.mineral },
      { x: m.left + pw - 8, y: m.top + ph - 8, text: "Classifier only", anchor: "end", color: "#86540d" },
    ].forEach(q => {
      const t = svgEl("text", { x: q.x, y: q.y, "text-anchor": q.anchor, "font-size": fs, "font-weight": 600, fill: q.color, "font-family": "var(--sans)" }, svg);
      t.textContent = q.text;
    });

    const ordered = [...samples].sort((a, b) => (a.cf + a.af) - (b.cf + b.af));
    ordered.forEach(s => {
      const isDual = s.cf && s.af;
      const isDemo = !compact && (s.id === "WQ-0047" || s.id === "WQ-0113");
      const r = compact ? (isDual ? 3.1 : 2.2) : (isDemo ? 5.6 : isDual ? 4.6 : (s.cf || s.af ? 3.5 : 2.7));
      const baseOp = compact ? (highlightPoint ? 0.34 : 0.65) : (isDual || isDemo ? 0.95 : 0.72);
      const dot = svgEl("circle", {
        cx: sx(s.cs),
        cy: sy(s.as),
        r,
        fill: signalColor(s),
        opacity: baseOp,
        stroke: isDemo ? PALETTE.ink : isDual ? "#fbfaf6" : "none",
        "stroke-width": isDemo ? 1.8 : isDual ? 1.0 : 0,
        tabindex: onSelect ? 0 : null,
        role: onSelect ? "button" : null,
        style: onSelect ? "cursor:pointer;transition:r 120ms" : null,
        "aria-label": onSelect ? `${s.id} ${signalName(s)} class-0 ${s.cs.toFixed(3)} anomaly ${s.as.toFixed(3)}` : null,
      }, svg);

      dot.addEventListener("pointerenter", e => {
        dot.setAttribute("r", r + 2.2);
        dot.setAttribute("opacity", "1");
        showTooltip(e, [
          `${s.id} — ${signalName(s)}`,
          ["Class-0 score", s.cs.toFixed(3)],
          ["Anomaly score", s.as.toFixed(3)],
          ["Profile", s.cl === 0 ? "Higher solids (C0)" : "Lower solids (C1)"],
        ]);
      });
      dot.addEventListener("pointermove", positionTooltip);
      dot.addEventListener("pointerleave", () => {
        dot.setAttribute("r", r);
        dot.setAttribute("opacity", baseOp);
        hideTooltip();
      });
      if (onSelect) {
        dot.addEventListener("click", () => onSelect(s));
        dot.addEventListener("keydown", e => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(s); }
        });
      }
    });

    const ct = svgEl("text", { x: cx, y: m.top - 7, "text-anchor": "middle", "font-size": 9.8, "font-weight": 500, fill: PALETTE.ink, "font-family": "var(--mono)" }, svg);
    ct.textContent = `cls ${clsCutoff.toFixed(3)}`;

    svgEl("rect", { x: m.left + 6, y: cy - 17, width: 64, height: 14, fill: "rgba(251,250,246,0.9)" }, svg);
    const at = svgEl("text", { x: m.left + 9, y: cy - 7, "font-size": 9.5, "font-weight": 500, fill: PALETTE.ink, "font-family": "var(--mono)" }, svg);
    at.textContent = `ano ${anoCutoff.toFixed(3)}`;

    if (highlightPoint && typeof highlightPoint.cs === "number" && typeof highlightPoint.as === "number") {
      const hx = sx(highlightPoint.cs);
      const hy = sy(highlightPoint.as);
      svgEl("line", { x1: hx, y1: m.top, x2: hx, y2: m.top + ph, stroke: PALETTE.ink, "stroke-width": 0.9, opacity: 0.35 }, svg);
      svgEl("line", { x1: m.left, y1: hy, x2: m.left + pw, y2: hy, stroke: PALETTE.ink, "stroke-width": 0.9, opacity: 0.35 }, svg);
      svgEl("circle", { cx: hx, cy: hy, r: 10.5, fill: "rgba(251,250,246,0.85)", stroke: PALETTE.ink, "stroke-width": 1.6 }, svg);
      svgEl("circle", { cx: hx, cy: hy, r: 5.5, fill: signalColor(highlightPoint), stroke: "#ffffff", "stroke-width": 1.4 }, svg);

      const lblRight = hx < cx ? (hx < m.left + 95) : (hx < m.left + pw - 110);
      const lx = lblRight ? hx + 14 : hx - 14;
      const anchor = lblRight ? "start" : "end";
      const ly = Math.max(m.top + 32, Math.min(m.top + ph - 22, hy - 14));
      const tagText = highlightPoint.id || "Sample";
      const tw = Math.max(60, tagText.length * 6.4 + 12);
      svgEl("rect", { x: lblRight ? lx - 4 : lx - tw + 4, y: ly - 11, width: tw, height: 16, rx: 1.5, fill: PALETTE.river }, svg);
      const lt = svgEl("text", { x: lx + (lblRight ? 2 : -2), y: ly + 0.5, "text-anchor": anchor, "font-size": 9.8, "font-weight": 600, fill: "#ffffff", "font-family": "var(--mono)" }, svg);
      lt.textContent = tagText;
    }

    const xl = svgEl("text", { x: m.left + pw / 2, y: H - 9, "text-anchor": "middle", "font-size": 11, "font-weight": 500, fill: PALETTE.ink2 }, svg);
    xl.textContent = "Class-0 review score (Random Forest)";
    const yl = svgEl("text", { x: 14, y: m.top + ph / 2, "text-anchor": "middle", "font-size": 11, "font-weight": 500, fill: PALETTE.ink2, transform: `rotate(-90 14 ${m.top + ph / 2})` }, svg);
    yl.textContent = "Anomaly rarity score (Isolation Forest)";
  }

  /* 2. Standardized Deviation Diverging Bars */
  function renderDeviationChart(container, features, values, trainingStats, units) {
    container.replaceChildren();
    const rows = features.map((key, idx) => {
      const obs = values[idx];
      const st = trainingStats[key];
      const z = obs === null || obs === undefined ? null : (obs - st.mean) / st.std;
      return { key, obs, mean: st.mean, median: st["50%"], z, unit: units[key] || "" };
    });

    const W = 540, rowH = 29;
    const m = { top: 24, right: 56, bottom: 26, left: 126 };
    const H = m.top + m.bottom + rows.length * rowH;
    const pw = W - m.left - m.right;
    const maxAbs = Math.max(3, ...rows.map(r => r.z === null ? 0 : Math.min(4.5, Math.abs(r.z))));
    const sx = v => m.left + ((v + maxAbs) / (2 * maxAbs)) * pw;
    const zeroX = sx(0);

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Feature deviation from training mean in standard deviations" }, container);

    const bandL = sx(-2), bandR = sx(2);
    svgEl("rect", { x: bandL, y: m.top - 4, width: bandR - bandL, height: rows.length * rowH + 4, fill: PALETTE.band }, svg);

    [-3, -2, -1, 0, 1, 2, 3].filter(t => Math.abs(t) <= maxAbs + 0.05).forEach(t => {
      const x = sx(t);
      svgEl("line", { x1: x, y1: m.top - 4, x2: x, y2: m.top + rows.length * rowH, stroke: t === 0 ? PALETTE.ink : PALETTE.lineStrong, "stroke-width": t === 0 ? 1.1 : 0.7, "stroke-dasharray": t === 0 ? null : "2 3" }, svg);
      const tx = svgEl("text", { x, y: H - 8, "text-anchor": "middle", "font-size": 10, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      tx.textContent = t === 0 ? "mean" : `${t > 0 ? "+" : ""}${t}σ`;
    });

    rows.forEach((r, i) => {
      const cy = m.top + i * rowH + rowH / 2;
      const lbl = svgEl("text", { x: m.left - 10, y: cy + 3.5, "text-anchor": "end", "font-size": 11.5, fill: PALETTE.ink, "font-weight": 500 }, svg);
      lbl.textContent = r.key === "Organic_carbon" ? "Organic carbon" : r.key === "ph" ? "pH" : r.key;

      if (r.z === null) {
        const miss = svgEl("text", { x: zeroX, y: cy + 3.5, "text-anchor": "middle", "font-size": 10.2, fill: PALETTE.amber }, svg);
        miss.textContent = "blank (median imputed)";
        return;
      }

      const clamped = Math.max(-maxAbs, Math.min(maxAbs, r.z));
      const xEnd = sx(clamped);
      const extreme = Math.abs(r.z) >= 2.0;
      const notable = Math.abs(r.z) >= 1.25;
      const fill = extreme ? PALETTE.red : notable ? PALETTE.clay : PALETTE.mineral;

      const bar = svgEl("rect", {
        x: Math.min(zeroX, xEnd), y: cy - 5.5, width: Math.max(2, Math.abs(xEnd - zeroX)), height: 11, rx: 1,
        fill, opacity: extreme ? 0.94 : 0.85, style: "cursor:pointer",
      }, svg);
      bar.addEventListener("pointerenter", e => showTooltip(e, [
        r.key,
        ["Observed", `${r.obs.toFixed(2)} ${r.unit}`.trim()],
        ["Train mean", `${r.mean.toFixed(2)} ${r.unit}`.trim()],
        ["Train median", `${r.median.toFixed(2)} ${r.unit}`.trim()],
        ["Offset", `${r.z >= 0 ? "+" : ""}${r.z.toFixed(2)} σ`],
      ]));
      bar.addEventListener("pointermove", positionTooltip);
      bar.addEventListener("pointerleave", hideTooltip);

      const zt = svgEl("text", { x: W - m.right + 8, y: cy + 3.5, "font-size": 10.5, fill: extreme ? PALETTE.red : PALETTE.ink2, "font-family": "var(--mono)", "font-weight": extreme ? 600 : 400 }, svg);
      zt.textContent = `${r.z >= 0 ? "+" : ""}${r.z.toFixed(2)}σ`;
    });

    const note = svgEl("text", { x: (bandL + bandR) / 2, y: 13, "text-anchor": "middle", "font-size": 10, fill: PALETTE.muted }, svg);
    note.textContent = "Typical ±2σ training range";
  }

  /* 3. Regression Bars */
  function renderRegressionBars(container, splitData) {
    container.replaceChildren();
    const models = [
      { key: "median", label: "Median baseline", color: "#9ba39c" },
      { key: "ridge", label: "Ridge (selected)", color: PALETTE.mineral },
      { key: "random_forest", label: "Random Forest", color: PALETTE.river },
    ];
    const W = 500, H = 128;
    const m = { top: 20, right: 18, bottom: 24, left: 126 };
    const pw = W - m.left - m.right;
    const maxVal = Math.max(...models.map(x => splitData[x.key].rmse)) * 1.1;
    const sx = v => m.left + (v / maxVal) * pw;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "MAE and RMSE bars for pH regression models" }, container);

    [0, 0.5, 1.0, 1.5].filter(t => t <= maxVal).forEach(t => {
      svgEl("line", { x1: sx(t), y1: m.top - 4, x2: sx(t), y2: H - m.bottom, stroke: PALETTE.line, "stroke-width": 0.8 }, svg);
      const tx = svgEl("text", { x: sx(t), y: H - 7, "text-anchor": "middle", "font-size": 10, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      tx.textContent = t.toFixed(1);
    });

    models.forEach((mod, i) => {
      const d = splitData[mod.key];
      const y = m.top + i * 29;
      const lbl = svgEl("text", { x: m.left - 8, y: y + 13, "text-anchor": "end", "font-size": 11.5, fill: PALETTE.ink, "font-weight": mod.key === "ridge" ? 600 : 400 }, svg);
      lbl.textContent = mod.label;
      const b1 = svgEl("rect", { x: m.left, y: y + 1, width: sx(d.mae) - m.left, height: 8, fill: mod.color }, svg);
      const b2 = svgEl("rect", { x: m.left, y: y + 11, width: sx(d.rmse) - m.left, height: 8, fill: mod.color, opacity: 0.34 }, svg);
      [b1, b2].forEach(el => {
        el.addEventListener("pointerenter", e => showTooltip(e, [mod.label, ["MAE", d.mae.toFixed(4)], ["RMSE", d.rmse.toFixed(4)], ["R²", d.r2.toFixed(4)]]));
        el.addEventListener("pointermove", positionTooltip);
        el.addEventListener("pointerleave", hideTooltip);
      });
    });

    const lg = svgEl("text", { x: m.left, y: 11, "font-size": 10, fill: PALETTE.muted }, svg);
    lg.textContent = "Solid: MAE (pH)  ·  Light: RMSE (pH) — lower is better";
  }

  /* 4. Observed vs Predicted pH Scatter */
  function renderObservedVsPredicted(container, regPreds, medianVal) {
    container.replaceChildren();
    const W = 520, H = 290;
    const m = { top: 16, right: 18, bottom: 40, left: 48 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;
    const sx = v => m.left + (v / 14) * pw;
    const sy = v => m.top + ph - (v / 14) * ph;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Observed versus Ridge predicted pH values" }, container);

    [0, 2, 4, 6, 8, 10, 12, 14].forEach(t => {
      svgEl("line", { x1: sx(t), y1: m.top, x2: sx(t), y2: m.top + ph, stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      svgEl("line", { x1: m.left, y1: sy(t), x2: m.left + pw, y2: sy(t), stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      const xt = svgEl("text", { x: sx(t), y: m.top + ph + 15, "text-anchor": "middle", "font-size": 10, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      xt.textContent = t;
      const yt = svgEl("text", { x: m.left - 8, y: sy(t) + 3.5, "text-anchor": "end", "font-size": 10, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      yt.textContent = t;
    });

    svgEl("rect", { x: m.left, y: m.top, width: pw, height: ph, fill: "none", stroke: PALETTE.lineStrong }, svg);
    svgEl("line", { x1: sx(0), y1: sy(0), x2: sx(14), y2: sy(14), stroke: PALETTE.ink, "stroke-width": 1.1, "stroke-dasharray": "4 3" }, svg);
    svgEl("line", { x1: m.left, y1: sy(medianVal), x2: m.left + pw, y2: sy(medianVal), stroke: PALETTE.clay, "stroke-width": 1.1, "stroke-dasharray": "2 2" }, svg);

    regPreds.forEach(([id, obs, ridge]) => {
      const c = svgEl("circle", { cx: sx(obs), cy: sy(ridge), r: 2.5, fill: PALETTE.mineral, opacity: 0.48, style: "cursor:pointer" }, svg);
      c.addEventListener("pointerenter", e => {
        c.setAttribute("r", 4.5); c.setAttribute("opacity", "1");
        showTooltip(e, [id, ["Observed pH", obs.toFixed(2)], ["Ridge est.", ridge.toFixed(2)], ["Residual", (obs - ridge).toFixed(2)]]);
      });
      c.addEventListener("pointermove", positionTooltip);
      c.addEventListener("pointerleave", () => { c.setAttribute("r", 2.5); c.setAttribute("opacity", "0.48"); hideTooltip(); });
    });

    const xl = svgEl("text", { x: m.left + pw / 2, y: H - 8, "text-anchor": "middle", "font-size": 11, fill: PALETTE.ink2 }, svg);
    xl.textContent = "Observed pH (measured)";
    const yl = svgEl("text", { x: 14, y: m.top + ph / 2, "text-anchor": "middle", "font-size": 11, fill: PALETTE.ink2, transform: `rotate(-90 14 ${m.top + ph / 2})` }, svg);
    yl.textContent = "Predicted pH (Ridge)";
  }

  /* 5. K-Means k=2..6 Silhouette + ARI */
  function renderClusterKChart(container, valMap, selectedK) {
    container.replaceChildren();
    const ks = Object.keys(valMap).map(Number).sort((a, b) => a - b);
    const W = 460, H = 236;
    const m = { top: 22, right: 44, bottom: 38, left: 52 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;
    const sx = i => m.left + (i + 0.5) * (pw / ks.length);
    const sySil = v => m.top + ph - (v / 0.1) * ph;
    const syAri = v => m.top + ph - v * ph;

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "K-Means validation silhouette and alternate-seed ARI across k values 2 to 6" }, container);

    [0, 0.025, 0.05, 0.075, 0.1].forEach(t => {
      svgEl("line", { x1: m.left, y1: sySil(t), x2: m.left + pw, y2: sySil(t), stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      const l = svgEl("text", { x: m.left - 8, y: sySil(t) + 3.5, "text-anchor": "end", "font-size": 9.8, fill: PALETTE.mineral, "font-family": "var(--mono)" }, svg);
      l.textContent = t.toFixed(3);
    });
    [0, 0.5, 1.0].forEach(t => {
      const r = svgEl("text", { x: m.left + pw + 8, y: syAri(t) + 3.5, "font-size": 9.8, fill: PALETTE.clay, "font-family": "var(--mono)" }, svg);
      r.textContent = t.toFixed(1);
    });

    svgEl("polyline", { points: ks.map((k, i) => `${sx(i)},${syAri(valMap[String(k)].alternate_seed_ari)}`).join(" "), fill: "none", stroke: PALETTE.clay, "stroke-width": 1.6, "stroke-dasharray": "4 3" }, svg);

    ks.forEach((k, i) => {
      const d = valMap[String(k)];
      const cx = sx(i);
      const isSel = k === selectedK;
      const yTop = sySil(d.silhouette);
      const bar = svgEl("rect", {
        x: cx - 17, y: yTop, width: 34, height: m.top + ph - yTop,
        fill: isSel ? PALETTE.mineral : PALETTE.mineralSoft, stroke: isSel ? PALETTE.river : "none", "stroke-width": 1.0, style: "cursor:pointer",
      }, svg);
      const valTxt = svgEl("text", { x: cx, y: m.top + ph - 9, "text-anchor": "middle", "font-size": 9.5, "font-weight": 600, fill: isSel ? "#ffffff" : PALETTE.ink, "font-family": "var(--mono)" }, svg);
      valTxt.textContent = d.silhouette.toFixed(3);
      const dot = svgEl("circle", { cx, cy: syAri(d.alternate_seed_ari), r: 4, fill: PALETTE.clay, stroke: "#fbfaf6", "stroke-width": 1.3, style: "cursor:pointer" }, svg);

      [bar, dot].forEach(el => {
        el.addEventListener("pointerenter", e => showTooltip(e, [
          `k = ${k}${isSel ? " (selected)" : ""}`,
          ["Silhouette", d.silhouette.toFixed(4)],
          ["Alt-seed ARI", d.alternate_seed_ari.toFixed(3)],
          ["Counts", d.counts.join(" / ")],
        ]));
        el.addEventListener("pointermove", positionTooltip);
        el.addEventListener("pointerleave", hideTooltip);
      });

      const xl = svgEl("text", { x: cx, y: m.top + ph + 16, "text-anchor": "middle", "font-size": 11, "font-weight": isSel ? 600 : 400, fill: isSel ? PALETTE.ink : PALETTE.muted }, svg);
      xl.textContent = `k=${k}`;
    });

    svgEl("line", { x1: m.left, y1: m.top + ph, x2: m.left + pw, y2: m.top + ph, stroke: PALETTE.lineStrong }, svg);
    const xt = svgEl("text", { x: m.left + pw / 2, y: H - 6, "text-anchor": "middle", "font-size": 10.5, fill: PALETTE.ink2 }, svg);
    xt.textContent = "Number of clusters (k)";
  }

  /* 6. Cluster Feature Scatter */
  function renderClusterScatter(container, samples, cfg, profiles, onSelect) {
    container.replaceChildren();
    const { xIdx, yIdx, xLabel, yLabel, xFmt, yFmt } = cfg;
    const pts = samples.filter(s => s.f[xIdx] !== null && s.f[yIdx] !== null);
    const W = 600, H = 286;
    const m = { top: 18, right: 20, bottom: 42, left: 60 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const xs = pts.map(s => s.f[xIdx]);
    const ys = pts.map(s => s.f[yIdx]);
    const xMin = Math.min(...xs), xMax = Math.max(...xs);
    const yMin = Math.min(...ys), yMax = Math.max(...ys);
    const xPad = (xMax - xMin) * 0.04, yPad = (yMax - yMin) * 0.05;
    const sx = v => m.left + ((v - (xMin - xPad)) / ((xMax - xMin) + 2 * xPad)) * pw;
    const sy = v => m.top + ph - ((v - (yMin - yPad)) / ((yMax - yMin) + 2 * yPad)) * ph;

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${xLabel} versus ${yLabel} cluster projection` }, container);

    niceTicks(xMin, xMax, 5).forEach(t => {
      svgEl("line", { x1: sx(t), y1: m.top, x2: sx(t), y2: m.top + ph, stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      const l = svgEl("text", { x: sx(t), y: m.top + ph + 15, "text-anchor": "middle", "font-size": 9.8, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      l.textContent = xFmt(t);
    });
    niceTicks(yMin, yMax, 5).forEach(t => {
      svgEl("line", { x1: m.left, y1: sy(t), x2: m.left + pw, y2: sy(t), stroke: PALETTE.line, "stroke-width": 0.75 }, svg);
      const l = svgEl("text", { x: m.left - 8, y: sy(t) + 3.5, "text-anchor": "end", "font-size": 9.8, fill: PALETTE.muted, "font-family": "var(--mono)" }, svg);
      l.textContent = yFmt(t);
    });
    svgEl("rect", { x: m.left, y: m.top, width: pw, height: ph, fill: "none", stroke: PALETTE.lineStrong }, svg);

    const colors = [PALETTE.clay, PALETTE.mineral];
    pts.forEach(s => {
      const c = svgEl("circle", { cx: sx(s.f[xIdx]), cy: sy(s.f[yIdx]), r: 3.1, fill: colors[s.cl] || PALETTE.clay, opacity: 0.62, style: "cursor:pointer" }, svg);
      c.addEventListener("pointerenter", e => {
        c.setAttribute("r", 5); c.setAttribute("opacity", "1");
        showTooltip(e, [`${s.id} · Cluster ${s.cl}`, [xLabel, xFmt(s.f[xIdx])], [yLabel, yFmt(s.f[yIdx])], ["Signal", signalName(s)]]);
      });
      c.addEventListener("pointermove", positionTooltip);
      c.addEventListener("pointerleave", () => { c.setAttribute("r", 3.1); c.setAttribute("opacity", "0.62"); hideTooltip(); });
      c.addEventListener("click", () => onSelect && onSelect(s));
    });

    if (profiles) {
      ["0", "1"].forEach(cid => {
        const med = profiles[cid].medians;
        const cx = sx(med[cfg.xKey]), cy = sy(med[cfg.yKey]);
        svgEl("polygon", { points: `${cx},${cy - 8} ${cx + 8},${cy} ${cx},${cy + 8} ${cx - 8},${cy}`, fill: colors[Number(cid)], stroke: "#fbfaf6", "stroke-width": 2 }, svg);
      });
    }

    const xl = svgEl("text", { x: m.left + pw / 2, y: H - 8, "text-anchor": "middle", "font-size": 11, fill: PALETTE.ink2 }, svg);
    xl.textContent = xLabel;
    const yl = svgEl("text", { x: 14, y: m.top + ph / 2, "text-anchor": "middle", "font-size": 11, fill: PALETTE.ink2, transform: `rotate(-90 14 ${m.top + ph / 2})` }, svg);
    yl.textContent = yLabel;
  }

  window.JalCharts = {
    renderDecisionScatter,
    renderDeviationChart,
    renderRegressionBars,
    renderObservedVsPredicted,
    renderClusterKChart,
    renderClusterScatter,
    signalName,
  };
})();
