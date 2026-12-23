/* JalRakshak — Live Multi-Role Portal & Admin Management Centre (v4) */
/* Zero fake/local-only persistence: every action uses the real SQLite-backed backend API. */
(() => {
  "use strict";

  const rawFetch = window.fetch.bind(window);
  const jobStorageKey = "jalrakshak.active-job";
  const DEMO_JOB_ID = "demo-default-water-screening";
  let activeJob = sessionStorage.getItem(jobStorageKey) || "";
  let currentUser = null;
  let currentJobObj = null;
  let portalMode = "local"; // "landing" | "workspace" | "local"
  let regFilter = "pending";
  let compFilter = "";
  let reqFilter = "";
  let selectedAdminComp = null;
  let selectedVillageComp = null;
  let operatorsCache = [];

  const scoped = new Set([
    "/api/v1/screen",
    "/api/v1/screen-csv",
    "/api/v1/analyst",
    "/api/v1/jobs/current",
    "/api/v1/jobs/summary",
    "/api/v1/jobs/history",
    "/api/v1/jobs/export",
    "/api/v1/operator/requests",
  ]);

  let resolveReady;
  const readyPromise = new Promise(resolve => { resolveReady = resolve; });
  window.JalPortalReady = readyPromise;

  // Scope job-bound API requests automatically.
  window.fetch = (input, options = {}) => {
    if (typeof input !== "string" || !scoped.has(input.split("?")[0])) return rawFetch(input, options);
    const headers = new Headers(options.headers);
    headers.set("X-Jalrakshak-Request", "1");
    if (activeJob) headers.set("X-Jalrakshak-Job", activeJob);
    return rawFetch(input, { ...options, headers });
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

  function toast(message) {
    const root = $("#toast-root");
    if (!root) return;
    const node = el("div", { class: "toast", text: message });
    root.replaceChildren(node);
    setTimeout(() => { if (node.parentNode === root) node.remove(); }, 3200);
  }

  async function api(path, opts = {}) {
    const method = opts.method || (opts.body !== undefined ? "POST" : "GET");
    const headers = { "X-Jalrakshak-Request": "1" };
    if (opts.jobId !== undefined ? opts.jobId : activeJob) {
      headers["X-Jalrakshak-Job"] = opts.jobId !== undefined ? opts.jobId : activeJob;
    }
    const init = { method, headers };
    if (opts.body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(opts.body);
    }
    const res = await rawFetch("/api/v1/" + path, init);
    if (res.status === 204) return null;
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = typeof body.detail === "string"
        ? body.detail
        : Array.isArray(body.detail) ? body.detail.map(d => `${d.field}: ${d.message}`).join(" ") : `Request failed (${res.status}).`;
      throw Object.assign(new Error(detail), { status: res.status });
    }
    return body;
  }

  function statusTag(status) {
    const map = {
      active: { cls: "", label: "Active" },
      approved: { cls: "", label: "Approved" },
      resolved: { cls: "", label: "Resolved" },
      summary_published: { cls: "", label: "Published" },
      submitted: { cls: "pending", label: "Submitted" },
      pending: { cls: "pending", label: "Pending" },
      under_review: { cls: "warn", label: "Under review" },
      in_review: { cls: "warn", label: "In review" },
      open: { cls: "warn", label: "Open" },
      in_progress: { cls: "warn", label: "In progress" },
      assigned: { cls: "", label: "Assigned" },
      screening_complete: { cls: "warn", label: "Screened" },
      reviewed: { cls: "", label: "Reviewed" },
      rejected: { cls: "bad", label: "Rejected" },
      disabled: { cls: "muted-tag", label: "Disabled" },
    };
    const m = map[status] || { cls: "muted-tag", label: String(status || "—").replace(/_/g, " ") };
    return el("span", { class: `tag ${m.cls}`, text: m.label });
  }

  function fmtDate(epoch) {
    if (!epoch) return "—";
    try { return new Date(epoch * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }); }
    catch { return String(epoch); }
  }

  function showSurface(screen) {
    $("#portal-landing").hidden = screen !== "landing";
    $("#portal-login").hidden = screen !== "login";
    $("#portal-register").hidden = screen !== "register";
    $("#portal-pending").hidden = screen !== "pending";
    $("#app-shell").hidden = screen !== "app";
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function updateJobCard(job) {
    const card = $("#rail-job-card");
    if (!card) return;
    if (!job || (currentUser && currentUser.role === "village")) {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    $("#rail-job-name").textContent = job.name;
    $("#rail-job-meta").textContent = job.id.length > 20 ? `${job.id.slice(0, 12)}…` : job.id;
    $("#rail-job-scope").textContent = job.is_demo ? "DEMO JOB · PRELOADED" : "OPERATIONAL JOB";
  }

  async function setActiveJob(jobObj, switchToOverview = true) {
    if (!jobObj) {
      activeJob = "";
      currentJobObj = null;
      sessionStorage.removeItem(jobStorageKey);
    } else {
      activeJob = jobObj.id;
      currentJobObj = jobObj;
      sessionStorage.setItem(jobStorageKey, activeJob);
    }
    updateJobCard(currentJobObj);
    if (window.JalAnalyst) window.JalAnalyst.clearContext();
    if (window.JalApp && window.JalApp.onJobChanged) {
      await window.JalApp.onJobChanged(currentJobObj);
    }
    const note = $("#op-req-job-note");
    if (note) {
      note.textContent = currentJobObj
        ? `Attached to active job: ${currentJobObj.name} (${currentJobObj.is_demo ? "Demo" : "Operational"}).`
        : "Open an assigned job first to submit a request.";
    }
    if (switchToOverview && window.JalApp) {
      window.JalApp.switchView("overview");
    }
  }

  async function logout() {
    try { await api("logout", { method: "POST", body: {} }); } catch {}
    sessionStorage.removeItem(jobStorageKey);
    location.reload();
  }

  /* ==================== RAIL NAVIGATION PER ROLE ==================== */

  function buildRail(role, counts = {}) {
    const host = $("#rail-nav-host");
    const sub = $("#rail-role-sub");
    const mkLink = (view, label, badge) => el("button", {
      type: "button",
      class: "rail-link",
      "data-view": view,
      onclick: () => navigate(view),
    }, [label, badge !== undefined && badge !== null ? el("small", { text: String(badge) }) : null]);

    if (role === "village") {
      sub.textContent = "Village Portal";
      $("#open-analyst-btn").hidden = true;
      host.replaceChildren(
        el("div", { class: "rail-label", text: "Complaints" }),
        el("nav", {}, [
          mkLink("v-complaints", "My complaints"),
          mkLink("v-submit", "Submit complaint"),
          mkLink("v-account", "Account status"),
        ])
      );
      return;
    }

    if (role === "admin") {
      sub.textContent = "Admin Management";
      $("#open-analyst-btn").hidden = false;
      host.replaceChildren(
        el("div", { class: "rail-label", text: "Manage" }),
        el("nav", {}, [
          mkLink("adm-overview", "Manage overview"),
          mkLink("adm-approvals", "Village approvals", counts.pendingReg ?? ""),
          mkLink("adm-complaints", "Complaints", counts.openComp ?? ""),
          mkLink("adm-jobs", "Jobs & operators"),
          mkLink("adm-requests", "Operator requests", counts.openReq ?? ""),
        ]),
        el("div", { class: "rail-label", text: "Screening" }),
        el("nav", {}, [
          mkLink("overview", "Current job"),
          mkLink("entry", "Manual entry"),
          mkLink("results", "Results"),
          mkLink("batch", "Batch CSV"),
        ]),
        el("div", { class: "rail-label", text: "Reference" }),
        el("nav", {}, [
          el("button", {
            type: "button", class: "rail-link",
            onclick: async () => {
              try {
                const j = await api("jobs/current", { jobId: DEMO_JOB_ID });
                await setActiveJob(j, true);
                toast("Opened Default Demo Job.");
              } catch (e) { toast(e.message); }
            },
          }, ["Demo Job", el("small", { text: "DEMO" })]),
          mkLink("disagreements", "Disagreements"),
          mkLink("analytics", "Model evidence"),
        ])
      );
      return;
    }

    if (role === "operator") {
      sub.textContent = "Operator Workspace";
      $("#open-analyst-btn").hidden = false;
      host.replaceChildren(
        el("div", { class: "rail-label", text: "Operator" }),
        el("nav", {}, [
          mkLink("op-jobs", "Assigned jobs"),
          mkLink("overview", "Current job"),
          mkLink("entry", "Manual entry"),
          mkLink("results", "Results"),
          mkLink("batch", "Batch CSV"),
          mkLink("op-requests", "Requests"),
        ]),
        el("div", { class: "rail-label", text: "Reference" }),
        el("nav", {}, [
          mkLink("disagreements", "Disagreements"),
          mkLink("analytics", "Model evidence"),
        ])
      );
      return;
    }

    // Local unauthenticated mode (member4_api:app)
    sub.textContent = "Local Observatory";
    $("#open-analyst-btn").hidden = false;
    host.replaceChildren(
      el("div", { class: "rail-label", text: "Screening" }),
      el("nav", {}, [
        mkLink("overview", "Overview"),
        mkLink("entry", "Manual entry"),
        mkLink("results", "Results"),
        mkLink("batch", "Batch CSV"),
      ]),
      el("div", { class: "rail-label", text: "Evidence" }),
      el("nav", {}, [
        mkLink("disagreements", "Disagreements", "292"),
        mkLink("analytics", "Model evidence"),
      ])
    );
  }

  function navigate(view) {
    if (window.JalApp && window.JalApp.switchView) window.JalApp.switchView(view);
    if (view === "v-complaints") loadVillageComplaints();
    if (view === "v-account") renderVillageAccount();
    if (view === "adm-overview") loadAdminOverview();
    if (view === "adm-approvals") loadAdminRegistrations();
    if (view === "adm-complaints") loadAdminComplaints();
    if (view === "adm-jobs") loadAdminJobsAndUsers();
    if (view === "adm-requests") loadAdminRequests();
    if (view === "op-jobs") loadOperatorJobs();
    if (view === "op-requests") loadOperatorRequests();
  }

  /* ==================== PUBLIC & AUTH FLOWS ==================== */

  function wirePublicAuth() {
    $$("[data-portal-nav]").forEach(btn => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.portalNav;
        showSurface(target);
      });
    });

    $("#portal-login-form").addEventListener("submit", async e => {
      e.preventDefault();
      const st = $("#login-status");
      const btn = $("#login-submit");
      st.className = "status-msg";
      st.textContent = "";
      const user_id = $("#login-user").value.trim().toLowerCase();
      const password = $("#login-pass").value;
      if (!user_id || !password) {
        st.className = "status-msg error";
        st.textContent = "Enter both your user ID and password.";
        return;
      }
      btn.disabled = true;
      btn.textContent = "Signing in…";
      try {
        await api("login", { body: { user_id, password }, jobId: "" });
        location.reload();
      } catch (err) {
        st.className = "status-msg error";
        st.textContent = err.message;
        $("#login-pass").value = "";
        btn.disabled = false;
        btn.textContent = "Sign in";
      }
    });

    $("#portal-register-form").addEventListener("submit", async e => {
      e.preventDefault();
      const st = $("#reg-status");
      const btn = $("#reg-submit");
      st.className = "status-msg";
      st.textContent = "";
      const body = {
        user_id: $("#reg-user").value.trim().toLowerCase(),
        password: $("#reg-pass").value,
        village_name: $("#reg-village").value.trim(),
        display_name: $("#reg-name").value.trim() || null,
        location: $("#reg-location").value.trim() || null,
        contact: $("#reg-contact").value.trim() || null,
      };
      if (!body.user_id || body.password.length < 12 || !body.village_name) {
        st.className = "status-msg error";
        st.textContent = "Provide a user ID, a 12+ character password, and your village name.";
        return;
      }
      btn.disabled = true;
      try {
        const res = await api("register/village", { body, jobId: "" });
        $("#pending-detail").textContent =
          `Application saved for "${res.user.village_name}" (${res.user.id}) with status pending. Portal access opens once an administrator verifies and approves it.`;
        $("#portal-register-form").reset();
        showSurface("pending");
      } catch (err) {
        st.className = "status-msg error";
        st.textContent = err.message;
      } finally {
        btn.disabled = false;
      }
    });
  }

  /* ==================== VILLAGE PORTAL ==================== */

  function renderVillageAccount() {
    if (!currentUser) return;
    $("#va-profile-host").replaceChildren(
      el("h3", { text: currentUser.village_name || "Village representative" }),
      el("p", { class: "panel-sub", text: `User ID: ${currentUser.id} · Role: village · Status: ${currentUser.status}` }),
      el("div", { class: "banner is-mineral", style: "margin-top:20px" }, [
        "Your account is verified for submitting complaints and viewing administrator-published summaries only. Internal lab scores and other villages' records are never accessible.",
        statusTag(currentUser.status),
      ]),
      el("p", { class: "muted", style: "font-size:12.5px;margin-top:16px", text: "Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water." })
    );
  }

  function renderVillageDetail(c) {
    selectedVillageComp = c;
    const steps = [
      { key: "submitted", label: "Complaint submitted", note: `Recorded ${c.submission_date}` },
      { key: "under_review", label: "Administrator review", note: c.review_reason || "Queued for decision" },
      { key: "approved", label: "Approved for field screening", note: c.status === "rejected" ? (c.review_reason || "Rejected") : "Blank screening job authorized" },
      { key: "assigned", label: "Operator assigned", note: "Field/lab operator collecting and screening samples" },
      { key: "summary_published", label: "Reviewed summary published", note: c.published_summary ? "Available below" : "Pending administrator review" },
    ];
    const order = ["submitted", "under_review", "approved", "assigned", "screening_complete", "summary_published"];
    const curIdx = c.status === "rejected" ? 2 : order.indexOf(c.status);

    const summaryBlock = c.published_summary
      ? el("div", { class: "banner is-mineral", style: "display:block;margin-top:20px" }, [
          el("div", { class: "eyebrow", style: "margin-bottom:6px", text: "Administrator-reviewed summary" }),
          el("p", { style: "margin:0;color:var(--ink);font-size:14px", text: c.published_summary.text }),
          el("p", { style: "margin:10px 0 0;font-size:11.5px;color:var(--ink-2)", text: `${c.published_summary.limitation}` }),
        ])
      : el("p", { class: "panel-sub", style: "margin-top:16px", text: "No summary has been published yet. Screening results are only shared after administrator review." });

    $("#vc-detail-host").replaceChildren(...[
      el("div", { style: "display:flex;justify-content:space-between;align-items:baseline;gap:12px" }, [
        el("h3", { class: "mono", style: "font-size:18px", text: c.id }),
        statusTag(c.status),
      ]),
      el("p", { style: "font-weight:600;margin:8px 0 2px", text: `${c.village_name} — ${c.location_details}` }),
      el("p", { class: "muted", style: "margin:0 0 12px;font-size:13px", text: `Affected: ${c.affected_area}` }),
      el("p", { style: "margin:0 0 8px;font-size:13.5px;color:var(--ink-2)", text: c.description }),
      c.observations ? el("p", { style: "margin:0 0 12px;font-size:12.5px;color:var(--muted)", text: `Observations: ${c.observations}` }) : null,
      c.status === "rejected" && c.review_reason
        ? el("div", { class: "banner", style: "margin:12px 0;background:var(--red-soft);border-left-color:var(--red)" }, `Rejected: ${c.review_reason}`)
        : null,
      el("ul", { class: "timeline" }, steps.map((st, idx) => {
        let cls = "";
        if (c.status === "rejected" && idx === 2) cls = "rejected";
        else if (idx < curIdx) cls = "done";
        else if (idx === curIdx || (c.status === "screening_complete" && idx === 3)) cls = "current";
        return el("li", { class: cls }, [el("strong", { text: st.label }), el("span", { text: st.note })]);
      })),
      summaryBlock
    ].filter(Boolean));
  }

  async function loadVillageComplaints() {
    try {
      const data = await api("village/complaints", { jobId: "" });
      const list = data.complaints || [];
      const open = list.filter(c => !["rejected", "summary_published"].includes(c.status)).length;
      const pub = list.filter(c => c.status === "summary_published").length;
      const rej = list.filter(c => c.status === "rejected").length;
      $("#vc-ledger").replaceChildren(
        el("div", { class: "ledger-item" }, [el("span", { text: "Total complaints" }), el("strong", { text: String(list.length) }), el("small", { text: "This village account" })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "In progress" }), el("strong", { class: "warn", text: String(open) }), el("small", { text: "Under review or screening" })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Published summaries" }), el("strong", { class: "mineral", text: String(pub) }), el("small", { text: "Admin-reviewed" })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Rejected" }), el("strong", { class: rej ? "crit" : "", text: String(rej) }), el("small", { text: "With reason" })])
      );
      const tbody = $("#vc-table tbody");
      if (!list.length) {
        tbody.replaceChildren(el("tr", {}, el("td", { colspan: 5, style: "color:var(--muted)", text: "No complaints submitted yet. Use Submit complaint to raise a water concern." })));
        return;
      }
      tbody.replaceChildren(...list.map(c => el("tr", {
        class: selectedVillageComp && selectedVillageComp.id === c.id ? "is-selected" : "",
        style: "cursor:pointer",
        onclick: () => renderVillageDetail(c),
      }, [
        el("td", { class: "mono", style: "font-weight:500", text: c.id }),
        el("td", { text: c.location_details }),
        el("td", { class: "mono", text: c.submission_date }),
        el("td", {}, statusTag(c.status)),
        el("td", { class: "r" }, el("button", { type: "button", class: "text-btn", text: "View", onclick: e => { e.stopPropagation(); renderVillageDetail(c); } })),
      ])));
      if (!selectedVillageComp && list.length) renderVillageDetail(list[0]);
      else if (selectedVillageComp) {
        const refreshed = list.find(x => x.id === selectedVillageComp.id);
        if (refreshed) renderVillageDetail(refreshed);
      }
    } catch (err) { toast(err.message); }
  }

  function wireVillage() {
    const today = new Date().toISOString().slice(0, 10);
    $("#vc-date").value = today;
    if (currentUser && currentUser.village_name) $("#vc-village").value = currentUser.village_name;

    $("#village-complaint-form").addEventListener("submit", async e => {
      e.preventDefault();
      const st = $("#vc-form-status");
      const btn = $("#vc-submit-btn");
      st.className = "status-msg";
      st.textContent = "";
      const body = {
        village_name: $("#vc-village").value.trim(),
        submission_date: $("#vc-date").value,
        location_details: $("#vc-location").value.trim(),
        affected_area: $("#vc-area").value.trim(),
        description: $("#vc-desc").value.trim(),
        observations: $("#vc-obs").value.trim() || null,
      };
      if (!body.village_name || !body.location_details || !body.affected_area || body.description.length < 5) {
        st.className = "status-msg error";
        st.textContent = "Complete village, location, affected area, and a clear description.";
        return;
      }
      btn.disabled = true;
      try {
        const created = await api("village/complaints", { body, jobId: "" });
        toast(`Complaint ${created.id} submitted.`);
        $("#vc-location").value = "";
        $("#vc-area").value = "";
        $("#vc-desc").value = "";
        $("#vc-obs").value = "";
        selectedVillageComp = created;
        navigate("v-complaints");
      } catch (err) {
        st.className = "status-msg error";
        st.textContent = err.message;
      } finally { btn.disabled = false; }
    });
  }

  /* ==================== ADMIN MANAGEMENT CENTRE ==================== */

  async function loadAdminOverview() {
    try {
      const [ov, jobsRes] = await Promise.all([
        api("admin/overview", { jobId: "" }),
        api("admin/jobs", { jobId: "" }),
      ]);
      const cs = ov.complaints_by_status || {};
      const rs = ov.operator_requests_by_status || {};
      const awaitingComp = (cs.submitted || 0) + (cs.under_review || 0);
      const openReq = (rs.open || 0) + (rs.in_review || 0);

      buildRail("admin", { pendingReg: ov.pending_village_registrations, openComp: awaitingComp, openReq });

      $("#adm-ov-ledger").replaceChildren(
        el("div", { class: "ledger-item" }, [el("span", { text: "Pending village approvals" }), el("strong", { class: ov.pending_village_registrations ? "warn" : "", text: String(ov.pending_village_registrations) }), el("small", { text: `${ov.approved_villages} approved villages` })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Complaints awaiting review" }), el("strong", { class: awaitingComp ? "warn" : "", text: String(awaitingComp) }), el("small", { text: `${cs.summary_published || 0} published` })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Operational jobs" }), el("strong", { class: "mineral", text: String(ov.operational_jobs) }), el("small", { text: `${ov.operational_samples} samples · ${ov.demo_jobs} demo job` })]),
        el("div", { class: "ledger-item" }, [el("span", { text: "Open operator requests" }), el("strong", { class: openReq ? "crit" : "", text: String(openReq) }), el("small", { text: `${ov.active_operators} active operators` })])
      );

      const tbody = $("#adm-ov-jobs-table tbody");
      tbody.replaceChildren(...(jobsRes.jobs || []).map(j => el("tr", {}, [
        el("td", { style: "font-weight:600", text: j.name }),
        el("td", {}, el("span", { class: `tag ${j.is_demo ? "pending" : ""}`, text: j.is_demo ? "DEMO" : "OPERATIONAL" })),
        el("td", {}, statusTag(j.status)),
        el("td", { class: "r mono", text: String(j.sample_count) }),
        el("td", { class: "r" }, el("button", { type: "button", class: "text-btn", text: "Open", onclick: () => setActiveJob(j, true) })),
      ])));

      $("#adm-decision-queue").replaceChildren(
        el("div", { class: "action-row" }, [el("div", {}, [el("h3", { text: "Village approvals" }), el("p", { text: `${ov.pending_village_registrations} pending verification` })]), el("button", { type: "button", class: "btn secondary small", text: "Review", onclick: () => navigate("adm-approvals") })]),
        el("div", { class: "action-row" }, [el("div", {}, [el("h3", { text: "Village complaints" }), el("p", { text: `${awaitingComp} awaiting approve/reject` })]), el("button", { type: "button", class: "btn secondary small", text: "Review", onclick: () => navigate("adm-complaints") })]),
        el("div", { class: "action-row" }, [el("div", {}, [el("h3", { text: "Operator requests" }), el("p", { text: `${openReq} open escalation(s)` })]), el("button", { type: "button", class: "btn secondary small", text: "Respond", onclick: () => navigate("adm-requests") })])
      );
    } catch (err) { toast(err.message); }
  }

  async function loadAdminRegistrations() {
    try {
      const data = await api(`admin/registrations?status=${encodeURIComponent(regFilter)}`, { jobId: "" });
      const rows = data.registrations || [];
      const tbody = $("#adm-reg-table tbody");
      if (!rows.length) {
        tbody.replaceChildren(el("tr", {}, el("td", { colspan: 5, style: "color:var(--muted)", text: "No village registrations in this queue." })));
        return;
      }
      tbody.replaceChildren(...rows.map(u => {
        const actions = [];
        if (u.status === "pending" || u.status === "rejected") {
          actions.push(el("button", {
            type: "button", class: "btn small", text: "Approve",
            onclick: async () => {
              try {
                await api(`admin/registrations/${encodeURIComponent(u.id)}/review`, { body: { decision: "approve", reason: "Verified by administrator" }, jobId: "" });
                toast(`Approved ${u.id}.`);
                loadAdminRegistrations();
                loadAdminOverview();
              } catch (err) { toast(err.message); }
            },
          }));
        }
        if (u.status === "pending") {
          actions.push(el("button", {
            type: "button", class: "btn danger small", text: "Reject",
            onclick: async () => {
              const reason = window.prompt(`Reason for rejecting ${u.id}:`, "Could not verify village representative authority");
              if (!reason) return;
              try {
                await api(`admin/registrations/${encodeURIComponent(u.id)}/review`, { body: { decision: "reject", reason }, jobId: "" });
                toast(`Rejected ${u.id}.`);
                loadAdminRegistrations();
                loadAdminOverview();
              } catch (err) { toast(err.message); }
            },
          }));
        }
        return el("tr", {}, [
          el("td", { class: "mono", style: "font-weight:500", text: u.id }),
          el("td", { text: u.village_name || "—" }),
          el("td", { text: [u.display_name, u.location, u.contact].filter(Boolean).join(" · ") || "—" }),
          el("td", {}, [statusTag(u.status), u.review_reason ? el("div", { class: "muted", style: "font-size:11.5px;margin-top:3px", text: u.review_reason }) : null]),
          el("td", { class: "r" }, el("div", { class: "row-actions" }, actions)),
        ]);
      }));
    } catch (err) { toast(err.message); }
  }

  async function renderAdminComplaintDetail(c) {
    selectedAdminComp = c;
    if (!operatorsCache.length) {
      const usersRes = await api("admin/users?role=operator&status=active", { jobId: "" }).catch(() => ({ users: [] }));
      operatorsCache = usersRes.users || [];
    }
    const reasonIn = el("input", { class: "input", type: "text", placeholder: "Review reason (required on reject)", value: c.review_reason || "" });
    const jobNameIn = el("input", { class: "input", type: "text", value: `${c.village_name} — ${c.id}` });
    const opSel = el("select", { class: "input" }, [
      el("option", { value: "", text: "Assign operator later" }),
      ...operatorsCache.map(op => el("option", { value: op.id, text: `${op.id}${op.display_name ? ` (${op.display_name})` : ""}` })),
    ]);

    const controls = [];
    if (c.status === "submitted" || c.status === "under_review") {
      controls.push(el("div", { class: "review-box" }, [
        el("div", { class: "field" }, [el("label", { text: "Decision reason" }), reasonIn]),
        el("div", { class: "head-actions" }, [
          el("button", {
            type: "button", class: "btn small", text: "Approve",
            onclick: async () => {
              try {
                const u = await api(`admin/complaints/${encodeURIComponent(c.id)}/review`, { body: { decision: "approve", reason: reasonIn.value.trim() || "Approved for screening" }, jobId: "" });
                toast(`Approved ${c.id}.`);
                renderAdminComplaintDetail(u);
                loadAdminComplaints();
              } catch (err) { toast(err.message); }
            },
          }),
          el("button", {
            type: "button", class: "btn danger small", text: "Reject",
            onclick: async () => {
              if (!reasonIn.value.trim()) { toast("Enter a rejection reason."); return; }
              try {
                const u = await api(`admin/complaints/${encodeURIComponent(c.id)}/review`, { body: { decision: "reject", reason: reasonIn.value.trim() }, jobId: "" });
                toast(`Rejected ${c.id}.`);
                renderAdminComplaintDetail(u);
                loadAdminComplaints();
              } catch (err) { toast(err.message); }
            },
          }),
        ]),
      ]));
    }
    if (c.status === "approved" && !c.job_id) {
      controls.push(el("div", { class: "review-box", style: "margin-top:12px" }, [
        el("strong", { text: "Create blank screening job from complaint" }),
        el("div", { class: "field" }, [el("label", { text: "Job name" }), jobNameIn]),
        el("div", { class: "field" }, [el("label", { text: "Assign operator" }), opSel]),
        el("button", {
          type: "button", class: "btn primary-mineral small", text: "Create blank job",
          onclick: async () => {
            try {
              const res = await api(`admin/complaints/${encodeURIComponent(c.id)}/create-job`, {
                body: { name: jobNameIn.value.trim() || null, operator_user_id: opSel.value || null },
                jobId: "",
              });
              toast(`Created blank job "${res.job.name}".`);
              renderAdminComplaintDetail(res.complaint);
              loadAdminComplaints();
            } catch (err) { toast(err.message); }
          },
        }),
      ]));
    }
    if (c.job) {
      controls.push(el("div", { class: "banner is-mineral", style: "margin-top:12px" }, [
        `Linked job: ${c.job.name} (${c.job.sample_count} samples)`,
        el("button", { type: "button", class: "btn small", text: "Open job", onclick: () => setActiveJob(c.job, true) }),
      ]));
    }

    $("#adm-comp-detail").replaceChildren(...[
      el("div", { style: "display:flex;justify-content:space-between;align-items:baseline;gap:10px" }, [
        el("h3", { class: "mono", style: "font-size:18px", text: c.id }),
        statusTag(c.status),
      ]),
      el("p", { style: "font-weight:600;margin:8px 0 2px", text: `${c.village_name} — ${c.location_details}` }),
      el("p", { class: "muted", style: "margin:0 0 10px;font-size:12.5px", text: `By ${c.village_user_id} · Affected: ${c.affected_area} · ${c.submission_date}` }),
      el("p", { style: "font-size:13.5px;color:var(--ink-2);margin:0 0 8px", text: c.description }),
      c.observations ? el("p", { style: "font-size:12.5px;color:var(--muted);margin:0 0 14px", text: `Observations: ${c.observations}` }) : null,
      ...controls
    ].filter(Boolean));
  }

  async function loadAdminComplaints() {
    try {
      const data = await api(`admin/complaints${compFilter ? `?status=${encodeURIComponent(compFilter)}` : ""}`, { jobId: "" });
      const rows = data.complaints || [];
      const tbody = $("#adm-comp-table tbody");
      if (!rows.length) {
        tbody.replaceChildren(el("tr", {}, el("td", { colspan: 5, style: "color:var(--muted)", text: "No complaints match this filter." })));
        return;
      }
      tbody.replaceChildren(...rows.map(c => el("tr", {
        class: selectedAdminComp && selectedAdminComp.id === c.id ? "is-selected" : "",
        style: "cursor:pointer",
        onclick: () => renderAdminComplaintDetail(c),
      }, [
        el("td", { class: "mono", style: "font-weight:500", text: c.id }),
        el("td", {}, [el("strong", { text: c.village_name }), el("div", { class: "muted", style: "font-size:12px", text: c.location_details })]),
        el("td", { class: "mono", text: c.submission_date }),
        el("td", {}, statusTag(c.status)),
        el("td", { class: "r" }, el("button", { type: "button", class: "text-btn", text: "Inspect", onclick: e => { e.stopPropagation(); renderAdminComplaintDetail(c); } })),
      ])));
    } catch (err) { toast(err.message); }
  }

  async function openAdminJobInspector(jobId) {
    try {
      const d = await api(`admin/jobs/${encodeURIComponent(jobId)}`, { jobId: "" });
      const opsRes = await api("admin/users?role=operator&status=active", { jobId: "" });
      operatorsCache = opsRes.users || [];

      const opSel = el("select", { class: "input", style: "min-width:200px" }, [
        el("option", { value: "", text: "Select operator…" }),
        ...operatorsCache.map(op => el("option", { value: op.id, text: `${op.id}${op.display_name ? ` (${op.display_name})` : ""}` })),
      ]);
      const sumArea = el("textarea", {
        class: "input",
        placeholder: "Write the administrator-reviewed screening summary for the village representative. Never claim water is safe or certified.",
      }, []);
      sumArea.value = d.admin_summary || "";

      const box = $("#adm-job-inspector");
      box.hidden = false;
      box.replaceChildren(
        el("div", { class: "panel-head" }, [
          el("div", {}, [
            el("span", { class: "eyebrow", text: d.is_demo ? "DEFAULT DEMO JOB" : "OPERATIONAL JOB" }),
            el("h2", { text: d.name }),
            el("p", { class: "panel-sub mono", text: `${d.id} · ${d.sample_count} samples · ${d.analyst_count} Analyst requests` }),
          ]),
          el("div", { class: "head-actions" }, [
            el("button", { type: "button", class: "btn small", text: "Open in screening", onclick: () => setActiveJob(d, true) }),
            el("button", { type: "button", class: "btn secondary small", text: "Close", onclick: () => { box.hidden = true; } }),
          ]),
        ]),
        el("div", { class: "split-even" }, [
          el("div", { class: "review-box" }, [
            el("strong", { text: "Assigned operators" }),
            el("div", { style: "display:flex;gap:8px;flex-wrap:wrap" }, (d.assigned_users || []).map(u => el("span", { class: "tag", text: `${u.id} (${u.role})` }))),
            el("div", { style: "display:flex;gap:8px;align-items:center;flex-wrap:wrap" }, [
              opSel,
              el("button", {
                type: "button", class: "btn secondary small", text: "Assign",
                onclick: async () => {
                  if (!opSel.value) return;
                  try {
                    await api("admin/assignments", { body: { job_id: d.id, user_id: opSel.value }, jobId: "" });
                    toast(`Assigned ${opSel.value}.`);
                    openAdminJobInspector(d.id);
                    loadAdminJobsAndUsers();
                  } catch (err) { toast(err.message); }
                },
              }),
            ]),
          ]),
          el("div", { class: "review-box" }, [
            el("strong", { text: "Screening summary review & publication" }),
            el("span", { class: "muted", style: "font-size:12px", text: d.summary_published ? "Currently published to linked village representative." : "Draft only — NOT visible to village representative until published." }),
            sumArea,
            el("div", { class: "head-actions" }, [
              el("button", {
                type: "button", class: "btn secondary small", text: "Save draft",
                onclick: async () => {
                  if (sumArea.value.trim().length < 5) { toast("Enter at least 5 characters."); return; }
                  try {
                    await api(`admin/jobs/${encodeURIComponent(d.id)}/publish-summary`, { body: { summary_text: sumArea.value.trim(), publish: false }, jobId: "" });
                    toast("Draft summary saved.");
                    openAdminJobInspector(d.id);
                    loadAdminJobsAndUsers();
                  } catch (err) { toast(err.message); }
                },
              }),
              el("button", {
                type: "button", class: "btn small", text: "Publish to village",
                onclick: async () => {
                  if (sumArea.value.trim().length < 5) { toast("Enter at least 5 characters."); return; }
                  try {
                    await api(`admin/jobs/${encodeURIComponent(d.id)}/publish-summary`, { body: { summary_text: sumArea.value.trim(), publish: true }, jobId: "" });
                    toast("Reviewed summary published.");
                    openAdminJobInspector(d.id);
                    loadAdminJobsAndUsers();
                  } catch (err) { toast(err.message); }
                },
              }),
            ]),
          ]),
        ])
      );
      box.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (err) { toast(err.message); }
  }

  async function loadAdminJobsAndUsers() {
    try {
      const [jobsRes, usersRes] = await Promise.all([
        api("admin/jobs", { jobId: "" }),
        api("admin/users", { jobId: "" }),
      ]);
      operatorsCache = (usersRes.users || []).filter(u => u.role === "operator" && u.status === "active");

      $("#adm-jobs-table tbody").replaceChildren(...(jobsRes.jobs || []).map(j => el("tr", { class: j.is_demo ? "is-highlight" : "" }, [
        el("td", {}, [el("strong", { text: j.name }), el("div", { class: "mono muted", style: "font-size:11px", text: j.complaint_id ? `Linked: ${j.complaint_id}` : j.id.slice(0, 18) })]),
        el("td", {}, el("span", { class: `tag ${j.is_demo ? "pending" : ""}`, text: j.is_demo ? "DEMO" : "OPERATIONAL" })),
        el("td", { style: "font-size:12.5px", text: (j.assigned_users || []).map(u => u.role === "operator" ? u.id : `${u.id} (${u.role})`).join(", ") || "Unassigned" }),
        el("td", { class: "r mono", text: String(j.sample_count) }),
        el("td", {}, statusTag(j.summary_published ? "summary_published" : j.status)),
        el("td", { class: "r" }, el("div", { class: "row-actions" }, [
          el("button", { type: "button", class: "text-btn", text: "Manage / publish", onclick: () => openAdminJobInspector(j.id) }),
          el("button", { type: "button", class: "text-btn", text: "Open", onclick: () => setActiveJob(j, true) }),
        ])),
      ])));

      $("#adm-users-table tbody").replaceChildren(...(usersRes.users || []).map(u => {
        const isSelf = currentUser && u.id === currentUser.id;
        const toggleBtn = !isSelf && (u.status === "active" || u.status === "disabled")
          ? el("button", {
              type: "button",
              class: "text-btn",
              text: u.status === "active" ? "Disable" : "Enable",
              onclick: async () => {
                try {
                  await api(`admin/users/${encodeURIComponent(u.id)}`, {
                    method: "PATCH",
                    body: { status: u.status === "active" ? "disabled" : "active" },
                    jobId: "",
                  });
                  toast(`${u.id} updated.`);
                  loadAdminJobsAndUsers();
                } catch (err) { toast(err.message); }
              },
            })
          : el("span", { class: "muted", style: "font-size:12px", text: isSelf ? "You" : "—" });
        return el("tr", {}, [
          el("td", { class: "mono", style: "font-weight:500", text: u.id }),
          el("td", { class: "mono", text: u.role }),
          el("td", { text: u.village_name || u.display_name || "—" }),
          el("td", {}, statusTag(u.status)),
          el("td", { class: "r" }, toggleBtn),
        ]);
      }));
    } catch (err) { toast(err.message); }
  }

  async function loadAdminRequests() {
    try {
      const data = await api(`admin/operator-requests${reqFilter ? `?status=${encodeURIComponent(reqFilter)}` : ""}`, { jobId: "" });
      const rows = data.requests || [];
      const tbody = $("#adm-req-table tbody");
      if (!rows.length) {
        tbody.replaceChildren(el("tr", {}, el("td", { colspan: 5, style: "color:var(--muted)", text: "No operator requests in this view." })));
        return;
      }
      tbody.replaceChildren(...rows.map(r => el("tr", {}, [
        el("td", {}, [el("div", { class: "mono", style: "font-weight:500", text: r.id }), el("div", { class: "muted", style: "font-size:11.5px", text: r.job_name })]),
        el("td", { class: "mono", style: "font-size:11.5px", text: r.category.replace(/_/g, " ") }),
        el("td", {}, [el("strong", { text: r.title }), el("div", { class: "muted", style: "font-size:12px", text: r.details }), r.admin_response ? el("div", { style: "font-size:12px;color:var(--mineral);margin-top:4px", text: `Response: ${r.admin_response}` }) : null]),
        el("td", {}, statusTag(r.status)),
        el("td", { class: "r" }, el("div", { class: "row-actions" }, [
          el("button", {
            type: "button", class: "btn small", text: "Approve",
            onclick: async () => {
              const response = window.prompt("Admin response:", r.admin_response || "Approved; proceed with follow-up lab testing.");
              if (!response) return;
              try {
                await api(`admin/operator-requests/${encodeURIComponent(r.id)}/respond`, { body: { status: "approved", response }, jobId: "" });
                toast(`Request ${r.id} approved.`);
                loadAdminRequests();
                loadAdminOverview();
              } catch (err) { toast(err.message); }
            },
          }),
          el("button", {
            type: "button", class: "btn secondary small", text: "Resolve",
            onclick: async () => {
              const response = window.prompt("Resolution note:", r.admin_response || "Resolved.");
              if (!response) return;
              try {
                await api(`admin/operator-requests/${encodeURIComponent(r.id)}/respond`, { body: { status: "resolved", response }, jobId: "" });
                toast(`Request ${r.id} resolved.`);
                loadAdminRequests();
                loadAdminOverview();
              } catch (err) { toast(err.message); }
            },
          }),
        ])),
      ])));
    } catch (err) { toast(err.message); }
  }

  function wireAdmin() {
    $("#adm-refresh-all").addEventListener("click", () => { loadAdminOverview(); toast("Operational data refreshed."); });
    $$("#adm-reg-tabs .tab").forEach(b => b.addEventListener("click", () => {
      regFilter = b.dataset.rs;
      $$("#adm-reg-tabs .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      loadAdminRegistrations();
    }));
    $$("#adm-comp-tabs .tab").forEach(b => b.addEventListener("click", () => {
      compFilter = b.dataset.cs;
      $$("#adm-comp-tabs .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      loadAdminComplaints();
    }));
    $$("#adm-req-tabs .tab").forEach(b => b.addEventListener("click", () => {
      reqFilter = b.dataset.rq;
      $$("#adm-req-tabs .tab").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      loadAdminRequests();
    }));

    $("#adm-create-job-form").addEventListener("submit", async e => {
      e.preventDefault();
      const st = $("#adm-job-status");
      st.className = "status-msg";
      const name = $("#adm-job-name").value.trim();
      if (!name) { st.className = "status-msg error"; st.textContent = "Enter a job name."; return; }
      try {
        const job = await api("admin/jobs", { body: { name }, jobId: "" });
        $("#adm-job-name").value = "";
        st.className = "status-msg ok";
        st.textContent = `Created blank job "${job.name}" (0 samples).`;
        toast("Blank operational job created.");
        loadAdminJobsAndUsers();
      } catch (err) { st.className = "status-msg error"; st.textContent = err.message; }
    });

    $("#adm-create-op-form").addEventListener("submit", async e => {
      e.preventDefault();
      const st = $("#adm-op-status");
      st.className = "status-msg";
      const body = {
        user_id: $("#adm-op-id").value.trim().toLowerCase(),
        display_name: $("#adm-op-name").value.trim() || null,
        password: $("#adm-op-pass").value,
      };
      if (!body.user_id || body.password.length < 12) {
        st.className = "status-msg error";
        st.textContent = "Enter a valid ID and a 12+ character password.";
        return;
      }
      try {
        const op = await api("admin/operators", { body, jobId: "" });
        $("#adm-create-op-form").reset();
        st.className = "status-msg ok";
        st.textContent = `Operator "${op.id}" created.`;
        toast(`Operator ${op.id} created.`);
        loadAdminJobsAndUsers();
      } catch (err) { st.className = "status-msg error"; st.textContent = err.message; }
    });
  }

  /* ==================== OPERATOR JOBS & REQUESTS ==================== */

  async function loadOperatorJobs() {
    try {
      const data = await api("operator/jobs", { jobId: "" });
      const jobs = data.jobs || [];
      const tbody = $("#op-jobs-table tbody");
      if (!jobs.length) {
        tbody.replaceChildren(el("tr", {}, el("td", { colspan: 6, style: "color:var(--muted)", text: "No jobs are assigned to your account yet. Contact an administrator." })));
        return;
      }
      tbody.replaceChildren(...jobs.map(j => el("tr", { class: j.is_demo ? "is-highlight" : "" }, [
        el("td", { style: "font-weight:600", text: j.name }),
        el("td", {}, el("span", { class: `tag ${j.is_demo ? "pending" : ""}`, text: j.is_demo ? "DEMO" : "OPERATIONAL" })),
        el("td", { style: "font-size:12.5px", text: j.complaint ? `${j.complaint.village_name} — ${j.complaint.location_details}` : "—" }),
        el("td", { class: "r mono", text: String(j.sample_count) }),
        el("td", {}, statusTag(j.status)),
        el("td", { class: "r" }, el("button", { type: "button", class: "btn small", text: "Open", onclick: () => setActiveJob(j, true) })),
      ])));
    } catch (err) { toast(err.message); }
  }

  async function loadOperatorRequests() {
    try {
      const data = await api("operator/requests");
      const rows = data.requests || [];
      const tbody = $("#op-req-table tbody");
      if (!rows.length) {
        tbody.replaceChildren(el("tr", {}, el("td", { colspan: 4, style: "color:var(--muted)", text: "No requests submitted for this job yet." })));
        return;
      }
      tbody.replaceChildren(...rows.map(r => el("tr", {}, [
        el("td", { class: "mono", text: r.id }),
        el("td", {}, [el("strong", { text: r.title }), el("div", { class: "muted mono", style: "font-size:11px", text: r.category.replace(/_/g, " ") })]),
        el("td", {}, statusTag(r.status)),
        el("td", { style: "font-size:12.5px;color:var(--ink-2)", text: r.admin_response || "Awaiting response" }),
      ])));
    } catch (err) { toast(err.message); }
  }

  function wireOperator() {
    $("#op-req-form").addEventListener("submit", async e => {
      e.preventDefault();
      const st = $("#op-req-status");
      st.className = "status-msg";
      if (!activeJob) {
        st.className = "status-msg error";
        st.textContent = "Open an assigned job first.";
        return;
      }
      const body = {
        category: $("#op-req-cat").value,
        title: $("#op-req-title").value.trim(),
        details: $("#op-req-details").value.trim(),
      };
      if (body.title.length < 3 || body.details.length < 5) {
        st.className = "status-msg error";
        st.textContent = "Enter a clear title and details.";
        return;
      }
      try {
        const created = await api("operator/requests", { body });
        $("#op-req-title").value = "";
        $("#op-req-details").value = "";
        st.className = "status-msg ok";
        st.textContent = `Submitted ${created.id}.`;
        toast(`Request ${created.id} sent to administrator.`);
        loadOperatorRequests();
      } catch (err) { st.className = "status-msg error"; st.textContent = err.message; }
    });
  }

  /* ==================== BOOT ==================== */

  async function boot() {
    wirePublicAuth();
    let session;
    try { session = await rawFetch("/api/v1/session", { cache: "no-store" }); }
    catch {
      portalMode = "local";
      showSurface("app");
      buildRail("local");
      resolveReady({ mode: "local", user: null, job: null });
      return;
    }

    if (![200, 401].includes(session.status)) {
      portalMode = "local";
      showSurface("app");
      buildRail("local");
      resolveReady({ mode: "local", user: null, job: null });
      return;
    }

    if (session.status === 401) {
      portalMode = "landing";
      showSurface("landing");
      resolveReady({ mode: "landing", user: null, job: null });
      return;
    }

    portalMode = "workspace";
    currentUser = await session.json();
    showSurface("app");
    $("#rail-account-info").textContent = `${currentUser.id} · ${currentUser.role}`;
    $("#rail-signout-btn").hidden = false;
    $("#rail-signout-btn").addEventListener("click", logout);

    if (currentUser.role === "village") {
      buildRail("village");
      wireVillage();
      resolveReady({ mode: "village", user: currentUser, job: null });
      navigate("v-complaints");
      return;
    }

    // Staff (admin / operator)
    if (currentUser.role === "admin") {
      buildRail("admin");
      wireAdmin();
      wireOperator();
      const validJob = activeJob ? await api("jobs/current").catch(() => null) : null;
      if (!validJob) {
        activeJob = "";
        sessionStorage.removeItem(jobStorageKey);
        currentJobObj = null;
      } else {
        currentJobObj = validJob;
      }
      updateJobCard(currentJobObj);
      resolveReady({ mode: "workspace", user: currentUser, job: currentJobObj });
      await loadAdminOverview();
      navigate("adm-overview");
      return;
    }

    // Operator
    buildRail("operator");
    wireOperator();
    const validJob = activeJob ? await api("jobs/current").catch(() => null) : null;
    if (validJob) {
      currentJobObj = validJob;
      updateJobCard(currentJobObj);
      resolveReady({ mode: "workspace", user: currentUser, job: currentJobObj });
      navigate("overview");
    } else {
      activeJob = "";
      sessionStorage.removeItem(jobStorageKey);
      currentJobObj = null;
      updateJobCard(null);
      resolveReady({ mode: "workspace", user: currentUser, job: null });
      navigate("op-jobs");
    }
  }

  window.JalPortal = {
    ready: readyPromise,
    getMode: () => portalMode,
    getUser: () => currentUser,
    getActiveJob: () => currentJobObj,
    setActiveJob,
    navigate,
    toast,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => boot().catch(err => {
      console.error(err);
      resolveReady({ mode: "local", user: null, job: null });
    }));
  } else {
    boot().catch(() => resolveReady({ mode: "local", user: null, job: null }));
  }
})();
