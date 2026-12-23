"""Select a scaled K-Means configuration and profile clusters in original units."""
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from .schema import FEATURES
from .training import REPORTS, SEED, load_partitions, pipeline, save_comparators, save_component


def evaluate(model, data):
    labels = model.predict(data)
    counts = np.bincount(labels, minlength=model.named_steps["model"].n_clusters)
    transformed = model[:-1].transform(data)
    observed_clusters = np.count_nonzero(counts)
    score = float(silhouette_score(transformed, labels)) if 1 < observed_clusters < len(data) else None
    return {"silhouette": score, "counts": counts.tolist()}, labels


def main():
    train, validation, test = load_partitions()
    features = list(FEATURES)
    train_x, validation_x, test_x = (part[features] for part in (train, validation, test))
    models, validation_metrics = {}, {}
    for k in range(2, 7):
        model = pipeline(KMeans(n_clusters=k, random_state=SEED, n_init=15), scale=True).fit(train_x)
        alternate = pipeline(KMeans(n_clusters=k, random_state=SEED + 1, n_init=15), scale=True).fit(train_x)
        result, labels = evaluate(model, validation_x)
        result["alternate_seed_ari"] = adjusted_rand_score(labels, alternate.predict(validation_x))
        models[k], validation_metrics[k] = model, result
    eligible = [k for k, metric in validation_metrics.items()
                if metric["silhouette"] is not None and min(metric["counts"]) >= 0.05 * len(validation_x)]
    if not eligible:
        raise RuntimeError("No candidate satisfies the validation cluster-size requirement.")
    selected = max(eligible, key=lambda k: (
        validation_metrics[k]["silhouette"], validation_metrics[k]["alternate_seed_ari"], -k))
    model = models[selected]
    test_metrics, test_labels = evaluate(model, test_x)
    reference = train_x.median()
    scale = (train_x.quantile(0.75) - train_x.quantile(0.25)).replace(0, 1)
    profiles = {}
    train_labels = model.predict(train_x)
    for cluster in range(selected):
        observed = train_x.loc[train_labels == cluster]
        medians = observed.median()
        effect = (medians - reference) / scale
        top = effect.abs().nlargest(3).index.tolist()
        first = top[0]
        direction = "Higher" if effect[first] >= 0 else "Lower"
        name = {"ph": "pH", "Organic_carbon": "organic carbon", "Solids": "dissolved solids"}.get(first, first.lower())
        profiles[str(cluster)] = {
            "label": f"{direction} {name} profile", "training_count": len(observed),
            "medians": medians.to_dict(), "observed_counts": observed.count().to_dict(), "salient_features": top,
        }
    save_component("cluster", model, features, {
        "selected_k": selected, "selection": "Best validation silhouette with minimum 5% per cluster",
        "validation": validation_metrics, "test": test_metrics, "training_profiles": profiles,
        "training_reference_medians": reference.to_dict(),
    }, profiles=profiles, reference_medians=reference.to_dict(), selected_k=selected,
       validation_silhouette=validation_metrics[selected]["silhouette"])
    save_comparators("cluster", models, selected)
    test[["row_id"]].assign(cluster_id=test_labels).to_csv(REPORTS / "cluster_predictions.csv", index=False)


if __name__ == "__main__":
    main()
