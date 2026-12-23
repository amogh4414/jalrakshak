"""Predict measured pH using only the other eight measurements."""
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .schema import PH_FEATURES
from .training import REPORTS, SEED, load_partitions, pipeline, save_comparators, save_component


def metrics(actual, predicted):
    return {
        "n": len(actual), "mae": mean_absolute_error(actual, predicted),
        "rmse": mean_squared_error(actual, predicted) ** 0.5, "r2": r2_score(actual, predicted),
    }


def main():
    train, validation, test = (part.dropna(subset=["ph"]) for part in load_partitions())
    features = list(PH_FEATURES)
    models = {
        "median": pipeline(DummyRegressor(strategy="median")),
        "ridge": pipeline(Ridge(), scale=True),
        "random_forest": pipeline(RandomForestRegressor(
            n_estimators=160, min_samples_leaf=8, random_state=SEED, n_jobs=2)),
    }
    validation_metrics = {}
    for name, model in models.items():
        model.fit(train[features], train.ph)
        validation_metrics[name] = metrics(validation.ph, model.predict(validation[features]))
    selected = min(("ridge", "random_forest"), key=lambda name: validation_metrics[name]["mae"])
    prediction = pd.DataFrame({"row_id": test.row_id, "observed_ph": test.ph})
    complete = test[features].notna().all(axis=1)
    test_metrics = {}
    for name, model in models.items():
        prediction[name] = model.predict(test[features])
        test_metrics[name] = metrics(test.ph, prediction[name])
    beats_baseline = validation_metrics[selected]["mae"] < validation_metrics["median"]["mae"]
    save_component("regression", models[selected], features, {
        "selected": selected, "selection": "Lowest validation MAE among the two regressors",
        "train_measured_target_n": len(train), "validation": validation_metrics, "test": test_metrics,
        "test_selected_by_predictor_availability": {
            label: metrics(test.ph[mask], prediction.loc[mask, selected])
            for label, mask in (("all_observed", complete), ("at_least_one_missing", ~complete)) if mask.sum() >= 2
        },
    }, selected=selected, unit="pH", target="ph", validation_beats_median=beats_baseline,
       validation_r2=validation_metrics[selected]["r2"])
    save_comparators("regression", models, selected)
    prediction.to_csv(REPORTS / "regression_predictions.csv", index=False)


if __name__ == "__main__":
    main()
