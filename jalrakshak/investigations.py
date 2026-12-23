"""Transactional investigation reports, decisions, and referral records."""
import json
import time
from uuid import uuid4

from fastapi import HTTPException

from .schema import LIMITATION

SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS investigation_reports (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id),
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS investigation_report_versions (
    report_id TEXT NOT NULL REFERENCES investigation_reports(id),
    version INTEGER NOT NULL,
    operator_id TEXT NOT NULL REFERENCES users(id),
    status TEXT NOT NULL CHECK(status IN
        ('draft','submitted','in_review','revision_required','additional_testing_requested','approved')),
    evidence TEXT NOT NULL,
    observations TEXT NOT NULL,
    recommendations TEXT NOT NULL,
    created INTEGER NOT NULL,
    submitted INTEGER,
    PRIMARY KEY(report_id, version)
);
CREATE INDEX IF NOT EXISTS investigation_review_queue
    ON investigation_report_versions(status, submitted);
CREATE TABLE IF NOT EXISTS government_referrals (
    id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL UNIQUE,
    version INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN
      ('draft','prepared','awaiting_external_submission','submitted_through_verified_channel',
       'acknowledged','action_pending','resolved')),
    details TEXT NOT NULL,
    created INTEGER NOT NULL,
    FOREIGN KEY(report_id, version) REFERENCES investigation_report_versions(report_id, version)
);
CREATE TABLE IF NOT EXISTS investigation_events (
    id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    actor_id TEXT NOT NULL REFERENCES users(id),
    type TEXT NOT NULL,
    remarks TEXT NOT NULL,
    justification TEXT NOT NULL,
    priority TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    created INTEGER NOT NULL,
    UNIQUE(report_id, version, type),
    FOREIGN KEY(report_id, version) REFERENCES investigation_report_versions(report_id, version)
);
CREATE TABLE IF NOT EXISTS investigation_work_orders (
    sequence INTEGER PRIMARY KEY,
    complaint_id TEXT NOT NULL UNIQUE REFERENCES complaints(id),
    report_id TEXT NOT NULL UNIQUE,
    version INTEGER NOT NULL,
    decision_id TEXT NOT NULL UNIQUE REFERENCES investigation_events(id),
    status TEXT NOT NULL CHECK(status IN
      ('awaiting_assignment','assigned','in_progress','completed','completion_verified','resolved')),
    details TEXT NOT NULL,
    completion_evidence TEXT,
    verification_details TEXT,
    updated INTEGER NOT NULL,
    FOREIGN KEY(report_id, version) REFERENCES investigation_report_versions(report_id, version)
);
COMMIT;
"""

PRIORITIES = ("routine", "requires_attention", "urgent", "critical")
ACTIONS = ("further_laboratory_testing", "water_source_inspection", "distribution_system_investigation",
           "treatment_or_remediation_assessment", "alternative_water_supply_assessment", "continued_monitoring")
AUTHORITIES = ("gram_panchayat", "municipal_water_department", "district_administration",
               "public_health_department", "water_supply_authority", "pollution_control_authority",
               "other_authorized_authority")
REVIEW_STATES = ("submitted", "in_review")
REVIEW_ACTIONS = {
    "review": "in_review", "approve": "approved", "return_for_revision": "revision_required",
    "request_testing": "additional_testing_requested",
}
WORK_NEXT = {
    "awaiting_assignment": "assigned", "assigned": "in_progress", "in_progress": "completed",
    "completed": "completion_verified", "completion_verified": "resolved",
}
WORK_PUBLIC = {
    "awaiting_assignment": "work_awaiting_assignment", "assigned": "work_assigned",
    "in_progress": "work_in_progress", "completed": "work_completed",
    "completion_verified": "completion_verified", "resolved": "complaint_resolved",
}
REFERRAL_NEXT = {
    "prepared": ("awaiting_external_submission", "submitted_through_verified_channel"),
    "awaiting_external_submission": ("submitted_through_verified_channel",),
    "submitted_through_verified_channel": ("acknowledged", "action_pending"),
    "acknowledged": ("action_pending",),
    "action_pending": (),
}


def conflict(message):
    raise HTTPException(409, message)


def audit(conn, report, actor, action, details=None):
    details = details or {}
    event_id = uuid4().hex
    conn.execute(
        """INSERT INTO investigation_events VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (event_id, report["report_id"], report["version"], actor, action,
         details.get("remarks", ""), details.get("justification", ""), details.get("priority", "routine"),
         details.get("recommended_action", ""), int(time.time())),
    )

    return event_id


def public_progress(conn, complaint, job):
    updates = ["concern_received"]
    if complaint["status"] in ("approved", "assigned", "screening_complete", "summary_published"):
        updates.append("complaint_verified")
    if complaint["status"] in ("assigned", "screening_complete", "summary_published"):
        updates.append("investigation_assigned")
    if conn.execute("SELECT 1 FROM samples WHERE job=? LIMIT 1", (job["id"],)).fetchone():
        updates.append("samples_analysed")
    events = conn.execute(
        """SELECT e.type FROM investigation_events e JOIN investigation_reports r
           ON r.id=e.report_id WHERE r.job_id=? ORDER BY e.rowid""", (job["id"],)
    )
    labels = {
        "submit": ("report_submitted",), "review": ("under_administrative_review",),
        "request_testing": ("additional_testing_requested",), "prepare_referral": ("referral_prepared",),
        "submitted_through_verified_channel": ("referred_to_relevant_authority",),
        "no_corrective_work": ("no_corrective_work_recommended",),
        "approve_corrective_work": ("corrective_work_approved", "work_awaiting_assignment"),
        "resolve": ("investigation_resolved",), "publish": ("reviewed_findings_available",),
        **{"work_" + status: (label,) for status, label in WORK_PUBLIC.items()},
    }
    for event in events:
        updates.extend(labels.get(event[0], ()))
    if job["summary_published"] and "reviewed_findings_available" not in updates:
        updates.append("reviewed_findings_available")
    if job["status"] == "closed" and "investigation_resolved" not in updates:
        updates.append("investigation_resolved")
    return list(reversed(dict.fromkeys(reversed(updates))))



def public_work(conn, complaint_id):
    row = conn.execute(
        "SELECT sequence,status,details FROM investigation_work_orders WHERE complaint_id=?", (complaint_id,)
    ).fetchone()
    if row:
        return {"work_order_id": f"WRK-{row['sequence']:06d}", "status": WORK_PUBLIC[row["status"]],
                "summary": json.loads(row["details"])["public_summary"]}
    summary = conn.execute(
        """SELECT e.remarks FROM investigation_events e
           JOIN investigation_reports r ON r.id=e.report_id JOIN jobs j ON j.id=r.job_id
           WHERE j.complaint_id=? AND e.type='no_corrective_work'""", (complaint_id,)
    ).fetchone()
    if summary:
        return {"work_order_id": None, "status": "no_corrective_work_recommended", "summary": summary[0]}
    return None


class Investigations:
    def __init__(self, store):
        self.store = store

    def _current(self, conn, job_id=None, report_id=None):
        return conn.execute(
            """SELECT v.*, r.job_id FROM investigation_reports r
               JOIN investigation_report_versions v ON v.report_id=r.id
               WHERE r.job_id=? OR r.id=? ORDER BY v.version DESC LIMIT 1""",
            (job_id, report_id),
        ).fetchone()

    def _required(self, conn, **scope):
        row = self._current(conn, **scope)
        if row is None:
            raise HTTPException(404, "Investigation report not found.")
        return row

    def _operator_job(self, conn, job_id, actor):
        job = conn.execute(
            """SELECT j.* FROM jobs j JOIN assignments a ON a.job=j.id
               JOIN users u ON u.id=a.user_id
               WHERE j.id=? AND u.id=? AND u.role='operator' AND u.status='active'""",
            (job_id, actor),
        ).fetchone()
        if job is None:
            raise HTTPException(403, "An assigned operator is required.")
        if job["is_demo"]:
            conflict("The demo job cannot enter administrative review.")
        return job

    def _snapshot(self, conn, job, location):
        rows = conn.execute(
            "SELECT id, display_id, raw, result, created FROM samples WHERE job=? ORDER BY id", (job["id"],)
        ).fetchall()
        if not rows:
            conflict("Screen at least one sample before creating a report.")
        samples = [{"record_id": row["id"], "sample_id": row["display_id"], "created": row["created"],
                    "measurements": json.loads(row["raw"]), "screening": json.loads(row["result"])}
                   for row in rows]
        complaint = conn.execute("SELECT location_details FROM complaints WHERE id=?",
                                 (job["complaint_id"],)).fetchone()
        analyst = conn.execute(
            "SELECT id,result FROM analyst_history WHERE job=? ORDER BY id DESC LIMIT 1", (job["id"],)
        ).fetchone()
        analysis = json.loads(analyst["result"]) if analyst else None
        if analysis and (not analysis.get("sample_ids") or analysis.get("mode") == "greeting"):
            analysis = None
        return {
            "complaint_id": job["complaint_id"], "job_name": job["name"],
            "location": location or (complaint["location_details"] if complaint else None),
            "samples": samples,
            "analysis": {"record_id": analyst["id"], "result": analysis} if analysis else None,
            "limitations": [LIMITATION, "Ridge pH estimates are weak context. Classifier scores reflect dataset labels. "
                            "Isolation Forest measures statistical rarity. K-Means profiles are descriptive."],
        }

    def _view(self, conn, row, *, export=False):
        report = dict(row)
        report["evidence"] = json.loads(row["evidence"])
        report["versions"] = []
        for entry in conn.execute(
            "SELECT * FROM investigation_report_versions WHERE report_id=? ORDER BY version", (row["report_id"],)
        ):
            version = dict(entry)
            version["evidence"] = json.loads(entry["evidence"])
            report["versions"].append(version)
        events = [dict(event) for event in conn.execute(
            "SELECT * FROM investigation_events WHERE report_id=? ORDER BY rowid", (row["report_id"],)
        )]
        if not export:
            events = [
                (event if event["type"] in OPERATOR_FEEDBACK else
                 {key: event[key] for key in ("id", "report_id", "version", "type", "created")})
                for event in events if event["type"] not in REFERRAL_PRIVATE_EVENTS
            ]
        report["events"] = events
        if export:
            report["work_order"] = self._work_order(conn, row["report_id"])
        report["investigation_status"] = self._status(conn, row)
        return report

    def status(self, job_id, actor, admin=False):
        with self.store.db() as conn:
            conn.execute("BEGIN")
            job = (conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
                   if admin else self._operator_job(conn, job_id, actor))
            if job is None:
                raise HTTPException(404, "Investigation not found.")
            row = self._current(conn, job_id=job_id)
            complaint = conn.execute("SELECT created FROM complaints WHERE id=?", (job["complaint_id"],)).fetchone()
            history = []
            if complaint:
                history.append({"type": "complaint_received", "created": complaint["created"]})
            assigned = conn.execute(
                """SELECT 1 FROM assignments a JOIN users u ON a.user_id=u.id
                   WHERE a.job=? AND u.role='operator' LIMIT 1""", (job_id,)
            ).fetchone()
            if assigned:
                history.append({"type": "investigation_assigned", "created": None})
            first_sample = conn.execute("SELECT MIN(created) FROM samples WHERE job=?", (job_id,)).fetchone()[0]
            if first_sample is not None:
                history.append({"type": "sample_screening_completed", "created": first_sample})
            if row:
                events = conn.execute(
                    "SELECT type,version,created FROM investigation_events WHERE report_id=? ORDER BY rowid",
                    (row["report_id"],),
                )
                history.extend(dict(event) for event in events)
            current = self._status(conn, row) if row else (history[-1]["type"] if history else "unassigned")
            return {"job_id": job_id, "investigation_status": current, "events": history}

    def _status(self, conn, row):
        job = conn.execute("SELECT status FROM jobs WHERE id=?", (row["job_id"],)).fetchone()
        if job["status"] == "closed":
            return "resolved"
        referral = conn.execute("SELECT status FROM government_referrals WHERE report_id=?",
                                (row["report_id"],)).fetchone()
        if referral:
            return {
                "prepared": "referral_prepared", "awaiting_external_submission": "referral_prepared",
                "submitted_through_verified_channel": "referred_to_authority", "acknowledged": "referred_to_authority",
                "action_pending": "action_pending", "resolved": "resolved",
            }.get(referral["status"], "administrative_intervention_recommended")
        if self._event(conn, row, "recommend_intervention"):
            return "administrative_intervention_recommended"
        return {"draft": "report_drafted", "submitted": "report_submitted",
                "in_review": "pending_administrative_review", "approved": "report_approved"}.get(
                    row["status"], row["status"])

    def _event(self, conn, row, action):
        return conn.execute(
            "SELECT * FROM investigation_events WHERE report_id=? AND version=? AND type=?",
            (row["report_id"], row["version"], action),
        ).fetchone()

    def _require_version(self, row, version):
        if row["version"] != version:
            conflict("Report version changed. Refresh before retrying.")

    def operator(self, job_id, actor, operation, data):
        with self.store.db() as conn:
            conn.execute("BEGIN" if operation == "get" else "BEGIN IMMEDIATE")
            job = self._operator_job(conn, job_id, actor)
            row = self._current(conn, job_id=job_id)
            if operation == "get":
                return self._view(conn, self._required(conn, job_id=job_id))
            if job["status"] == "closed":
                conflict("The investigation is closed.")
            if operation == "create":
                if row and row["status"] == "draft":
                    return self._view(conn, row)
                if row:
                    self._require_version(row, data.get("version"))
                    if row["status"] not in ("revision_required", "additional_testing_requested"):
                        conflict("The current report cannot be revised.")
                report_id = row["report_id"] if row else uuid4().hex
                version = row["version"] + 1 if row else 1
                now = int(time.time())
                location = data.get("location") or (json.loads(row["evidence"])["location"] if row else None)
                evidence = self._snapshot(conn, job, location)
                if row is None:
                    conn.execute("INSERT INTO investigation_reports VALUES (?,?,?)", (report_id, job_id, now))
                conn.execute(
                    """INSERT INTO investigation_report_versions VALUES (?,?,?, 'draft', ?,?,?,?,NULL)""",
                    (report_id, version, actor, json.dumps(evidence),
                     data.get("observations", row["observations"] if row else ""),
                     data.get("recommendations", row["recommendations"] if row else ""), now),
                )
                row = self._required(conn, job_id=job_id)
                audit(conn, row, actor, "create_draft")
            else:
                row = self._required(conn, job_id=job_id)
                self._require_version(row, data["version"])
                if row["operator_id"] != actor:
                    raise HTTPException(403, "Only the draft author can change or submit it.")
                if operation == "submit" and row["submitted"] is not None:
                    return self._view(conn, row)
                if row["status"] != "draft":
                    conflict("Only a draft can be changed or submitted.")
                if operation == "save":
                    evidence = self._snapshot(conn, job, data.get("location") or json.loads(row["evidence"])["location"])
                    conn.execute(
                        """UPDATE investigation_report_versions SET observations=?, recommendations=?, evidence=?
                           WHERE report_id=? AND version=?""",
                        (data.get("observations", row["observations"]), data.get("recommendations", row["recommendations"]),
                         json.dumps(evidence), row["report_id"], row["version"]),
                    )
                else:
                    if not json.loads(row["evidence"])["location"]:
                        conflict("Save the investigation location before submitting.")
                    conn.execute(
                        """UPDATE investigation_report_versions SET status='submitted', submitted=?
                           WHERE report_id=? AND version=?""",
                        (int(time.time()), row["report_id"], row["version"]),
                    )
                    audit(conn, row, actor, "submit")
            return self._view(conn, self._required(conn, job_id=job_id))

    def queue(self, after, status=None):
        with self.store.db() as conn:
            rows = conn.execute(
                """SELECT v.report_id,v.version,v.status,v.operator_id,v.submitted,r.job_id,j.name AS job_name
                   FROM investigation_report_versions v JOIN investigation_reports r ON r.id=v.report_id
                   JOIN jobs j ON j.id=r.job_id
                   WHERE v.status IN ('submitted','in_review') AND v.report_id>?
                     AND (? IS NULL OR v.status=?) ORDER BY v.report_id LIMIT 101""", (after, status, status),
            ).fetchall()
            return {"reports": [dict(row) for row in rows[:100]],
                    "next": rows[99]["report_id"] if len(rows) > 100 else None}

    def report(self, report_id, *, approved_only=False):
        with self.store.db() as conn:
            conn.execute("BEGIN")
            row = self._required(conn, report_id=report_id)
            if approved_only and row["status"] != "approved":
                conflict("Approve the report before exporting it.")
            return self._view(conn, row, export=True)

    def decide(self, report_id, actor, data):
        action = data["decision"]
        with self.store.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = self._required(conn, report_id=report_id)
            self._require_version(row, data["version"])
            previous = self._event(conn, row, action)
            if previous:
                fields = ("remarks", "justification", "priority", "recommended_action")
                same = previous["actor_id"] == actor and all(previous[key] == data[key] for key in fields)
                if action == "publish":
                    summary = conn.execute("SELECT admin_summary FROM jobs WHERE id=?", (row["job_id"],)).fetchone()
                    same = same and summary[0] == data["summary_text"]
                if not same:
                    conflict("This decision has already been recorded.")
                return self._view(conn, row, export=True)
            if self._event(conn, row, "resolve"):
                conflict("The investigation is closed.")
            if action in REVIEW_ACTIONS:
                if row["status"] not in REVIEW_STATES:
                    conflict("Only a report pending review can receive this decision.")
                conn.execute(
                    "UPDATE investigation_report_versions SET status=? WHERE report_id=? AND version=?",
                    (REVIEW_ACTIONS[action], report_id, row["version"]),
                )
            elif row["status"] != "approved":
                conflict("Approve the investigation report before taking this action.")
            elif action == "publish":
                self.store.write_job_summary(conn, row["job_id"], actor, data["summary_text"], True)
            elif action == "resolve":
                work = self._work_order(conn, report_id)
                if (not work and not self._event(conn, row, "no_corrective_work") and conn.execute(
                        "SELECT 1 FROM complaints WHERE job_id=?", (row["job_id"],)).fetchone()):
                    conflict("Record the corrective-work decision before resolving a complaint.")
                if work and work["status"] != "completion_verified":
                    conflict("Verify corrective work completion before resolving this investigation.")
                referral = self._referral(conn, report_id)
                if referral and referral["status"] not in ("acknowledged", "action_pending"):
                    conflict("Record authority acknowledgement or pending action before resolving a referral.")
                if referral:
                    conn.execute("UPDATE government_referrals SET status='resolved' WHERE report_id=?", (report_id,))
                if work:
                    conn.execute(
                        "UPDATE investigation_work_orders SET status='resolved',updated=? WHERE report_id=?",
                        (int(time.time()), report_id),
                    )
                    audit(conn, row, actor, "work_resolved", data)
                conn.execute("UPDATE jobs SET status='closed' WHERE id=?", (row["job_id"],))
                self._touch_complaint(conn, row["job_id"])
            audit(conn, row, actor, action, data)
            if action == "request_testing":
                self._touch_complaint(conn, row["job_id"])
            return self._view(conn, self._required(conn, report_id=report_id), export=True)


    def _touch_complaint(self, conn, job_id):
        conn.execute(
            "UPDATE complaints SET updated=? WHERE job_id=?", (int(time.time()), job_id)
        )

    def _work_order(self, conn, report_id):
        row = conn.execute(
            """SELECT w.*,r.job_id,e.actor_id AS approved_by,e.created AS approved_at
               FROM investigation_work_orders w JOIN investigation_reports r ON r.id=w.report_id
               JOIN investigation_events e ON e.id=w.decision_id WHERE w.report_id=?""", (report_id,),
        ).fetchone()
        if row:
            work = dict(row)
            work["id"] = f"WRK-{work.pop('sequence'):06d}"
            work["tracking_number"] = work["complaint_id"]
            work["details"] = json.loads(work["details"])
            return work
        return None

    def corrective_work(self, report_id, actor, operation, data):
        with self.store.db() as conn:
            conn.execute("BEGIN" if operation == "get" else "BEGIN IMMEDIATE")
            row = self._required(conn, report_id=report_id)
            work = self._work_order(conn, report_id)
            if operation == "get":
                if not work:
                    raise HTTPException(404, "Corrective work order not found.")
                return work
            self._require_version(row, data["version"])
            if operation == "status":
                if not work:
                    raise HTTPException(404, "Corrective work order not found.")
                status = data["status"]
                event_type = "work_" + status
                previous = self._event(conn, row, event_type)
                if previous:
                    if (previous["actor_id"] == actor and previous["justification"] == data["justification"]
                            and previous["remarks"] == data["remarks"]):
                        return work
                    conflict("This work transition has already been recorded.")
                if WORK_NEXT.get(work["status"]) != status:
                    conflict("Invalid work order status transition.")
                completion = data["remarks"] if status == "completed" else work["completion_evidence"]
                verification = data["remarks"] if status == "completion_verified" else work["verification_details"]
                conn.execute(
                    """UPDATE investigation_work_orders SET status=?,completion_evidence=?,
                       verification_details=?,updated=? WHERE report_id=?""",
                    (status, completion, verification, int(time.time()), report_id),
                )
                audit(conn, row, actor, event_type, data)
            else:
                choice = data["decision"]
                event_type = "approve_corrective_work" if choice == "corrective_work_required" else "no_corrective_work"
                previous = self._event(conn, row, event_type)
                if previous:
                    if (previous["actor_id"] == actor and previous["justification"] == data["justification"]
                            and previous["remarks"] == data["remarks"]
                            and previous["priority"] == data["priority"]
                            and previous["recommended_action"] == data["recommended_action"]
                            and (not work or work["details"] == data["details"])):
                        return {"decision": dict(previous), "work_order": work}
                    conflict("A corrective-work decision has already been recorded.")
                if row["status"] != "approved" or self._event(conn, row, "resolve"):
                    conflict("Approve an active report before deciding on corrective work.")
                if work or self._event(conn, row, "no_corrective_work"):
                    conflict("A corrective-work decision has already been recorded.")
                complaint = conn.execute("SELECT id FROM complaints WHERE job_id=?", (row["job_id"],)).fetchone()
                if not complaint:
                    conflict("Corrective-work review requires an original linked complaint.")
                event_id = audit(conn, row, actor, event_type, data)
                if choice == "corrective_work_required":
                    conn.execute(
                        """INSERT INTO investigation_work_orders
                           (complaint_id,report_id,version,decision_id,status,details,updated)
                           VALUES (?,?,?,?,'awaiting_assignment',?,?)""",
                        (complaint["id"], report_id, row["version"], event_id,
                         json.dumps(data["details"]), int(time.time())),
                    )
            self._touch_complaint(conn, row["job_id"])
            work = self._work_order(conn, report_id)
            if operation == "status":
                return work
            return {"decision": dict(self._event(conn, row, event_type)), "work_order": work}

    def _referral(self, conn, report_id):
        row = conn.execute("SELECT * FROM government_referrals WHERE report_id=?", (report_id,)).fetchone()
        if row is None:
            return None
        return {**dict(row), "details": json.loads(row["details"])}

    def referral(self, report_id, actor, operation, data):
        with self.store.db() as conn:
            conn.execute("BEGIN" if operation == "get" else "BEGIN IMMEDIATE")
            row = self._required(conn, report_id=report_id)
            referral = self._referral(conn, report_id)
            if operation == "get":
                if not referral:
                    raise HTTPException(404, "Government referral not found.")
                return referral
            self._require_version(row, data["version"])
            if operation == "prepare":
                decision = self._event(conn, row, "recommend_intervention")
                if row["status"] != "approved" or not decision or self._event(conn, row, "resolve"):
                    conflict("An approved report and active intervention recommendation are required.")
                evidence = json.loads(row["evidence"])
                details = {
                    "job_id": row["job_id"], "location": evidence["location"], "authority": data["authority"],
                    "verified_recipient": data.get("verified_recipient"), "recipient_verification": data.get("recipient_verification"),
                    "evidence_summary": data["evidence_summary"], "decision": dict(decision),
                    "supporting_report": f"/api/v1/admin/reports/{report_id}/export", "limitation": LIMITATION,
                }
                if referral:
                    if referral["details"] == details:
                        return referral
                    conflict("A referral has already been prepared for this investigation.")
                conn.execute("INSERT INTO government_referrals VALUES (?,?,?,'prepared',?,?)",
                             (uuid4().hex, report_id, row["version"], json.dumps(details), int(time.time())))
                audit(conn, row, actor, "prepare_referral", dict(decision))
            else:
                if not referral:
                    raise HTTPException(404, "Government referral not found.")
                status = data["status"]
                previous = self._event(conn, row, status)
                if previous:
                    if previous["actor_id"] == actor and previous["justification"] == data["justification"] and previous["remarks"] == data["remarks"]:
                        return referral
                    conflict("This referral confirmation has already been recorded.")
                if status not in REFERRAL_NEXT.get(referral["status"], ()):
                    conflict("Invalid referral status transition.")
                conn.execute("UPDATE government_referrals SET status=? WHERE report_id=?", (status, report_id))
                audit(conn, row, actor, status, data)
            return self._referral(conn, report_id)


REFERRAL_PRIVATE_EVENTS = set(REFERRAL_NEXT) | {"prepare_referral"}
OPERATOR_FEEDBACK = {"approve", "return_for_revision", "request_testing"}
