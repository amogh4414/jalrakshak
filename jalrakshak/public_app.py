"""Authenticated Dev Tunnel entry point. Bind this app to loopback."""
import asyncio
import json
import sqlite3
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .member4_api import create_app
from .workspace import SESSION_SECONDS, Store, default_path

COOKIE = "__Host-jal_session"
JOB_ENDPOINTS = {"/api/v1/screen", "/api/v1/screen-csv", "/api/v1/analyst",
                 "/api/v1/jobs/current", "/api/v1/jobs/history", "/api/v1/jobs/export"}
PUBLIC = {"/", "/index.html", "/style.css", "/app.js", "/analyst.js", "/charts.js",
          "/portal.js", "/api/v1/login"}


class Limits:
    def __init__(self):
        self.entries = defaultdict(deque)
        self.lock = Lock()

    def take(self, key, maximum, seconds=60):
        now = time.monotonic()
        with self.lock:
            # All rules use a one-minute window. Remove expired unknown-account keys too.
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


async def small_json(request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 4096:
            raise HTTPException(413, "Request exceeds 4 KiB.")
        raw.extend(chunk)
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Expected a JSON object.") from None
    if not isinstance(data, dict):
        raise HTTPException(422, "Expected a JSON object.")
    return data


class Workspace:
    def __init__(self, path):
        self.store = Store(path)
        self.limits = Limits()
        self.login_slots = asyncio.Semaphore(2)

    def install(self, app):
        store = self.store

        @app.middleware("http")
        async def authenticate(request: Request, call_next):
            path = request.url.path.rstrip("/") or "/"
            def error(status, detail):
                return JSONResponse({"detail": detail}, status, headers={"Cache-Control": "no-store"})

            if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.headers.get("X-Jalrakshak-Request") != "1":
                return error(403, "Same-origin request header required.")
            if path not in PUBLIC:
                identity = await run_in_threadpool(store.identity, request.cookies.get(COOKIE, ""))
                if identity is None:
                    return error(401, "Sign in to JalRakshak.")
                request.state.identity = identity
                if path.startswith("/api/v1/admin/") and identity["role"] != "admin":
                    return error(403, "Administrator access required.")
                if path in JOB_ENDPOINTS:
                    job_id = request.headers.get("X-Jalrakshak-Job", "")
                    job = await run_in_threadpool(store.job, job_id, identity["id"]) if 0 < len(job_id) <= 64 else None
                    if job is None:
                        return error(403, "Job unavailable or you are not assigned.")
                    request.state.job = job
                    request.state.store = store
                    if path == "/api/v1/analyst" and (
                        not self.limits.take(("analyst-global",), 30)
                        or not self.limits.take(("analyst", identity["id"]), 8)
                    ):
                        return error(429, "Analyst request limit reached. Try again shortly.")
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "no-referrer"
            return response

        @app.post("/api/v1/login")
        async def login(request: Request, response: Response):
            if not self.limits.take(("login-global",), 30):
                raise HTTPException(429, "Too many login requests. Try again shortly.")
            data = await small_json(request)
            user, password = data.get("user_id"), data.get("password")
            if not isinstance(user, str) or len(user) > 48 or not isinstance(password, str) or len(password) > 128:
                raise HTTPException(401, "Invalid user ID or password.")
            user = user.strip().lower()
            if not self.limits.take(("login", user), 5):
                raise HTTPException(429, "Too many login requests. Try again shortly.")
            if self.login_slots.locked():
                raise HTTPException(429, "Login is busy. Try again shortly.")
            async with self.login_slots:
                token = await run_in_threadpool(store.login, user, password, request.cookies.get(COOKIE, "")[:100])
            if not token:
                raise HTTPException(401, "Invalid user ID or password.")
            response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="strict",
                                path="/", max_age=SESSION_SECONDS)
            return await run_in_threadpool(store.identity, token)

        @app.post("/api/v1/logout")
        def logout(request: Request):
            store.logout(request.cookies[COOKIE])
            response = Response(status_code=204)
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict", path="/")
            return response

        @app.get("/api/v1/session")
        def session(request: Request):
            return request.state.identity

        @app.post("/api/v1/admin/jobs", status_code=201)
        async def create_job(request: Request):
            data = await small_json(request)
            name = data.get("name")
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
                raise HTTPException(422, "Use a job name of 1–100 characters.")
            return await run_in_threadpool(store.create_job, name.strip(), request.state.identity["id"])

        @app.post("/api/v1/admin/assignments", status_code=204)
        async def assign(request: Request):
            data = await small_json(request)
            job, user = data.get("job_id"), data.get("user_id")
            if not isinstance(job, str) or len(job) > 64 or not isinstance(user, str) or len(user) > 48:
                raise HTTPException(422, "Provide a valid job ID and user ID.")
            try:
                await run_in_threadpool(store.assign, job, user.strip().lower())
            except sqlite3.IntegrityError:
                raise HTTPException(404, "Job or user does not exist.") from None
            return Response(status_code=204)

        @app.get("/api/v1/jobs/current")
        def current(request: Request):
            return request.state.job

        @app.get("/api/v1/jobs/history")
        def history(request: Request, sample_after: int = 0, analyst_after: int = 0):
            return store.history(request.state.job["id"], sample_after, analyst_after)

        @app.get("/api/v1/jobs/export")
        def export(request: Request, sample_after: int = 0, analyst_after: int = 0):
            job = request.state.job
            return JSONResponse({"job": job, **store.history(job["id"], sample_after, analyst_after)},
                                headers={"Content-Disposition": 'attachment; filename="jalrakshak-job.json"'})


def create_public_app(path=None):
    return create_app(workspace=Workspace(path or default_path()))


app = create_public_app()
