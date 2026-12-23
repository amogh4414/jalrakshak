"""Evaluate dataset-label classification and an independent anomaly detector."""
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, balanced_accuracy_score, classification_report, confusion_matrix, roc_auc_score,
)

from .schema import FEATURES
from .training import REPORTS, SEED, load_partitions, pipeline, save_comparators, save_component

REVIEW_BUDGET = 0.40
ANOMALY_BUDGET = 0.10


def class_zero_scores(model, features):
    return model.predict_proba(features)[:, list(model.classes_).index(0)]


def metrics(actual, scores, threshold):
    predicted = np.where(scores >= threshold, 0, 1)
    return {
        "n": len(actual),
        "average_precision_class_0": average_precision_score(actual == 0, scores),
        "roc_auc_class_0": roc_auc_score(actual == 0, scores),
        "balanced_accuracy": balanced_accuracy_score(actual, predicted),
        "confusion_matrix_labels_0_1": confusion_matrix(actual, predicted, labels=[0, 1]).tolist(),
        "per_class": classification_report(actual, predicted, labels=[0, 1], output_dict=True, zero_division=0),
        "flag_fraction": float((predicted == 0).mean()),
    }


def review_cutoff(scores):
    """Use the most permissive threshold that stays within the validation cap, including ties."""
    unique, counts = np.unique(scores, return_counts=True)
    flagged = counts[::-1].cumsum()
    eligible = unique[::-1][flagged <= int(len(scores) * REVIEW_BUDGET)]
    if eligible.size:
        return float(eligible[-1])
    return float(np.nextafter(unique[-1], np.inf))


def main():
    train, validation, test = load_partitions()
    features = list(FEATURES)
    models = {
        "prior": pipeline(DummyClassifier(strategy="prior")),
        "logistic": pipeline(LogisticRegression(max_iter=500), scale=True),
        "random_forest": pipeline(RandomForestClassifier(
            n_estimators=240, min_samples_leaf=5, random_state=SEED, n_jobs=2)),
    }
    thresholds, validation_metrics = {}, {}
    for name, model in models.items():
        model.fit(train[features], train.Potability)
        score = class_zero_scores(model, validation[features])
        thresholds[name] = review_cutoff(score)
        validation_metrics[name] = metrics(validation.Potability, score, thresholds[name])
    selected = max(("logistic", "random_forest"), key=lambda name: (
        validation_metrics[name]["per_class"]["0"]["recall"],
        validation_metrics[name]["average_precision_class_0"],
    ))

    # Fit only the measurement matrix. No labels, classifier scores, or classifier thresholds enter this detector.
    detector = pipeline(IsolationForest(n_estimators=180, random_state=SEED, n_jobs=2))
    detector.fit(train[features])
    validation_anomaly = -detector.score_samples(validation[features])
    cutoff = float(np.quantile(validation_anomaly, 1 - ANOMALY_BUDGET, method="higher"))

    test_scores = {name: class_zero_scores(model, test[features]) for name, model in models.items()}
    test_metrics = {name: metrics(test.Potability, scores, thresholds[name])
                    for name, scores in test_scores.items()}
    score = test_scores[selected]
    predicted_zero = score >= thresholds[selected]
    anomaly_score = -detector.score_samples(test[features])
    anomaly_flag = anomaly_score >= cutoff
    complete = test[features].notna().all(axis=1)
    save_component("classification", models[selected], features, {
        "selected": selected, "selection": "Highest class-0 recall at validation review cap; AP breaks ties",
        "validation_review_budget": REVIEW_BUDGET, "thresholds": thresholds,
        "validation": validation_metrics, "test": test_metrics,
        "test_selected_by_predictor_availability": {
            label: metrics(test.Potability[mask], score[mask], thresholds[selected])
            for label, mask in (("all_observed", complete), ("at_least_one_missing", ~complete))
            if test.Potability[mask].nunique() == 2
        },
    }, selected=selected, threshold=thresholds[selected], event_class=0)
    save_comparators("classification", models, selected)
    save_component("anomaly", detector, features, {
        "cutoff": cutoff, "validation_nominal_flag_budget": ANOMALY_BUDGET,
        "validation_flag_fraction": float((validation_anomaly >= cutoff).mean()),
        "test_n": len(test), "test_flagged": int(anomaly_flag.sum()),
        "test_flag_fraction": float(anomaly_flag.mean()),
        "classification_without_anomaly": int((predicted_zero & ~anomaly_flag).sum()),
        "anomaly_without_classification": int((~predicted_zero & anomaly_flag).sum()),
        "evaluation_limit": "No anomaly ground truth. Flag rates describe detector behavior.",
    }, cutoff=cutoff, score_direction="higher_is_more_unusual")
    predictions = test[["row_id", *features, "Potability"]].assign(
        classification_score=score, classification_flag=predicted_zero,
        predicted_dataset_label=np.where(predicted_zero, 0, 1),
        anomaly_score=anomaly_score, anomaly_flag=anomaly_flag,
    )
    predictions.to_csv(REPORTS / "screening_predictions.csv", index=False)
    predictions[predicted_zero != anomaly_flag].to_csv(REPORTS / "heldout_disagreements.csv", index=False)


if __name__ == "__main__":
    main()
