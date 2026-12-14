import csv
import joblib
import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import mean_absolute_error, mean_pinball_loss
from pathlib import Path

data_path = "data/runtime_sample_200k.csv"
output_dir = Path("validation")
output_dir.mkdir(exist_ok=True)

X, durations, groups, records = [], [], [], []

with open(data_path, newline="") as f:
    for r in csv.DictReader(f):
        X.append([
            str(r["task_type"]),
            np.log1p(float(r["instance_num"])),
            float(r["plan_cpu"]),
            float(r["plan_mem"])
        ])
        durations.append(float(r["duration"]))
        groups.append(r["job_name"])
        records.append(r)

X = np.asarray(X, dtype=object)
durations = np.asarray(durations, dtype=float)
groups = np.asarray(groups)

splitter = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)
train, test = next(splitter.split(X, durations, groups))

assert set(groups[train]).isdisjoint(set(groups[test]))

actual = durations[test]
test_jobs = len(set(groups[test]))
train_jobs = len(set(groups[train]))

metrics = []
predictions = []

for q in (50, 80, 90):
    model = joblib.load(f"models/runtime_p{q}.joblib")

    predicted = np.maximum(
        1, np.expm1(model.predict(X[test]))
    )

    baseline_value = np.quantile(durations[train], q / 100)
    baseline = np.full(len(test), baseline_value)

    model_loss = mean_pinball_loss(
        actual, predicted, alpha=q / 100
    )
    baseline_loss = mean_pinball_loss(
        actual, baseline, alpha=q / 100
    )

    metrics.append({
        "quantile": f"P{q}",
        "target_coverage": q / 100,
        "observed_coverage": np.mean(actual <= predicted),
        "model_pinball_loss": model_loss,
        "baseline_pinball_loss": baseline_loss,
        "improvement_percent": (
            100 * (baseline_loss - model_loss) / baseline_loss
        ),
        "model_mae_seconds": mean_absolute_error(actual, predicted),
        "baseline_mae_seconds": mean_absolute_error(actual, baseline),
        "train_rows": len(train),
        "test_rows": len(test),
        "train_jobs": train_jobs,
        "test_jobs": test_jobs,
        "random_seed": 42
    })

    for i, value in zip(test, predicted):
        while len(predictions) <= i:
            predictions.append(None)
        if predictions[i] is None:
            predictions[i] = {}

        predictions[i][f"p{q}_seconds"] = value

with open(output_dir / "alibaba_holdout_metrics.csv",
          "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=metrics[0].keys())
    writer.writeheader()
    writer.writerows(metrics)

prediction_rows = []
for i in test:
    r = records[i]
    p = predictions[i]

    prediction_rows.append({
        "job_name": r["job_name"],
        "task_type": r["task_type"],
        "instance_num": r["instance_num"],
        "plan_cpu": r["plan_cpu"],
        "plan_mem": r["plan_mem"],
        "actual_seconds": durations[i],
        "p50_seconds": p["p50_seconds"],
        "p80_seconds": p["p80_seconds"],
        "p90_seconds": p["p90_seconds"]
    })

with open(output_dir / "alibaba_holdout_predictions.csv",
          "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=prediction_rows[0].keys())
    writer.writeheader()
    writer.writerows(prediction_rows)

print("Saved evaluation metrics and held-out predictions.")
for m in metrics:
    print(
        f'{m["quantile"]}: coverage={m["observed_coverage"]:.4f}, '
        f'pinball={m["model_pinball_loss"]:.3f}, '
        f'baseline={m["baseline_pinball_loss"]:.3f}'
    )
