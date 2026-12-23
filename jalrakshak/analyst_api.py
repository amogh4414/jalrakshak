"""Grounded explanations for genuine, server-computed screening results."""
import json
import re
from collections import Counter

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from .schema import LIMITATION
from .training import REPORTS

MODES = {"sample", "question", "disagreement", "batch", "lab_report"}
TITLES = {
    "sample": "Sample explanation", "question": "Answer from screening evidence",
    "disagreement": "Classification and anomaly signals", "batch": "Batch screening summary",
    "lab_report": "Laboratory follow-up screening report",
}
DEFAULT_SECTIONS = {
    "sample": ["review", "classification", "anomaly", "regression", "profile", "performance"],
    "question": [],
    "disagreement": ["disagreement", "classification", "anomaly", "performance"],
    "batch": ["batch", "performance", "followup"],
    "lab_report": ["review", "measurements", "classification", "anomaly", "disagreement",
                   "regression", "profile", "performance", "followup"],
}
QUESTION_TERMS = {
    "regression": ("ph", "regression", "estimate", "residual", "ridge"),
    "anomaly": ("anomaly", "unusual", "rare", "deviation", "deviate", "outlier", "isolation", "rarity"),
    "classification": ("label", "classifier", "classification", "score", "potability", "threshold", "cutoff"),
    "profile": ("cluster", "profile", "centroid", "similarity"),
    "disagreement": ("disagree", "disagreement", "mismatch", "different", "contradict"),
    "performance": ("precision", "recall", "accuracy", "performance", "silhouette", "reliable", "confident", "f1", "mae"),
    "measurements": ("measurements", "measure", "units", "inputs", "missing", "sulfate", "turbidity",
                     "hardness", "conductivity", "chloramines", "solids", "carbon", "trihalomethanes"),
    "followup": ("lab", "laboratory", "retest", "follow-up", "safety", "safe", "drink", "contamination", "cause", "pathogen"),
    "review": ("summary", "review", "meaning", "overall", "result"),
}
UNKNOWN = (
    "The supplied screening evidence cannot establish that answer. Ask about measured inputs, the pH estimate, "
    "dataset-label score, anomaly, cluster profile, or the case for laboratory follow-up."
)
UNITS = {
    "ph": "pH", "Hardness": "mg/L", "Solids": "source ppm", "Chloramines": "source scale",
    "Sulfate": "mg/L", "Conductivity": "µS/cm", "Organic_carbon": "source scale",
    "Trihalomethanes": "source scale", "Turbidity": "NTU",
}


def read_evaluation():
    """Read published offline metrics once. Missing metrics never block inference."""
    def report(name):
        return json.loads((REPORTS / f"{name}.json").read_text(encoding="utf-8"))

    result = {}
    try:
        model = report("classification")
        result["classification"] = {key: model["test"][model["selected"]]["per_class"]["0"][key]
                                    for key in ("precision", "recall", "f1-score")}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        model = report("regression")
        result["regression"] = {key: model["test"][model["selected"]][key] for key in ("mae", "r2")}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        result["cluster"] = report("cluster")["test"]["silhouette"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return result


def validation_error(field, message):
    return HTTPException(422, [{"field": field, "message": message}])


def request_parts(data):
    if not isinstance(data, dict) or set(data) - {"mode", "sample", "samples", "question", "use_gemini"}:
        raise validation_error("body", "Expected an analyst request object using the documented fields.")
    mode = data.get("mode")
    if not isinstance(mode, str) or mode not in MODES:
        raise validation_error("mode", "Choose sample, question, disagreement, batch or lab_report.")
    use_gemini = data.get("use_gemini", True)
    if type(use_gemini) is not bool:
        raise validation_error("use_gemini", "Expected true or false.")
    question = data.get("question", "")
    if not isinstance(question, str) or len(question) > 500 or (mode == "question" and not question.strip()):
        raise validation_error("question", "Use a question of 1–500 characters in question mode.")
    if mode == "batch":
        samples = data.get("samples")
        if "sample" in data or not isinstance(samples, list) or not 1 <= len(samples) <= 100:
            raise validation_error("samples", "Provide one to one hundred samples for a batch analysis.")
    else:
        if "samples" in data or not isinstance(data.get("sample"), dict):
            raise validation_error("sample", "Provide one canonical sample object.")
        samples = [data["sample"]]
    return mode, samples, question.strip(), use_gemini


def score_samples(samples, models, validate, screen, store=None, job=None):
    results = []
    for index, payload in enumerate(samples):
        try:
            sample, missing = validate(payload)
        except HTTPException as exc:
            if len(samples) == 1:
                raise
            raise HTTPException(422, [{**error, "field": f"samples[{index}].{error['field']}"}
                                      for error in exc.detail]) from None
        sample_id = payload.get("sample_id")
        if sample_id is not None and (len(sample_id) > 128 or not sample_id.isprintable()):
            raise validation_error("sample_id", "Use a printable sample ID of at most 128 characters.")
        results.append((sample, sample_id) if store else (sample, screen(models, sample_id, sample, missing)))
    if store:
        saved = store.saved_samples(job, results)
        if saved is None:
            raise HTTPException(409, "Screen these measurements in the active job before asking the Analyst.")
        return saved
    return results


def sample_sections(sample, result):
    regression, classifier, anomaly, cluster = (result[key] for key in ("regression", "classification", "anomaly", "cluster"))
    comparable = classifier["status"] == anomaly["status"] == "ok"
    if comparable:
        first = classifier["dataset_label"] == 0
        second = anomaly["flag"]
        relation = ("Both components flagged this sample." if first and second else
                    "Neither component flagged this sample." if not first and not second else
                    "Only the classifier flagged this sample." if first else "Only the anomaly detector flagged this sample.")
        disagreement = relation + " The classifier compares the sample with dataset labels. Isolation Forest assesses statistical rarity."
    else:
        disagreement = "A disagreement assessment requires both the classifier and the anomaly detector."
    measurements = "; ".join(
        f"{key}: {value:g} {UNITS[key]}" if value is not None else f"{key}: missing" for key, value in sample.items())
    summary = result["summary"]
    return {
        "review": " ".join([summary["action"], *summary["data_quality_flags"]]),
        "measurements": measurements + ".",
        "classification": (
            f"Predicted dataset label {classifier['dataset_label']}. The class-0 score was "
            f"{classifier['score']:.4f} against the model cutoff of {classifier['threshold']:.4f}. "
            "This is a dataset-label score, not a health-risk probability."
        ) if classifier["status"] == "ok" else "The classifier was unavailable.",
        "anomaly": (
            f"The sample was {'flagged as unusual' if anomaly['flag'] else 'below the anomaly flag cutoff'} "
            f"with rarity score {anomaly['score']:.4f} and cutoff {anomaly['cutoff']:.4f}."
            + (" Training-median comparisons: " + "; ".join(
                f"{item['feature']} {item['observed']:g} versus {item['training_median']:g} {UNITS[item['feature']]}"
                for item in anomaly["deviations"]) + "." if anomaly.get("deviations") else "")
        ) if anomaly["status"] == "ok" else "The anomaly detector was unavailable.",
        "disagreement": disagreement,
        "regression": (
            f"The model estimated pH at {regression['estimate']:.3f}. "
            + (f"Measured pH was {regression['observed']:g}." if regression["observed"] is not None else
               "A measured pH was not supplied.")
        ) if regression["status"] == "ok" else "The pH model was unavailable.",
        "profile": (
            f"The assigned descriptive profile was {cluster['label']}. Training profile medians: "
            + "; ".join(f"{item['feature']} {item['median']:g} {UNITS[item['feature']]}" for item in cluster["comparisons"])
            + "."
        ) if cluster["status"] == "ok" else "The descriptive profile was unavailable.",
    }


def batch_sections(results):
    priorities = Counter(result["summary"]["priority"] for _, result in results)
    pairs = [(result["classification"]["dataset_label"] == 0, result["anomaly"]["flag"]) for _, result in results
             if result["classification"]["status"] == result["anomaly"]["status"] == "ok"]
    profiles = Counter(result["cluster"]["label"] for _, result in results if result["cluster"]["status"] == "ok")
    return {
        "batch": (
            f"Screened {len(results)} samples. {priorities['verify_measurements']} need measurement verification, "
            f"{priorities['review_for_followup']} have a model flag for follow-up review, "
            f"and {priorities['no_model_flag']} have no model flag."
        ),
        "disagreement": f"The two components flagged differently for {sum(first != second for first, second in pairs)} "
                        f"of {len(pairs)} samples with both results available.",
        "profile": "Descriptive profile counts: " + ", ".join(f"{label}: {count}" for label, count in profiles.items()) + "."
                   if profiles else "No descriptive profiles were available.",
    }


def performance_section(metrics):
    parts = []
    if model := metrics.get("classification"):
        parts.append(f"In the project holdout, class-0 precision was {model['precision']:.1%} "
                     f"and recall was {model['recall']:.1%}.")
    if model := metrics.get("regression"):
        parts.append(f"Holdout pH MAE was {model['mae']:.3f} pH units and R² was {model['r2']:.3f}.")
    if metrics.get("cluster") is not None:
        parts.append(f"Holdout cluster silhouette was {metrics['cluster']:.3f}; profile separation was weak.")
    return " ".join(parts) if parts else "Holdout metrics were unavailable."


def attach_analyst(app, validate, screen):
    @app.post("/api/v1/analyst")
    async def analyze_analyst(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 64 * 1024:
                raise HTTPException(413, "Maximum analyst request size is 64 KiB.")
            body.extend(chunk)
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeError):
            raise validation_error("body", "Expected valid JSON.") from None
        mode, samples, question, use_gemini = request_parts(payload)
        store = getattr(request.state, "store", None)
        job = request.state.job["id"] if store else None
        results = await run_in_threadpool(score_samples, samples, app.state.models, validate, screen, store, job)
        metrics = app.state.analyst_metrics
        sections = batch_sections(results) if mode == "batch" else sample_sections(*results[0])
        sections["performance"] = performance_section(metrics)
        sections["followup"] = (
            "Check the sample identity, collection notes, and measurement units before booking follow-up. "
            "Share the measured values and model flags with the responsible laboratory. Use its appropriate "
            "confirmatory testing procedure. These measurements do not establish a contamination cause or drinking-water safety."
        )
        selected, reason = None, "gemini_disabled_for_request"
        if use_gemini:
            # Batch counts and sections cover all rows. Limit outbound examples and omit sample identifiers.
            evidence = {
                "samples": [{"measurements": values, "screening": {key: value for key, value in result.items()
                             if key != "sample_id"}} for values, result in results[:5]],
                "sample_count": len(results),
                "evaluation": metrics, "limitation": LIMITATION,
            }
            selected, reason = await app.state.analyst.choose(evidence, sections, question, mode)
        defaults = DEFAULT_SECTIONS[mode]
        if mode == "question":
            if selected is None:
                terms = set(re.findall(r"[\w-]+", question.lower()))
                selected_keys = [key for key, words in QUESTION_TERMS.items() if terms.intersection(words)]
            else:
                selected_keys = selected
        else:
            selected_keys = list(dict.fromkeys([*(selected or []), *defaults]))
        output = [{"id": key, "text": sections[key]} for key in selected_keys]
        response = {
            "schema_version": "1", "mode": mode, "title": TITLES[mode],
            "source": "gemini" if selected is not None else "deterministic",
            "model": app.state.analyst.model if selected is not None else None,
            "fallback_reason": reason, "sample_ids": [result["sample_id"] for _, result in results],
            "sections": output or [{"id": "insufficient_evidence", "text": UNKNOWN}],
            "limitation": LIMITATION,
        }
        if store:
            key = app.state.analyst.key
            safe_question = question.replace(key, "[redacted]") if key else question
            await run_in_threadpool(store.save_analyst, job, request.state.identity["id"], safe_question, response)
        return response
