"""Local screening API. Loads only trusted, locally generated artifacts."""
import csv
import io
import json
import logging
import math
from contextlib import asynccontextmanager
from typing import Literal

import joblib
import numpy as np
import pandas as pd
import sklearn
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .analyst_api import attach_analyst, read_evaluation
from .gemini_analyst import GeminiAnalyst
from .missing_measurements import load_estimators, measurement_evidence
from .regional_profile import load_regional, regional_profile
from .schema import FEATURES, LIMITATION, NULLABLE, PH_FEATURES
from .training import ARTIFACTS, ROOT

LOG = logging.getLogger(__name__)
RESULT_FIELDS = {
    "regression": ("target", "unit", "estimate", "observed", "residual"),
    "classification": ("dataset_label", "score", "threshold"),
    "anomaly": ("score", "cutoff", "flag", "deviations"),
    "cluster": ("id", "label", "comparisons"),
}


def load_models(directory):
    models = {}
    for name in RESULT_FIELDS:
        try:
            meta = json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))
            features = PH_FEATURES if name == "regression" else FEATURES
            if (meta["component"] != name or meta["version"] != "1"
                    or meta["sklearn_version"] != sklearn.__version__ or tuple(meta["features"]) != features):
                raise ValueError("Artifact manifest is incompatible")
            model = joblib.load(directory / f"{name}.joblib")
            if tuple(model.feature_names_in_) != features:
                raise ValueError("Model feature schema is incompatible")
            # A fixed accumulation order preserves exact single-sample/CSV score parity.
            if "model__n_jobs" in model.get_params():
                model.set_params(model__n_jobs=1)
            models[name] = (model, meta)
        except Exception:
            LOG.warning("Could not load screening component %s", name, exc_info=True)
    if len({meta["split_id"] for _, meta in models.values()}) > 1:
        LOG.error("Artifacts reference different data splits; regenerate the complete bundle")
        return {}
    return models


def validate(payload, allow_unavailable=False):
    if not isinstance(payload, dict):
        raise HTTPException(422, [{"field": "body", "message": "Expected a JSON object."}])
    errors = [{"field": key, "message": "Unknown field."}
              for key in sorted(payload.keys() - set(FEATURES) - {"sample_id"})]
    if payload.get("sample_id") is not None and not isinstance(payload["sample_id"], str):
        errors.append({"field": "sample_id", "message": "Expected a string or null."})
    sample = {field: payload.get(field) for field in FEATURES}
    missing = [field for field, value in sample.items() if value is None]
    for field, value in sample.items():
        if value is None:
            if not allow_unavailable and (field not in NULLABLE or len(missing) > 1):
                errors.append({"field": field, "message": "Provide this measurement. At most one supported field may be blank."})
            continue
        try:
            valid = type(value) in (float, int) and math.isfinite(value) and value >= 0
        except OverflowError:
            valid = False
        if not valid or (field == "ph" and value > 14):
            message = "Enter a finite pH between 0 and 14." if field == "ph" else "Enter a finite nonnegative number."
            errors.append({"field": field, "message": message})
    if errors:
        raise HTTPException(422, errors)
    return sample, missing


def regress(model, meta, frame, sample):
    estimate = float(model.predict(frame)[0])
    observed = sample["ph"]
    return {"target": "ph", "unit": "pH", "estimate": estimate, "observed": observed,
            "residual": observed - estimate if observed is not None else None}


def classify(model, meta, frame, sample):
    score = float(model.predict_proba(frame)[0, list(model.classes_).index(0)])
    return {"dataset_label": 0 if score >= meta["threshold"] else 1,
            "score": score, "threshold": meta["threshold"]}


def detect(model, meta, frame, sample):
    score = float(-model.score_samples(frame)[0])
    flag = score >= meta["cutoff"]
    deviations = []
    if flag:
        for feature, reference in meta.get("deviation_reference", {}).items():
            observed = sample[feature]
            iqr = reference["q3"] - reference["q1"]
            if observed is None or iqr <= 0:
                continue
            offset = (observed - reference["median"]) / iqr
            if math.isfinite(offset):
                deviations.append({"feature": feature, "observed": observed,
                                   "training_median": reference["median"], "training_q1": reference["q1"],
                                   "training_q3": reference["q3"], "offset_in_iqrs": offset})
        deviations.sort(key=lambda item: abs(item["offset_in_iqrs"]), reverse=True)
    return {"score": score, "cutoff": meta["cutoff"], "flag": flag, "deviations": deviations[:3]}


def profile(model, meta, frame, sample):
    cluster = int(model.predict(frame)[0])
    info = meta["profiles"][str(cluster)]
    return {"id": cluster, "label": info["label"], "comparisons": [
        {"feature": key, "observed": sample[key], "median": info["medians"][key],
         "reference_median": meta["reference_medians"][key]} for key in info["salient_features"]
    ]}


PREDICTORS = {"regression": regress, "classification": classify, "anomaly": detect, "cluster": profile}


def screen(models, sample_id, sample, missing, estimation=None):
    evidence = measurement_evidence(sample, missing, *estimation) if estimation is not None else None
    if evidence and evidence["status"] == "insufficient":
        message = evidence["message"]
        return {
            "sample_id": sample_id, "schema_version": "1", "status": "partial",
            **{name: {**dict.fromkeys(fields), "status": "unavailable", "reason": message,
                      "artifact_version": None} for name, fields in RESULT_FIELDS.items()},
            "measurement_evidence": evidence,
            "summary": {"action": message, "priority": "verify_measurements", "reasons": [],
                        "data_quality_flags": ["Unavailable: " + ", ".join(missing)], "limitation": LIMITATION},
        }
    model_sample = {**sample, **{name: detail["value"] for name, detail in evidence["estimated"].items()}} if evidence else sample
    results, flags, reasons = {}, [], []
    outside = set()
    for name, fields in RESULT_FIELDS.items():
        result = dict.fromkeys(fields)
        status, reason, version = "unavailable", "Model artifact is unavailable.", None
        if name in models:
            model, meta = models[name]
            columns = meta["features"]
            version = meta["version"]
            for key, (lower, upper) in meta["training_ranges"].items():
                if sample[key] is not None and not lower <= sample[key] <= upper:
                    outside.add(key)
            frame = pd.DataFrame([[np.nan if model_sample[key] is None else model_sample[key] for key in columns]],
                                 columns=columns, dtype=float)
            try:
                result.update(PREDICTORS[name](model, meta, frame, sample))
                status, reason = "ok", None
            except (ValueError, OverflowError, FloatingPointError):
                LOG.warning("Screening component %s could not process a sample", name, exc_info=True)
                reason = "Model could not process these measurements."
        results[name] = {**result, "status": status, "reason": reason, "artifact_version": version}

    for key in missing:
        flags.append(f"{key} is estimated; verify this value by laboratory testing." if evidence else
                     f"{key} is missing; models that use it apply their training median.")
    for key in sorted(outside):
        flags.append(f"{key} is outside the observed training range. Verify its value and units.")
    classification_flag = results["classification"]["dataset_label"] == 0
    anomaly_flag = results["anomaly"]["flag"] is True
    if classification_flag:
        reasons.append("Classifier reached its review threshold for dataset label 0.")
    if anomaly_flag:
        reasons.append("Detector flagged a measurement pattern unusual for the training data.")
    if results["classification"]["status"] == results["anomaly"]["status"] == "ok" and classification_flag != anomaly_flag:
        reasons.append("The models assess different signals: dataset-label association and statistical rarity.")
    if models.get("regression") and not models["regression"][1]["validation_beats_median"]:
        reasons.append("The pH model did not improve on the validation median baseline.")
    if results["regression"]["status"] == "ok":
        validation_r2 = models["regression"][1]["validation_r2"]
        reasons.append(f"pH estimate evidence: validation R² {validation_r2:.3f}. Use a measurement for decisions.")
    if results["cluster"]["status"] == "ok":
        silhouette = models["cluster"][1]["validation_silhouette"]
        reasons.append(f"Water profile evidence: validation silhouette {silhouette:.3f}. Profile membership is descriptive.")
    ready = sum(result["status"] == "ok" for result in results.values())
    if not ready:
        raise HTTPException(503, "No screening component could return a result.")
    if ready < len(results):
        flags.append("Some analytical components are unavailable.")
    if flags:
        priority = "verify_measurements"
        action = "Verify measurements and review available signals."
    elif classification_flag or anomaly_flag:
        priority = "review_for_followup"
        action = "Review flagged signals for possible laboratory follow-up."
    else:
        priority = "no_model_flag"
        action = "No model flag in this screen."
    screening_status = "complete" if ready == len(results) and not (evidence and missing) else "partial"
    return {"sample_id": sample_id, "schema_version": "1", "status": screening_status,
            **results, **({"measurement_evidence": evidence} if evidence else {}), "summary": {"action": action, "priority": priority, "reasons": reasons,
                                   "data_quality_flags": flags, "limitation": LIMITATION}}


def screen_with_context(models, sample_id, sample, missing, estimation, region, regional_model):
    result = screen(models, sample_id, sample, missing, estimation)
    if region == "karnataka":
        result["groundwater_profile"] = regional_profile(regional_model, sample)
    return result


def screen_csv(models, body, estimation=None, region=None, regional_model=None):
    if not models:
        raise HTTPException(503, "No screening component is available.")
    try:
        reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
        headers = reader.fieldnames or []
        required = set(FEATURES) - NULLABLE if estimation is None else set()
        allowed = {*FEATURES, "sample_id"}
        if (len(headers) != len(set(headers)) or set(headers) - allowed or required - set(headers)
                or not set(headers).intersection(FEATURES)):
            raise HTTPException(422, [{"field": "csv", "message": "Use unique canonical measurement headers and optional sample_id."}])
        rows = list(reader)
    except (UnicodeError, csv.Error):
        raise HTTPException(422, [{"field": "csv", "message": "Expected a valid UTF-8 CSV."}]) from None
    if not 1 <= len(rows) <= 100:
        raise HTTPException(422, [{"field": "csv", "message": "Supply 1–100 sample records."}])
    results = []
    for record, row in enumerate(rows, start=1):
        sample_id = row.pop("sample_id", None) or None
        fields = {}
        for key, value in row.items():
            if key is None or value is None:
                fields["csv_column_count"] = "Record width differs from header"
                continue
            value = value.strip()
            try:
                fields[key] = float(value) if value else None
            except ValueError:
                fields[key] = value
        try:
            sample, missing = validate(fields, estimation is not None)
            result = screen_with_context(models, sample_id, sample, missing, estimation, region, regional_model)
            results.append({"record": record, "sample_id": sample_id, "measurements": sample,
                            "result": result, "errors": []})
        except HTTPException as error:
            detail = error.detail if isinstance(error.detail, list) else [{"field": "sample", "message": error.detail}]
            results.append({"record": record, "sample_id": sample_id, "measurements": None,
                            "result": None, "errors": detail})
    return {"schema_version": "1", "rows": results, "limitation": LIMITATION}


def create_app(artifact_dir=ARTIFACTS, workspace=None):
    @asynccontextmanager
    async def lifespan(app):
        if workspace is not None:
            await run_in_threadpool(workspace.store.initialize)
        app.state.models = load_models(artifact_dir)
        app.state.regional_model = load_regional(artifact_dir)
        split_ids = {meta["split_id"] for _, meta in app.state.models.values()}
        app.state.measurement_estimators = load_estimators(artifact_dir / "missing-estimation", split_ids)
        if workspace is not None and hasattr(workspace, "seed_demo_job"):
            await run_in_threadpool(workspace.seed_demo_job, app.state.models)
        app.state.analyst_metrics = read_evaluation()
        app.state.analyst = GeminiAnalyst()
        try:
            yield
        finally:
            await app.state.analyst.close()

    app = FastAPI(title="JalRakshak", version="1", description=LIMITATION, lifespan=lifespan,
                  **({"docs_url": None, "redoc_url": None, "openapi_url": None} if workspace else {}))
    if workspace:
        workspace.install(app)

    @app.get("/health")
    def health(request: Request):
        models = request.app.state.models
        components = {name: name in models for name in RESULT_FIELDS}
        state = "ready" if all(components.values()) else "partial" if models else "unavailable"
        return {"status": state, "components": components, "limitation": LIMITATION}

    @app.post("/api/v1/screen")
    async def analyze(request: Request, missing_policy: Literal["legacy", "validated"] = "legacy",
                      groundwater_profile: Literal["karnataka"] | None = None):
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > 4096:
                raise HTTPException(413, "Maximum sample request size is 4 KiB.")
            content.extend(chunk)
        try:
            payload = json.loads(content)
        except (ValueError, UnicodeError):
            raise HTTPException(422, [{"field": "body", "message": "Expected valid JSON."}]) from None
        estimation = request.app.state.measurement_estimators if missing_policy == "validated" else None
        sample, missing = validate(payload, estimation is not None)
        result = await run_in_threadpool(screen_with_context, request.app.state.models, payload.get("sample_id"),
                                         sample, missing, estimation, groundwater_profile, request.app.state.regional_model)
        if workspace:
            await run_in_threadpool(workspace.store.save_samples, request.state.job["id"],
                                    request.state.identity["id"], [(sample, result)])
        return result

    @app.post("/api/v1/screen-csv/upload", openapi_extra={"requestBody": {
        "required": True, "content": {"multipart/form-data": {"schema": {
            "type": "object", "required": ["file"],
            "properties": {"file": {"type": "string", "format": "binary"}},
        }}}}},
    )
    @app.post("/api/v1/screen-csv")
    async def analyze_csv(request: Request, missing_policy: Literal["legacy", "validated"] = "legacy",
                          groundwater_profile: Literal["karnataka"] | None = None):
        multipart = request.url.path.rstrip("/").endswith("/upload")
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        expected = "multipart/form-data" if multipart else "text/csv"
        if media_type != expected:
            raise HTTPException(415, f"Expected Content-Type: {expected}.")
        content = bytearray()
        limit = 256 * 1024 + (8192 if multipart else 0)
        async for chunk in request.stream():
            if len(content) + len(chunk) > limit:
                raise HTTPException(413, "Maximum CSV file size is 256 KiB.")
            content.extend(chunk)
        if multipart:
            async def buffered():
                yield bytes(content)
            try:
                form = await MultiPartParser(request.headers, buffered(), max_files=1, max_fields=0).parse()
            except (MultiPartException, MultipartParseError):
                raise HTTPException(422, "Expected one multipart file part named file.") from None
            try:
                file = form.get("file")
                if not isinstance(file, UploadFile):
                    raise HTTPException(422, "Expected one multipart file part named file.")
                content = await file.read(256 * 1024 + 1)
                if len(content) > 256 * 1024:
                    raise HTTPException(413, "Maximum CSV file size is 256 KiB.")
            finally:
                await form.close()
        estimation = request.app.state.measurement_estimators if missing_policy == "validated" else None
        result = await run_in_threadpool(screen_csv, request.app.state.models, bytes(content), estimation,
                                         groundwater_profile, request.app.state.regional_model)
        if workspace:
            pairs = [(row["measurements"], row["result"]) for row in result["rows"] if row["result"] is not None]
            await run_in_threadpool(workspace.store.save_samples, request.state.job["id"],
                                    request.state.identity["id"], pairs)
        return result

    attach_analyst(app, validate, screen)
    app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True, check_dir=False), name="frontend")
    return app


app = create_app()
