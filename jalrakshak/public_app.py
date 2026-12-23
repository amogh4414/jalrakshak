"""Authenticated multi-role JalRakshak entry point. Bind this app to loopback."""
import asyncio
import json
import os
import re
import sqlite3
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .investigations_api import attach_investigations
from .member4_api import create_app, screen, validate
from .schema import FEATURES, LIMITATION
from .training import REPORTS, ROOT
from .workspace import (
    DEMO_JOB_ID,
    REQUEST_CATEGORIES,
    REQUEST_STATUSES,
    SESSION_SECONDS,
    Store,
    default_path,
)

COOKIE = "__Host-jal_session"
JOB_ENDPOINTS = {
    "/api/v1/screen",
    "/api/v1/screen-csv",
    "/api/v1/screen-csv/upload",
    "/api/v1/analyst",
    "/api/v1/jobs/current",
    "/api/v1/jobs/summary",
    "/api/v1/jobs/history",
    "/api/v1/jobs/export",
}
STAFF_ENDPOINTS = {"/api/v1/screen", "/api/v1/screen-csv", "/api/v1/analyst", "/api/v1/evaluation/metrics"}
PUBLIC = {
    "/", "/index.html", "/style.css", "/app.js", "/analyst.js", "/charts.js",
    "/portal.js", "/hero-river.webp", "/api/v1/login", "/api/v1/mobile/login", "/api/v1/register/village",
}
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def allowed_origins():
    defaults = [
        "http://127.0.0.1:8081",
        "http://localhost:8081",
        "http://127.0.0.1:8082",
        "http://localhost:8082",
    ]
    extra = [item.strip().rstrip("/") for item in os.environ.get("JALRAKSHAK_ALLOWED_ORIGINS", "").split(",") if item.strip()]
    return list(dict.fromkeys([*defaults, *extra]))


def load_demo_seed_rows():
    """Loads up to 5 real reference samples strictly for the labelled Default Demo Job."""
    candidates = []
    # First check evaluation/demo_samples.csv (WQ-0047, WQ-0113).
    demo_csv = REPORTS / "demo_samples.csv"
    if demo_csv.exists():
        import csv
        with demo_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                payload = {"sample_id": row.get("sample_id") or None}
                for key in FEATURES:
                    raw = (row.get(key) or "").strip()
                    payload[key] = float(raw) if raw else None
                candidates.append(payload)
    # Add 3 additional canonical reference records from the frozen snapshot if available.
    snap_path = ROOT / "frontend" / "evaluation_snapshot.json"
    if snap_path.exists():
        try:
            snap = json.loads(snap_path.read_text(encoding="utf-8"))
            seen = {c.get("sample_id") for c in candidates}
            by_id = {s["id"]: s for s in snap.get("samples", [])}
            for ref_id in ("WQ-2750", "WQ-0015", "WQ-0315"):
                if ref_id in by_id and ref_id not in seen:
                    s = by_id[ref_id]
                    payload = {"sample_id": s["id"]}
                    for key, val in zip(FEATURES, s["f"]):
                        payload[key] = val
                    candidates.append(payload)
        except (OSError, ValueError, KeyError):
            pass
    return candidates


class Limits:
    def __init__(self):
        self.entries = defaultdict(deque)
        self.lock = Lock()

    def take(self, key, maximum, seconds=60):
        now = time.monotonic()
        with self.lock:
            for existing in list(self.entries):
                if self.entries[existing][-1] <= now - seconds:
                    del self.entries[existing]
            values = self.entries[key]
            while values and values[0] <= now - seconds:
                values.popleft()
            if len(values) >= maximum:
                return False
            values.append(now)
            return True


async def read_json(request, max_bytes=8192):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > max_bytes:
            raise HTTPException(413, f"Request exceeds {max_bytes // 1024} KiB.")
        raw.extend(chunk)
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Expected a JSON object.") from None
    if not isinstance(data, dict):
        raise HTTPException(422, "Expected a JSON object.")
    return data


def _clean_text(value, field, min_len=1, max_len=500, required=True):
    if value is None:
        if not required:
            return None
        raise HTTPException(422, f"Provide {field}.")
    if not isinstance(value, str):
        raise HTTPException(422, f"{field} must be text.")
    cleaned = value.strip()
    if len(cleaned) < min_len or len(cleaned) > max_len:
        if not required and not cleaned:
            return None
        raise HTTPException(422, f"{field} must be {min_len}–{max_len} characters.")
    return cleaned


class Workspace:
    def __init__(self, path):
        self.store = Store(path)
        self.limits = Limits()
        self.login_slots = asyncio.Semaphore(4)

    def seed_demo_job(self, models):
        """Seeds the labelled Default Demo Job once using genuine model inference."""
        if not models:
            return False
        candidates = load_demo_seed_rows()
        pairs = []
        for payload in candidates:
            try:
                sample, missing = validate(payload)
                result = screen(models, payload.get("sample_id"), sample, missing)
                pairs.append((sample, result))
            except HTTPException:
                continue
        return self.store.ensure_demo_samples(pairs)

    def allow_analyst(self, user_id):
        return self.limits.take(("analyst-global",), 30) and self.limits.take(("analyst", user_id), 8)

    def install(self, app):
        store = self.store

        @app.middleware("http")
        async def authenticate(request: Request, call_next):
            path = request.url.path.rstrip("/") or "/"

            def error(status, detail):
                return JSONResponse({"detail": detail}, status, headers={"Cache-Control": "no-store"})

            # Allow CORS preflight requests through cleanly without session cookies.
            if request.method == "OPTIONS":
                return await call_next(request)

            if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.headers.get("X-Jalrakshak-Request") != "1":
                return error(403, "Same-origin request header required.")

            if path not in PUBLIC:
                authorization = request.headers.get("Authorization")
                cookie = request.cookies.get(COOKIE, "")
                if authorization is not None:
                    scheme, _, token = authorization.partition(" ")
                    if scheme.lower() != "bearer" or not re.fullmatch(r"m1_[A-Za-z0-9_-]{43}", token):
                        return error(401, "Invalid mobile session.")
                else:
                    token = cookie if not cookie.startswith("m1_") else ""
                identity = await run_in_threadpool(store.identity, token)
                if identity is None:
                    return error(401, "Sign in to JalRakshak.")
                request.state.identity = identity
                request.state.session_token = token
                request.state.mobile_session = authorization is not None
                role = identity["role"]

                if path.startswith("/api/v1/admin/") and role != "admin":
                    return error(403, "Administrator access required.")

                if path.startswith("/api/v1/village/") and role != "village":
                    return error(403, "Verified village representative access required.")

                if path.startswith("/api/v1/operator/") and role not in ("operator", "admin"):
                    return error(403, "Operator access required.")

                if path in STAFF_ENDPOINTS and role not in ("admin", "operator"):
                    return error(403, "Laboratory screening access required.")

                if path in JOB_ENDPOINTS:
                    if role not in ("admin", "operator"):
                        return error(403, "Job workspace access denied for this role.")
                    job_id = request.headers.get("X-Jalrakshak-Job", "")
                    job = await run_in_threadpool(store.job, job_id, identity["id"]) if 0 < len(job_id) <= 64 else None
                    if job is None and (path != "/api/v1/analyst" or job_id):
                        return error(403, "Job unavailable or you are not assigned.")
                    request.state.job = job
                    request.state.store = store
                    if path == "/api/v1/analyst":
                        if job is None:
                            request.state.allow_unscoped_analyst = self.allow_analyst
                        elif not self.allow_analyst(identity["id"]):
                            return error(429, "Analyst request limit reached. Try again shortly.")

            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "no-referrer"
            return response

        # ==================== AUTH & PUBLIC VILLAGE REGISTRATION ====================

        @app.post("/api/v1/mobile/login")
        @app.post("/api/v1/login")
        async def login(request: Request, response: Response):
            mobile = request.url.path.rstrip("/") == "/api/v1/mobile/login"
            if not self.limits.take(("login-global",), 30):
                raise HTTPException(429, "Too many login requests. Try again shortly.")
            data = await read_json(request, 4096)
            user, password = data.get("user_id"), data.get("password")
            if not isinstance(user, str) or len(user) > 48 or not isinstance(password, str) or len(password) > 128:
                raise HTTPException(401, "Invalid user ID or password.")
            user = user.strip().lower()
            if not self.limits.take(("login", user), 5):
                raise HTTPException(429, "Too many login requests. Try again shortly.")
            try:
                await asyncio.wait_for(self.login_slots.acquire(), timeout=8.0)
            except asyncio.TimeoutError:
                raise HTTPException(429, "Login is busy. Try again shortly.") from None
            try:
                token, code, msg = await run_in_threadpool(
                    store.login_with_status, user, password,
                    "" if mobile else request.cookies.get(COOKIE, "")[:100], mobile=mobile
                )
            finally:
                self.login_slots.release()
            if code != 200:
                raise HTTPException(code, msg)
            identity = await run_in_threadpool(store.identity, token)
            if mobile:
                return {"access_token": token, "token_type": "Bearer", "expires_in": SESSION_SECONDS, "user": identity}
            response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="strict",
                                path="/", max_age=SESSION_SECONDS)
            return identity

        @app.post("/api/v1/register/village", status_code=201)
        async def register_village(request: Request):
            if not self.limits.take(("reg-global",), 20):
                raise HTTPException(429, "Too many registration attempts. Try again shortly.")
            data = await read_json(request, 4096)
            user_id = _clean_text(data.get("user_id"), "user_id", 3, 48).lower()
            password = data.get("password")
            if not isinstance(password, str) or not 12 <= len(password) <= 128:
                raise HTTPException(422, "Password must be 12–128 characters.")
            village_name = _clean_text(data.get("village_name"), "village_name", 2, 120)
            display_name = _clean_text(data.get("display_name"), "display_name", 2, 120, required=False)
            location = _clean_text(data.get("location"), "location", 2, 200, required=False)
            contact = _clean_text(data.get("contact"), "contact", 3, 120, required=False)
            try:
                account = await run_in_threadpool(
                    store.add_user,
                    user_id, password, "village", "pending",
                    display_name, village_name, location, contact, False,
                )
            except ValueError as err:
                raise HTTPException(422, str(err)) from None
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That user ID is already registered.") from None
            return {
                "user": account,
                "message": "Registration submitted and pending administrator verification.",
            }

        @app.post("/api/v1/logout")
        def logout(request: Request):
            store.logout(request.state.session_token)
            response = Response(status_code=204)
            if not request.state.mobile_session:
                response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict", path="/")
            return response

        @app.get("/api/v1/session")
        def session(request: Request):
            return request.state.identity

        @app.get("/api/v1/openapi.json", include_in_schema=False)
        def mobile_openapi(request: Request):
            return request.app.openapi()

        # ==================== GLOBAL EVALUATION (DISTINCT FROM JOB DATA) ====================

        @app.get("/api/v1/evaluation/metrics")
        def global_evaluation_metrics(request: Request):
            regional = request.app.state.regional_model
            return {
                "scope": "global_model_evaluation",
                "note": "Offline dataset holdout/validation metrics only — not job-specific counts.",
                "metrics": request.app.state.analyst_metrics,
                **({"groundwater_profile": regional[1]["evaluation"]} if regional else {}),
                "demo_job_id": DEMO_JOB_ID,
                "limitation": LIMITATION,
            }

        # ==================== JOB ROUTES (STRICTLY SCOPED) ====================

        @app.get("/api/v1/jobs")
        def my_jobs(request: Request):
            role = request.state.identity["role"]
            if role not in ("admin", "operator"):
                raise HTTPException(403, "Laboratory screening access required.")
            return {
                "jobs": store.list_jobs_for_user(request.state.identity["id"]),
                "demo_job_id": DEMO_JOB_ID,
            }

        @app.get("/api/v1/jobs/current")
        def current(request: Request):
            return request.state.job

        @app.get("/api/v1/jobs/summary")
        def summary(request: Request):
            return store.job_summary(request.state.job["id"])

        @app.get("/api/v1/jobs/history")
        def history(request: Request, sample_after: int = 0, analyst_after: int = 0):
            return store.history(request.state.job["id"], sample_after, analyst_after)

        @app.get("/api/v1/jobs/export")
        def export(request: Request, sample_after: int = 0, analyst_after: int = 0):
            job = request.state.job
            return JSONResponse(
                {
                    "job": job,
                    "summary": store.job_summary(job["id"]),
                    **store.history(job["id"], sample_after, analyst_after),
                },
                headers={"Content-Disposition": 'attachment; filename="jalrakshak-job.json"'},
            )

        # ==================== VILLAGE COMPLAINTS ====================

        @app.post("/api/v1/village/complaints", status_code=201)
        async def submit_complaint(request: Request):
            data = await read_json(request, 8192)
            identity = request.state.identity
            village_name = _clean_text(data.get("village_name") or identity.get("village_name"), "village_name", 2, 120)
            location_details = _clean_text(data.get("location_details"), "location_details", 2, 240)
            affected_area = _clean_text(data.get("affected_area"), "affected_area", 2, 160)
            description = _clean_text(data.get("description"), "description", 5, 2000)
            observations = _clean_text(data.get("observations"), "observations", 1, 1000, required=False)
            submission_date = _clean_text(data.get("submission_date"), "submission_date", 10, 10, required=False)
            if submission_date and not DATE_RE.fullmatch(submission_date):
                raise HTTPException(422, "submission_date must use YYYY-MM-DD format.")
            return await run_in_threadpool(
                store.create_complaint,
                identity["id"], village_name, location_details, affected_area,
                description, observations, submission_date,
            )

        @app.get("/api/v1/village/complaints")
        def list_my_complaints(request: Request):
            return {"complaints": store.list_complaints_for_village(request.state.identity["id"])}

        @app.get("/api/v1/village/complaints/{complaint_id}")
        def get_my_complaint(complaint_id: str, request: Request):
            comp = store.get_complaint_for_village(complaint_id, request.state.identity["id"])
            if comp is None:
                raise HTTPException(404, "Complaint not found.")
            return comp

        # ==================== OPERATOR WORKSPACE & REQUESTS ====================

        @app.get("/api/v1/operator/jobs")
        def operator_jobs(request: Request):
            return {
                "jobs": store.get_operator_jobs(request.state.identity["id"]),
                "demo_job_id": DEMO_JOB_ID,
            }

        @app.post("/api/v1/operator/requests", status_code=201)
        async def create_operator_request(request: Request):
            identity = request.state.identity
            job_id = request.headers.get("X-Jalrakshak-Job", "")
            job = await run_in_threadpool(store.job, job_id, identity["id"]) if 0 < len(job_id) <= 64 else None
            if job is None:
                raise HTTPException(403, "Job unavailable or you are not assigned.")
            data = await read_json(request, 8192)
            category = data.get("category")
            if category not in REQUEST_CATEGORIES:
                raise HTTPException(422, f"category must be one of: {', '.join(REQUEST_CATEGORIES)}.")
            title = _clean_text(data.get("title"), "title", 3, 140)
            details = _clean_text(data.get("details"), "details", 5, 2000)
            return await run_in_threadpool(store.create_operator_request, job["id"], identity["id"], category, title, details)

        @app.get("/api/v1/operator/requests")
        def list_operator_requests(request: Request):
            identity = request.state.identity
            job_id = request.headers.get("X-Jalrakshak-Job", "").strip() or None
            if job_id is not None:
                if len(job_id) > 64 or store.job(job_id, identity["id"]) is None:
                    raise HTTPException(403, "Job unavailable or you are not assigned.")
            return {"requests": store.list_operator_requests_for_operator(identity["id"], job_id)}

        # ==================== ADMIN MANAGEMENT CENTRE ====================

        @app.get("/api/v1/admin/overview")
        def admin_overview(request: Request):
            return {
                **store.admin_overview(),
                "global_evaluation_metrics": request.app.state.analyst_metrics,
                "demo_job_id": DEMO_JOB_ID,
            }

        @app.get("/api/v1/admin/registrations")
        def admin_registrations(status: str = "pending"):
            if status not in ("pending", "active", "rejected", "disabled", "all"):
                raise HTTPException(422, "Invalid status filter.")
            return {"registrations": store.list_users(role="village", status=None if status == "all" else status)}

        @app.post("/api/v1/admin/registrations/{user_id}/review")
        async def admin_review_registration(user_id: str, request: Request):
            data = await read_json(request, 4096)
            decision = data.get("decision")
            if decision not in ("approve", "reject"):
                raise HTTPException(422, "decision must be approve or reject.")
            reason = _clean_text(data.get("reason"), "reason", 1, 400, required=(decision == "reject"))
            updated, err = await run_in_threadpool(
                store.review_registration, user_id.strip().lower(), request.state.identity["id"], decision, reason
            )
            if err:
                raise HTTPException(404 if "not found" in err.lower() else 409, err)
            return updated

        @app.get("/api/v1/admin/users")
        def admin_users(role: str = "", status: str = ""):
            if role and role not in ("admin", "operator", "village"):
                raise HTTPException(422, "Invalid role filter.")
            if status and status not in ("active", "pending", "rejected", "disabled"):
                raise HTTPException(422, "Invalid status filter.")
            return {"users": store.list_users(role=role or None, status=status or None)}

        @app.post("/api/v1/admin/operators", status_code=201)
        async def admin_create_operator(request: Request):
            data = await read_json(request, 4096)
            user_id = _clean_text(data.get("user_id"), "user_id", 3, 48).lower()
            password = data.get("password")
            if not isinstance(password, str) or not 12 <= len(password) <= 128:
                raise HTTPException(422, "Password must be 12–128 characters.")
            display_name = _clean_text(data.get("display_name"), "display_name", 2, 120, required=False)
            assign_demo = bool(data.get("assign_demo", False))
            try:
                return await run_in_threadpool(
                    store.add_user, user_id, password, "operator", "active",
                    display_name, None, None, None, assign_demo,
                )
            except ValueError as err:
                raise HTTPException(422, str(err)) from None
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That user ID already exists.") from None

        @app.patch("/api/v1/admin/users/{user_id}")
        async def admin_update_user_status(user_id: str, request: Request):
            target = user_id.strip().lower()
            data = await read_json(request, 4096)
            new_status = data.get("status")
            if new_status not in ("active", "disabled"):
                raise HTTPException(422, "status must be active or disabled.")
            if target == request.state.identity["id"] and new_status == "disabled":
                raise HTTPException(409, "You cannot disable your own administrator account.")
            updated = await run_in_threadpool(store.set_user_status, target, new_status)
            if not updated:
                raise HTTPException(404, "User not found.")
            return updated

        @app.get("/api/v1/admin/complaints")
        def admin_list_complaints(status: str = ""):
            return {"complaints": store.list_complaints_admin(status=status or None)}

        @app.get("/api/v1/admin/complaints/{complaint_id}")
        def admin_get_complaint(complaint_id: str):
            comp = store.get_complaint_admin(complaint_id)
            if not comp:
                raise HTTPException(404, "Complaint not found.")
            return comp

        @app.post("/api/v1/admin/complaints/{complaint_id}/review")
        async def admin_review_complaint(complaint_id: str, request: Request):
            data = await read_json(request, 4096)
            decision = data.get("decision")
            if decision not in ("approve", "reject", "under_review"):
                raise HTTPException(422, "decision must be approve, reject, or under_review.")
            reason = _clean_text(data.get("reason"), "reason", 1, 600, required=(decision == "reject"))
            updated, err = await run_in_threadpool(
                store.review_complaint, complaint_id, request.state.identity["id"], decision, reason
            )
            if err:
                raise HTTPException(404 if "not found" in err.lower() else 409, err)
            return updated

        @app.post("/api/v1/admin/complaints/{complaint_id}/create-job", status_code=201)
        async def admin_create_job_from_complaint(complaint_id: str, request: Request):
            data = await read_json(request, 4096)
            job_name = _clean_text(data.get("name"), "name", 1, 100, required=False)
            operator_id = _clean_text(data.get("operator_user_id"), "operator_user_id", 3, 48, required=False)
            if operator_id:
                operator_id = operator_id.lower()
            job, complaint, status_code, err = await run_in_threadpool(
                store.create_job_from_complaint, complaint_id, request.state.identity["id"], job_name, operator_id
            )
            if err:
                raise HTTPException(status_code, err)
            return {"job": job, "complaint": complaint}

        @app.get("/api/v1/admin/operator-requests")
        def admin_list_operator_requests(status: str = "", job_id: str = ""):
            if status and status not in REQUEST_STATUSES:
                raise HTTPException(422, "Invalid status filter.")
            return {"requests": store.list_operator_requests_admin(status=status or None, job_id=job_id or None)}

        @app.post("/api/v1/admin/operator-requests/{request_id}/respond")
        async def admin_respond_operator_request(request_id: str, request: Request):
            data = await read_json(request, 4096)
            status = data.get("status")
            if status not in REQUEST_STATUSES:
                raise HTTPException(422, f"status must be one of: {', '.join(REQUEST_STATUSES)}.")
            response_text = _clean_text(data.get("response"), "response", 1, 1500)
            updated = await run_in_threadpool(
                store.respond_operator_request, request_id, request.state.identity["id"], status, response_text
            )
            if not updated:
                raise HTTPException(404, "Operator request not found.")
            return updated

        @app.get("/api/v1/admin/jobs")
        def admin_list_jobs():
            return {"jobs": store.list_all_jobs(), "demo_job_id": DEMO_JOB_ID}

        @app.get("/api/v1/admin/jobs/{job_id}")
        def admin_get_job(job_id: str):
            detail = store.get_job_detail_admin(job_id)
            if not detail:
                raise HTTPException(404, "Job not found.")
            return {**detail, "history": store.history(job_id)}

        @app.post("/api/v1/admin/jobs", status_code=201)
        async def create_job(request: Request):
            data = await read_json(request, 4096)
            name = _clean_text(data.get("name"), "name", 1, 100)
            return await run_in_threadpool(store.create_job, name, request.state.identity["id"])

        @app.post("/api/v1/admin/assignments", status_code=204)
        async def assign(request: Request):
            data = await read_json(request, 4096)
            job, user = data.get("job_id"), data.get("user_id")
            if not isinstance(job, str) or len(job) > 64 or not isinstance(user, str) or len(user) > 48:
                raise HTTPException(422, "Provide a valid job ID and user ID.")
            try:
                await run_in_threadpool(store.assign, job.strip(), user.strip().lower())
            except LookupError as err:
                raise HTTPException(404, str(err)) from None
            except PermissionError as err:
                raise HTTPException(422, str(err)) from None
            except ValueError as err:
                raise HTTPException(409, str(err)) from None
            except sqlite3.IntegrityError:
                raise HTTPException(404, "Job or user does not exist.") from None
            return Response(status_code=204)

        @app.delete("/api/v1/admin/assignments", status_code=204)
        async def unassign(request: Request):
            data = await read_json(request, 4096)
            job, user = data.get("job_id"), data.get("user_id")
            if not isinstance(job, str) or len(job) > 64 or not isinstance(user, str) or len(user) > 48:
                raise HTTPException(422, "Provide a valid job ID and user ID.")
            await run_in_threadpool(store.unassign, job.strip(), user.strip().lower())
            return Response(status_code=204)

        @app.post("/api/v1/admin/jobs/{job_id}/publish-summary")
        async def admin_publish_summary(job_id: str, request: Request):
            data = await read_json(request, 8192)
            summary_text = _clean_text(data.get("summary_text"), "summary_text", 5, 4000)
            publish = data.get("publish", True)
            if type(publish) is not bool:
                raise HTTPException(422, "publish must be true or false.")
            updated = await run_in_threadpool(
                store.publish_job_summary, job_id, request.state.identity["id"], summary_text, publish
            )
            if not updated:
                raise HTTPException(404, "Job not found.")
            return {**updated, "limitation": LIMITATION}

        attach_investigations(app, store, read_json)

        # Register CORS outermost so preflight and 401/403 error responses include CORS headers.
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins(),
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "X-Jalrakshak-Request", "X-Jalrakshak-Job"],
            expose_headers=["Content-Disposition"],
        )


def create_public_app(path=None):
    return create_app(workspace=Workspace(path or default_path()))


app = create_public_app()
