"""Grounded explanations for genuine, server-computed screening results."""
import json
import re
from collections import Counter

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from .schema import LIMITATION
from .training import REPORTS

MODES = {"sample", "question", "disagreement", "batch", "lab_report", "investigation", "general"}
GREETING = re.compile(r"(hi|hello|hey|good morning|good afternoon|good evening)[!?.\s]*", re.I)
INVESTIGATION_QUESTION = re.compile(
    r"\b(investigation|screening results?|flagged|batch|csv|next steps?|what to do|administrator|"
    r"(?:my|our|these|saved) samples?|(?:prepare|draft|summarize) .*report|operator do next)\b", re.I
)
GENERAL_SECTIONS = {
    "capabilities": "I can explain JalRakshak, compare the four screening models, review saved samples or an "
                    "investigation, and help structure a briefing for administrative review.",
    "water_quality": "Water-quality screening checks measured properties such as pH, turbidity and conductivity. "
                     "The relevant measurements and laboratory tests depend on the source and concern. "
                     "Screening alone cannot establish drinking-water suitability.",
    "models": "Ridge Regression estimates pH from the other measured inputs. Random Forest predicts a dataset "
              "label. Isolation Forest flags statistically unusual measurements. K-Means groups similar "
              "measurement profiles. Each model answers a different question.",
}
TITLES = {
    "general": "JalRakshak assistant", "sample": "Sample explanation", "question": "Answer from screening evidence",
    "disagreement": "Classification and anomaly signals", "batch": "Batch screening summary",
    "lab_report": "Laboratory follow-up screening report", "investigation": "Investigation screening summary",
}
DEFAULT_SECTIONS = {
    "general": ["capabilities"],
    "sample": ["review", "classification", "anomaly", "disagreement", "regression", "profile", "performance", "followup"],
    "question": [],
    "disagreement": ["disagreement", "classification", "anomaly", "performance"],
    "batch": ["batch", "disagreement", "regression", "profile", "performance", "followup"],
    "investigation": ["batch", "disagreement", "regression", "profile", "performance", "followup"],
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
    try:
        model = report("anomaly")
        result["anomaly"] = {key: model[key] for key in ("test_n", "test_flagged", "evaluation_limit")}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return result


def validation_error(field, message):
    return HTTPException(422, [{"field": field, "message": message}])


def request_parts(data):
    if not isinstance(data, dict) or set(data) - {"mode", "sample", "samples", "sample_id", "question", "use_gemini"}:
        raise validation_error("body", "Expected an analyst request object using the documented fields.")
    mode = data.get("mode")
    if not isinstance(mode, str) or mode not in MODES:
        raise validation_error("mode", "Choose general, sample, question, disagreement, batch, lab_report or investigation.")
    use_gemini = data.get("use_gemini", True)
    if type(use_gemini) is not bool:
        raise validation_error("use_gemini", "Expected true or false.")
    question = data.get("question", "")
    if not isinstance(question, str) or len(question) > 500 or (mode == "question" and not question.strip()):
        raise validation_error("question", "Use a question of 1–500 characters in question mode.")
    sample_id = data.get("sample_id")
    if "sample_id" in data:
        if (not isinstance(sample_id, str) or not 1 <= len(sample_id) <= 128 or not sample_id.isprintable()
                or mode not in {"question", "sample", "disagreement", "lab_report"}
                or "sample" in data or "samples" in data):
            raise validation_error("sample_id", "Choose one saved sample ID without sending measurements.")
        samples = []
    elif mode in ("investigation", "general"):
        if "sample" in data or "samples" in data:
            raise validation_error("samples", "This mode does not take measurements.")
        samples = []
    elif mode == "batch":
        samples = data.get("samples")
        if "sample" in data or not isinstance(samples, list) or not 1 <= len(samples) <= 100:
            raise validation_error("samples", "Provide one to one hundred samples for a batch analysis.")
    elif mode == "question" and "sample" not in data and "samples" not in data:
        samples = []
    else:
        if "samples" in data or not isinstance(data.get("sample"), dict):
            raise validation_error("sample", "Provide a sample object or a saved sample ID.")
        samples = [data["sample"]]
    return mode, samples, sample_id, question.strip(), use_gemini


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
        **({"measurement_provenance": result["measurement_evidence"]["message"] + " " + " ".join(
            f"{field} estimated at {entry['value']:.4g} {UNITS[field]}, with a nominal "
            f"{entry['nominal_coverage']:.0%} interval of {entry['lower']:.4g} to {entry['upper']:.4g}."
            for field, entry in result["measurement_evidence"]["estimated"].items()
        )} if result.get("measurement_evidence", {}).get("message") else {}),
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
    estimates = [result["regression"]["estimate"] for _, result in results if result["regression"]["status"] == "ok"]
    return {
        "regression": (f"Ridge produced a pH estimate for {len(estimates)} samples. "
                       f"The estimates ranged from {min(estimates):.3f} to {max(estimates):.3f}."
                       if estimates else "No Ridge pH estimates were available."),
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
    if model := metrics.get("anomaly"):
        parts.append(f"Isolation Forest flagged {model['test_flagged']} of {model['test_n']} holdout rows. "
                     + model["evaluation_limit"])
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
        store = getattr(request.state, "store", None)
        active_job = getattr(request.state, "job", None)
        job = active_job["id"] if active_job else None
        try:
            payload = json.loads(body)
            mode, samples, sample_id, question, use_gemini = request_parts(payload)
        except (ValueError, UnicodeError, HTTPException) as exc:
            if store and not job:
                raise HTTPException(403, "Job unavailable or you are not assigned.") from None
            if isinstance(exc, HTTPException):
                raise
            raise validation_error("body", "Expected valid JSON.") from None
        allow_unscoped = getattr(request.state, "allow_unscoped_analyst", None)
        if allow_unscoped and not allow_unscoped(request.state.identity["id"]):
            raise HTTPException(429, "Analyst request limit reached. Try again shortly.")
        greeting = mode in ("question", "general") and bool(GREETING.fullmatch(question))
        implicit_context = mode == "question" and not samples and sample_id is None
        investigation = mode == "investigation" or (
            implicit_context and not greeting and bool(INVESTIGATION_QUESTION.search(question))
        )
        general = mode == "general" or (implicit_context and not investigation)
        context = None
        results = []
        if investigation:
            if store and job:
                results, context = await run_in_threadpool(store.analyst_context, job)
        elif not greeting and sample_id is not None:
            if not store or not job:
                raise HTTPException(409, "Select an assigned investigation to look up a saved sample.")
            saved = await run_in_threadpool(store.sample_for_analyst, job, sample_id)
            if saved is None:
                raise HTTPException(404, "Sample ID was not found in the active investigation.")
            results = [saved]
        elif not (greeting or general):
            if store and not job:
                raise HTTPException(403, "An assigned job is required for sample analysis.")
            results = await run_in_threadpool(score_samples, samples, app.state.models, validate, screen, store, job)
        if store and job and results and use_gemini and context is None:
            _, context = await run_in_threadpool(store.analyst_context, job, False)
        metrics = app.state.analyst_metrics
        if greeting:
            sections = {"greeting": "Hi! I can explain screening measurements, model disagreements, "
                        "and when laboratory follow-up may be appropriate. Ask about a sample or your investigation."}
        elif general:
            sections = dict(GENERAL_SECTIONS)
        elif investigation and not results:
            sections = {"no_screened_samples": (
                "This investigation has no saved screening results yet. Screen new measurements or upload a CSV to begin."
                if job else "Select an assigned investigation to analyse its saved screening results."
            )}
        elif investigation or mode == "batch":
            sections = batch_sections(results)
            sections["models"] = GENERAL_SECTIONS["models"]
            flagged = [result for _, result in results if result["summary"]["priority"] == "review_for_followup"]
            sections["flagged"] = (
                f"{len(flagged)} screenings have a model flag. "
                + " ".join(result["summary"]["action"] for result in flagged[:1])
                if flagged else "No screened sample had a model flag in this set. The screening limitation still applies."
            )
            sections["admin_review"] = (
                "Include sample identifiers, measurements, model disagreements, and operator observations in the report. "
                "Document any confirmatory laboratory findings and route the evidence to the administrator. "
                "Administrative intervention requires human review of verified evidence and local circumstances."
            )
            if context and context["job_sample_count"] > len(results):
                sections["batch"] = f"Latest {len(results)} of {context['job_sample_count']} saved samples. " + sections["batch"]
        else:
            sections = sample_sections(*results[0])
        if not greeting:
            sections["performance"] = performance_section(metrics)
        followup_needed = any(result["summary"]["priority"] != "no_model_flag" for _, result in results)
        if not greeting:
            sections["followup"] = (
                ("Laboratory verification is appropriate for the flagged or incomplete screening evidence. "
                 if followup_needed else "Use laboratory testing to verify a reported concern or assess drinking-water suitability. ")
                + "Check the sample identity, collection notes, and measurement units before booking follow-up. "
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
                "investigation_context": context,
            }
            selected, reason = await app.state.analyst.choose(evidence, sections, question, mode)
            if selected == [] and (general or greeting or investigation):
                selected, reason = None, "gemini_no_relevant_sections"
        defaults = DEFAULT_SECTIONS["investigation" if investigation else mode]
        if greeting:
            selected_keys = ["greeting"]
        elif investigation and not results:
            selected_keys = ["no_screened_samples"]
        elif investigation:
            defaults = [*defaults, "flagged", "models", "admin_review"]
            selected_keys = list(dict.fromkeys([*(selected or []), *defaults]))
        elif general:
            terms = set(re.findall(r"[\w-]+", question.lower()))
            relevant = ["models", "performance"] if terms & {"models", "model", "ml", "ridge", "forest", "k-means"} else (
                ["water_quality"] if terms & {"water", "quality", "ph", "turbidity", "safe"} else ["capabilities"]
            )
            selected_keys = list(dict.fromkeys([*(selected or []), *relevant]))
        elif mode == "question":
            terms = set(re.findall(r"[\w-]+", question.lower()))
            selected_keys = selected if selected is not None else [
                key for key, words in QUESTION_TERMS.items() if key in sections and terms.intersection(words)
            ]
        else:
            selected_keys = list(dict.fromkeys([*(selected or []), *defaults]))
        if "measurement_provenance" in sections and "measurement_provenance" not in selected_keys:
            selected_keys = [*selected_keys, "measurement_provenance"]
        output = [{"id": key, "text": sections[key]} for key in selected_keys]
        response = {
            "schema_version": "1", "mode": mode, "title": TITLES[mode],
            "source": "gemini" if selected is not None else "deterministic",
            "model": app.state.analyst.model if selected is not None else None,
            "fallback_reason": reason, "sample_ids": [result["sample_id"] for _, result in results],
            "sections": output or [{"id": "insufficient_evidence", "text": UNKNOWN}],
            "limitation": LIMITATION,
        }
        if store and job and results:
            key = app.state.analyst.key
            safe_question = question.replace(key, "[redacted]") if key else question
            await run_in_threadpool(store.save_analyst, job, request.state.identity["id"], safe_question, response)
        return response
