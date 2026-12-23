"""Authenticated v1 report routes for both browser and mobile clients."""
import json
from datetime import date

from fastapi import HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from .investigations import ACTIONS, AUTHORITIES, PRIORITIES, REVIEW_ACTIONS, REVIEW_STATES, Investigations


def text_field(data, name, *, required=False, minimum=1, maximum=4000):
    value = data.get(name)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise HTTPException(422, f"{name} must contain {minimum} to {maximum} characters.")
    return value.strip()


def choice(data, name, options, default=None):
    value = data.get(name, default)
    if value not in options:
        raise HTTPException(422, f"Invalid {name}.")
    return value


def version(data, optional=False):
    value = data.get("version")
    if value is None and optional:
        return None
    if type(value) is not int or value < 1:
        raise HTTPException(422, "A positive report version is required.")
    return value


def attach_investigations(app, store, read_json):
    service = Investigations(store)

    def operator_context(request):
        job = request.headers.get("X-Jalrakshak-Job", "")
        if not 0 < len(job) <= 64:
            raise HTTPException(403, "An assigned job header is required.")
        return job, request.state.identity["id"]

    async def draft(request, operation):
        job, actor = operator_context(request)
        data = await read_json(request, 32768)
        fields = {"version": version(data, optional=operation == "create")}
        for name in ("observations", "recommendations", "location"):
            value = text_field(data, name, minimum=1 if name == "location" else 0,
                               maximum=500 if name == "location" else 4000)
            if value is not None:
                fields[name] = value
        return await run_in_threadpool(service.operator, job, actor, operation, fields)

    @app.post("/api/v1/operator/report")
    async def create_report(request: Request):
        return await draft(request, "create")

    @app.get("/api/v1/operator/report")
    def get_report(request: Request):
        return service.operator(*operator_context(request), "get", {})

    @app.patch("/api/v1/operator/report")
    async def save_report(request: Request):
        return await draft(request, "save")

    @app.post("/api/v1/operator/report/submit")
    async def submit_report(request: Request):
        job, actor = operator_context(request)
        data = await read_json(request)
        return await run_in_threadpool(service.operator, job, actor, "submit", {"version": version(data)})

    @app.get("/api/v1/operator/investigation-status")
    def operator_status(request: Request):
        return service.status(*operator_context(request))

    @app.get("/api/v1/admin/investigations/{job_id}/status")
    def admin_status(job_id: str, request: Request):
        return service.status(job_id, request.state.identity["id"], admin=True)

    @app.get("/api/v1/admin/reports")
    def review_queue(after: str = "", status: str | None = None):
        if status is not None and status not in REVIEW_STATES:
            raise HTTPException(422, "Use submitted or in_review for the review queue status.")
        return service.queue(after, status)

    @app.get("/api/v1/admin/reports/{report_id}")
    def review_report(report_id: str):
        return service.report(report_id)

    @app.post("/api/v1/admin/reports/{report_id}/decisions")
    async def record_decision(report_id: str, request: Request):
        data = await read_json(request, 32768)
        name = choice(data, "decision", (*REVIEW_ACTIONS, "recommend_intervention", "publish", "resolve"))
        fields = {
            "version": version(data), "decision": name,
            "remarks": text_field(data, "remarks") or "",
            "justification": text_field(data, "justification", required=name != "review", minimum=12) or "",
            "priority": choice(data, "priority", PRIORITIES, "routine"),
            "recommended_action": choice(
                data, "recommended_action", ACTIONS if name == "recommend_intervention" else (*ACTIONS, ""),
                "further_laboratory_testing" if name == "request_testing" else "",
            ),
        }
        if name == "publish":
            fields["summary_text"] = text_field(data, "summary_text", required=True, minimum=5)
        return await run_in_threadpool(service.decide, report_id, request.state.identity["id"], fields)

    @app.get("/api/v1/admin/reports/{report_id}/referral")
    def get_referral(report_id: str, request: Request):
        return service.referral(report_id, request.state.identity["id"], "get", {})

    @app.post("/api/v1/admin/reports/{report_id}/referral")
    async def prepare_referral(report_id: str, request: Request):
        data = await read_json(request, 32768)
        if data.get("confirmed") is not True:
            raise HTTPException(422, "Confirm preparation of the referral.")
        recipient = text_field(data, "verified_recipient", maximum=500)
        verification = text_field(data, "recipient_verification", required=bool(recipient), minimum=12, maximum=500)
        if verification and not recipient:
            raise HTTPException(422, "Provide the recipient verified by this reference.")
        fields = {
            "version": version(data), "authority": choice(data, "authority", AUTHORITIES),
            "verified_recipient": recipient, "recipient_verification": verification,
            "evidence_summary": text_field(data, "evidence_summary", required=True, minimum=12),
        }
        return await run_in_threadpool(service.referral, report_id, request.state.identity["id"], "prepare", fields)

    @app.post("/api/v1/admin/reports/{report_id}/referral/status")
    async def referral_status(report_id: str, request: Request):
        data = await read_json(request, 32768)
        status = choice(data, "status", ("awaiting_external_submission", "submitted_through_verified_channel",
                                         "acknowledged", "action_pending"))
        if data.get("confirmed") is not True:
            raise HTTPException(422, "Confirm the external status update.")
        fields = {
            "version": version(data), "status": status,
            "justification": text_field(data, "evidence_reference", required=True, minimum=12),
            "remarks": text_field(data, "channel", required=status in
                                  ("submitted_through_verified_channel", "acknowledged"), maximum=500) or "",
        }
        return await run_in_threadpool(service.referral, report_id, request.state.identity["id"], "status", fields)

    @app.post("/api/v1/admin/reports/{report_id}/corrective-work")
    async def decide_corrective_work(report_id: str, request: Request):
        data = await read_json(request, 32768)
        decision = choice(data, "decision", ("corrective_work_required", "no_corrective_work_required",
                                             "additional_laboratory_testing_required"))
        if data.get("confirmed") is not True:
            raise HTTPException(422, "Confirm the corrective-work decision.")
        actor = request.state.identity["id"]
        fields = {
            "version": version(data), "decision": decision,
            "justification": text_field(data, "justification", required=True, minimum=12),
            "priority": choice(data, "priority", PRIORITIES, "routine"),
            "remarks": text_field(data, "remarks") or "", "recommended_action": "",
        }
        if decision == "additional_laboratory_testing_required":
            fields.update(decision="request_testing", recommended_action="further_laboratory_testing")
            return await run_in_threadpool(service.decide, report_id, actor, fields)
        summary = text_field(data, "public_summary", required=True, minimum=5)
        if decision == "no_corrective_work_required":
            fields["remarks"] = summary
        else:
            target = text_field(data, "target_completion_date", minimum=10, maximum=10)
            if target:
                try:
                    if date.fromisoformat(target).isoformat() != target:
                        raise ValueError
                except ValueError:
                    raise HTTPException(422, "Use YYYY-MM-DD for target_completion_date.") from None
            fields["recommended_action"] = text_field(data, "recommended_action", required=True, maximum=500)
            fields["details"] = {
                "work_description": text_field(data, "work_description", required=True, minimum=12),
                "recommended_action": fields["recommended_action"],
                "responsible_authority": text_field(data, "responsible_authority", required=True, maximum=500),
                "priority": fields["priority"], "target_completion_date": target,
                "public_summary": summary, "administrative_remarks": fields["remarks"],
            }
        return await run_in_threadpool(service.corrective_work, report_id, actor, "decide", fields)

    @app.get("/api/v1/admin/reports/{report_id}/work-order")
    def get_work_order(report_id: str, request: Request):
        return service.corrective_work(report_id, request.state.identity["id"], "get", {})

    @app.post("/api/v1/admin/reports/{report_id}/work-order/status")
    async def update_work_order(report_id: str, request: Request):
        data = await read_json(request, 32768)
        status = choice(data, "status", ("assigned", "in_progress", "completed", "completion_verified"))
        if data.get("confirmed") is not True:
            raise HTTPException(422, "Confirm the work status update.")
        evidence_field = {"completed": "completion_evidence", "completion_verified": "verification_details"}.get(
            status, "remarks"
        )
        fields = {
            "version": version(data), "status": status,
            "justification": text_field(data, "justification", required=True, minimum=12),
            "remarks": text_field(data, evidence_field, required=True, minimum=12),
        }
        return await run_in_threadpool(service.corrective_work, report_id, request.state.identity["id"], "status", fields)

    @app.get("/api/v1/admin/reports/{report_id}/export")
    def export_reviewed_report(report_id: str):
        report = service.report(report_id, approved_only=True)
        report.pop("work_order", None)
        report["events"] = [event for event in report["events"] if event["type"] in
                            ("submit", "review", "approve", "recommend_intervention")]
        report["versions"] = [entry for entry in report["versions"] if entry["version"] == report["version"]]
        return Response(json.dumps(report, indent=2, ensure_ascii=False), media_type="application/json", headers={
            "Content-Disposition": f'attachment; filename="investigation-{report["report_id"]}.json"',
        })
