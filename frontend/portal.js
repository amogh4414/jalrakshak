/* Project JalRakshak — Authenticated Workspace & Admin Shell (v3) */
/* Strictly preserves public_app.py contract: session cookie, X-Jalrakshak-Request, X-Jalrakshak-Job. */
(() => {
  "use strict";

  const rawFetch = window.fetch.bind(window);
  const jobStorageKey = "jalrakshak.active-job";
  const jobsLogKey = "jalrakshak.session-jobs";
  let activeJob = sessionStorage.getItem(jobStorageKey) || "";
  const scoped = new Set(["/api/v1/screen", "/api/v1/screen-csv", "/api/v1/analyst"]);

  let resolveReady;
  window.JalPortalReady = new Promise(resolve => { resolveReady = resolve; });

  // Automatically scope screening & analyst API calls to the active job.
  window.fetch = (input, options = {}) => {
    if (typeof input !== "string" || !scoped.has(input)) return rawFetch(input, options);
    const headers = new Headers(options.headers);
    headers.set("X-Jalrakshak-Request", "1");
    if (activeJob) headers.set("X-Jalrakshak-Job", activeJob);
    return rawFetch(input, { ...options, headers });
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

  function loadJobLog() {
    try {
      const raw = sessionStorage.getItem(jobsLogKey);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch { return []; }
  }

  function saveJobLog(entries) {
    try { sessionStorage.setItem(jobsLogKey, JSON.stringify(entries.slice(0, 40))); } catch {}
  }

  function recordJob(job, operator) {
    const entries = loadJobLog();
    const existing = entries.find(e => e.id === job.id);
    if (existing) {
      if (job.name) existing.name = job.name;
      if (operator) {
        existing.operators = existing.operators || [];
        if (!existing.operators.includes(operator)) existing.operators.push(operator);
      }
    } else {
      entries.unshift({
        id: job.id,
        name: job.name || "Screening job",
        operators: operator ? [operator] : [],
      });
    }
    saveJobLog(entries);
    return entries;
  }

  async function api(path, data) {
    const headers = { "X-Jalrakshak-Request": "1" };
    if (activeJob) headers["X-Jalrakshak-Job"] = activeJob;
    const response = await rawFetch("/api/v1/" + path, data === undefined ? { headers } : {
      headers: { ...headers, "Content-Type": "application/json" },
      method: "POST",
      body: JSON.stringify(data),
    });
    if (response.status === 204) return null;
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const msg = typeof body.detail === "string" ? body.detail : "Request could not complete.";
      throw Object.assign(new Error(msg), { status: response.status });
    }
    return body;
  }

  function shortId(id) {
    if (!id) return "";
    return id.length > 18 ? `${id.slice(0, 10)}…${id.slice(-5)}` : id;
  }

  function fmtTime(epoch) {
    if (!epoch) return "—";
    try {
      return new Date(epoch * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch { return String(epoch); }
  }

  function copyText(text, btn) {
    const orig = btn.textContent;
    navigator.clipboard.writeText(text).then(() => {
      btn.textContent = "Copied";
      setTimeout(() => { btn.textContent = orig; }, 1400);
    }).catch(() => {
      btn.textContent = "Select ID";
      setTimeout(() => { btn.textContent = orig; }, 1400);
    });
  }

  async function openJobAndReload(jobId) {
    const prev = activeJob;
    activeJob = jobId.trim();
    try {
      const current = await api("jobs/current");
      sessionStorage.setItem(jobStorageKey, activeJob);
      recordJob(current);
      location.reload();
    } catch (err) {
      activeJob = prev;
      throw err;
    }
  }

  async function logout() {
    try { await api("logout", {}); } catch {}
    sessionStorage.removeItem(jobStorageKey);
    location.reload();
  }

  function showOnly(mode) {
    $("#portal-login").hidden = mode !== "login";
    $("#portal-job").hidden = mode !== "job";
    $("#app-shell").hidden = mode !== "app";
  }

  function mountLogin() {
    showOnly("login");
    const form = $("#portal-login-form");
    const status = $("#login-status");
    const btn = $("#login-submit");

    form.addEventListener("submit", async e => {
      e.preventDefault();
      status.className = "portal-status";
      status.textContent = "";
      const userId = $("#login-user").value.trim();
      const password = $("#login-pass").value;
      if (!userId || !password) {
        status.className = "portal-status is-error";
        status.textContent = "Enter both your User ID and password.";
        return;
      }
      btn.disabled = true;
      btn.textContent = "Signing in…";
      try {
        await api("login", { user_id: userId, password });
        location.reload();
      } catch (err) {
        status.className = "portal-status is-error";
        status.textContent = err.message || "Invalid credentials.";
        $("#login-pass").value = "";
        btn.disabled = false;
        btn.textContent = "Sign in";
      }
    });

    resolveReady({ mode: "login" });
  }

  function renderRecentJobsTable() {
    const wrap = $("#job-recent-wrap");
    const tbody = $("#job-recent-table tbody");
    const jobs = loadJobLog();
    if (!jobs.length) {
      wrap.hidden = true;
      return;
    }
    wrap.hidden = false;
    tbody.replaceChildren(...jobs.map(j => el("tr", {}, [
      el("td", { style: "font-weight:500", text: j.name }),
      el("td", { class: "mono", style: "font-size:12px;color:var(--muted)", title: j.id, text: shortId(j.id) }),
      el("td", { class: "r" }, el("button", {
        type: "button",
        class: "btn btn-link",
        text: "Open",
        onclick: async () => {
          const st = $("#job-status");
          st.className = "portal-status";
          st.textContent = "Opening job…";
          try { await openJobAndReload(j.id); }
          catch (err) {
            st.className = "portal-status is-error";
            st.textContent = err.message;
          }
        },
      })),
    ])));
  }

  function mountJobEntry(user) {
    showOnly("job");
    $("#job-user-label").textContent = `${user.id} · ${user.role}`;
    $("#job-signout-btn").addEventListener("click", logout);
    renderRecentJobsTable();

    const status = $("#job-status");
    const form = $("#portal-job-form");
    const btn = $("#job-open-btn");

    form.addEventListener("submit", async e => {
      e.preventDefault();
      status.className = "portal-status";
      status.textContent = "";
      const val = $("#job-id-input").value.trim();
      if (!val) {
        status.className = "portal-status is-error";
        status.textContent = "Enter an assigned Job ID.";
        return;
      }
      btn.disabled = true;
      try {
        await openJobAndReload(val);
      } catch (err) {
        status.className = "portal-status is-error";
        status.textContent = err.message || "Job unavailable or you are not assigned.";
        btn.disabled = false;
      }
    });

    if (user.role === "admin") {
      $("#job-admin-quick").hidden = false;
      $("#job-quick-create").addEventListener("submit", async e => {
        e.preventDefault();
        const cst = $("#job-create-status");
        const name = $("#job-create-name").value.trim();
        cst.className = "portal-status";
        cst.textContent = "";
        if (!name) {
          cst.className = "portal-status is-error";
          cst.textContent = "Enter a job name.";
          return;
        }
        try {
          const created = await api("admin/jobs", { name });
          recordJob(created, user.id);
          renderRecentJobsTable();
          $("#job-id-input").value = created.id;
          $("#job-create-name").value = "";
          cst.className = "portal-status is-ok";
          cst.textContent = `Created "${created.name}". Job ID copied to input: ${created.id}`;
        } catch (err) {
          cst.className = "portal-status is-error";
          cst.textContent = err.message;
        }
      });
    }

    resolveReady({ mode: "job", user });
  }

  function renderAdminJobsTable(currentJob) {
    const tbody = $("#adm-jobs-table tbody");
    if (!tbody) return;
    const jobs = loadJobLog();
    if (!jobs.length) {
      tbody.replaceChildren(el("tr", {}, el("td", { colspan: 4, style: "color:var(--muted)", text: "No jobs recorded in this session yet." })));
      return;
    }
    tbody.replaceChildren(...jobs.map(j => {
      const isCurrent = currentJob && j.id === currentJob.id;
      const copyBtn = el("button", { type: "button", class: "btn btn-link", text: "Copy ID", onclick: () => copyText(j.id, copyBtn) });
      const openBtn = isCurrent
        ? el("span", { style: "font-size:12px;color:var(--accent);font-weight:600;padding:0 6px", text: "Active" })
        : el("button", {
            type: "button",
            class: "btn btn-link",
            text: "Open",
            onclick: async () => {
              try { await openJobAndReload(j.id); }
              catch (err) {
                const st = $("#adm-status");
                st.className = "portal-status is-error";
                st.textContent = err.message;
              }
            },
          });
      return el("tr", { class: isCurrent ? "is-highlight" : "" }, [
        el("td", { style: "font-weight:500", text: j.name }),
        el("td", { class: "mono", style: "font-size:12px;color:var(--muted)", title: j.id, text: j.id }),
        el("td", { style: "font-size:12.5px;color:var(--ink-2)", text: (j.operators && j.operators.length) ? j.operators.join(", ") : "Creator only (session log)" }),
        el("td", { class: "r", style: "white-space:nowrap" }, [copyBtn, " ", openBtn]),
      ]);
    }));
  }

  async function refreshAdminHistory(currentJob) {
    const sub = $("#adm-history-sub");
    const sBody = $("#adm-samples-table tbody");
    const aBody = $("#adm-analyst-table tbody");
    if (!sBody || !aBody) return;
    try {
      const h = await api("jobs/history");
      if (sub) sub.textContent = `Job "${currentJob.name}" — ${h.samples.length} saved samples and ${h.analyst.length} Analyst requests.`;
      if (!h.samples.length) {
        sBody.replaceChildren(el("tr", {}, el("td", { colspan: 4, style: "color:var(--muted)", text: "No samples screened in this job yet." })));
      } else {
        sBody.replaceChildren(...h.samples.slice(-20).reverse().map(row => {
          const r = row.result || {};
          const cls = r.classification && r.classification.dataset_label === 0;
          const ano = r.anomaly && r.anomaly.flag;
          const sig = cls && ano ? "Dual flagged" : cls ? "Classifier only" : ano ? "Anomaly only" : "Below cutoffs";
          return el("tr", {}, [
            el("td", { class: "mono", text: r.sample_id || `#${row.id}` }),
            el("td", { text: row.user_id || "—" }),
            el("td", { text: sig }),
            el("td", { class: "r mono", text: fmtTime(row.created) }),
          ]);
        }));
      }
      if (!h.analyst.length) {
        aBody.replaceChildren(el("tr", {}, el("td", { colspan: 4, style: "color:var(--muted)", text: "No Analyst requests logged in this job yet." })));
      } else {
        aBody.replaceChildren(...h.analyst.slice(-20).reverse().map(row => {
          const r = row.result || {};
          return el("tr", {}, [
            el("td", { text: r.mode || "—" }),
            el("td", { text: row.user_id || "—" }),
            el("td", { text: r.source || "—" }),
            el("td", { class: "r mono", text: fmtTime(row.created) }),
          ]);
        }));
      }
    } catch (err) {
      if (sub) sub.textContent = `Could not load job history: ${err.message}`;
    }
  }

  async function exportAllJobHistory(currentJob) {
    const out = { job: currentJob, samples: [], analyst: [] };
    let sa = 0, aa = 0;
    do {
      const page = await api(`jobs/history?sample_after=${sa ?? 0}&analyst_after=${aa ?? 0}`);
      if (sa !== null) out.samples.push(...page.samples);
      if (aa !== null) out.analyst.push(...page.analyst);
      sa = sa === null ? null : page.samples_next;
      aa = aa === null ? null : page.analyst_next;
    } while (sa !== null || aa !== null);
    const url = URL.createObjectURL(new Blob([JSON.stringify(out, null, 2)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `jalrakshak-job-${currentJob.id.slice(0, 8)}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function wireWorkspaceShell(user, job) {
    showOnly("app");
    recordJob(job);

    $("#sidebar-job-name").textContent = job.name;
    $("#sidebar-job-id").textContent = shortId(job.id);
    $("#sidebar-job-id").title = job.id;
    $("#sidebar-switch-job").hidden = false;
    $("#sidebar-switch-job").addEventListener("click", () => {
      sessionStorage.removeItem(jobStorageKey);
      location.reload();
    });

    $("#sidebar-account-box").hidden = false;
    $("#sidebar-user-id").textContent = `${user.id} · ${user.role}`;
    $("#sidebar-signout").addEventListener("click", logout);

    if (user.role === "admin") {
      $("#nav-admin").hidden = false;
      $("#adm-assign-job").value = job.id;
      renderAdminJobsTable(job);
      refreshAdminHistory(job);

      const st = $("#adm-status");
      $("#adm-create-form").addEventListener("submit", async e => {
        e.preventDefault();
        st.className = "portal-status";
        st.textContent = "";
        const name = $("#adm-job-name").value.trim();
        if (!name) {
          st.className = "portal-status is-error";
          st.textContent = "Enter a job name (1–100 characters).";
          return;
        }
        try {
          const created = await api("admin/jobs", { name });
          recordJob(created, user.id);
          renderAdminJobsTable(job);
          $("#adm-job-name").value = "";
          $("#adm-assign-job").value = created.id;
          st.className = "portal-status is-ok";
          st.textContent = `Created "${created.name}" (${created.id}). Ready for operator assignment.`;
        } catch (err) {
          st.className = "portal-status is-error";
          st.textContent = err.message;
        }
      });

      $("#adm-assign-form").addEventListener("submit", async e => {
        e.preventDefault();
        st.className = "portal-status";
        st.textContent = "";
        const jobId = $("#adm-assign-job").value.trim();
        const opUser = $("#adm-assign-user").value.trim().toLowerCase();
        if (!jobId || !opUser) {
          st.className = "portal-status is-error";
          st.textContent = "Provide both a Job ID and an operator User ID.";
          return;
        }
        try {
          await api("admin/assignments", { job_id: jobId, user_id: opUser });
          recordJob({ id: jobId }, opUser);
          renderAdminJobsTable(job);
          $("#adm-assign-user").value = "";
          st.className = "portal-status is-ok";
          st.textContent = `Assigned ${opUser} to ${shortId(jobId)}.`;
        } catch (err) {
          st.className = "portal-status is-error";
          st.textContent = err.message;
        }
      });

      $("#adm-refresh-history").addEventListener("click", () => refreshAdminHistory(job));
      $("#adm-export-json").addEventListener("click", async () => {
        try { await exportAllJobHistory(job); }
        catch (err) {
          st.className = "portal-status is-error";
          st.textContent = err.message;
        }
      });
    }

    resolveReady({ mode: "workspace", user, job });
  }

  async function boot() {
    let session;
    try {
      session = await rawFetch("/api/v1/session", { cache: "no-store" });
    } catch {
      resolveReady({ mode: "local" });
      return;
    }

    // Unauthenticated local server (member4_api:app) returns 404.
    if (![200, 401].includes(session.status)) {
      resolveReady({ mode: "local" });
      return;
    }

    if (session.status === 401) {
      mountLogin();
      return;
    }

    const user = await session.json();
    const job = activeJob ? await api("jobs/current").catch(() => null) : null;
    if (!job) {
      if (activeJob) sessionStorage.removeItem(jobStorageKey);
      mountJobEntry(user);
      return;
    }
    wireWorkspaceShell(user, job);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => boot().catch(() => resolveReady({ mode: "local" })));
  } else {
    boot().catch(() => resolveReady({ mode: "local" }));
  }
})();
