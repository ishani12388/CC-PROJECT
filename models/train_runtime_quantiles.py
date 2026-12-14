import csv
import time
import joblib
import numpy as np

from sklearn.model_selection import GroupShuffleSplit
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_pinball_loss

DATA = "data/runtime_sample_200k.csv"
MODEL_DIR = "models"

X, y, groups = [], [], []

print("Loading sample...", flush=True)

with open(DATA, newline="") as f:
    reader = csv.DictReader(f)
    for r in reader:
        try:
            X.append([
                r["task_type"],
                np.log1p(float(r["instance_num"])),
                float(r["plan_cpu"]),
                float(r["plan_mem"])
            ])
            y.append(np.log1p(float(r["duration"])))
            groups.append(r["job_name"])
        except (ValueError, KeyError):
            continue

X = np.asarray(X, dtype=object)
y = np.asarray(y, dtype=float)
groups = np.asarray(groups)

print("Rows loaded:", len(y), flush=True)
print("Unique jobs:", len(set(groups)), flush=True)

splitter = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)

train_idx, test_idx = next(splitter.split(X, y, groups))

X_train, X_test = X[train_idx], X[test_idx]
y_train, y_test = y[train_idx], y[test_idx]

print("Training rows:", len(train_idx), flush=True)
print("Testing rows:", len(test_idx), flush=True)

# Convert log-duration predictions back to seconds.
y_test_seconds = np.expm1(y_test)

for q in [0.50, 0.80, 0.90]:
    start = time.time()
    print(f"\nTraining P{int(q*100)} model...", flush=True)

    prep = ColumnTransformer(
        transformers=[
            ("task_type",
             OneHotEncoder(handle_unknown="ignore",
                           sparse_output=False),
             [0])
        ],
        remainder="passthrough",
        sparse_threshold=0
    )

    model = Pipeline([
        ("prep", prep),
        ("regressor", HistGradientBoostingRegressor(
            loss="quantile",
            quantile=q,
            max_iter=120,
            max_leaf_nodes=15,
            min_samples_leaf=50,
            l2_regularization=1.0,
            early_stopping=True,
            random_state=42
        ))
    ])

    model.fit(X_train, y_train)

    pred = np.maximum(1, np.expm1(model.predict(X_test)))

    coverage = np.mean(y_test_seconds <= pred)
    mae = mean_absolute_error(y_test_seconds, pred)
    pinball = mean_pinball_loss(
        y_test_seconds, pred, alpha=q
    )

    filename = f"{MODEL_DIR}/runtime_p{int(q*100)}.joblib"
    joblib.dump(model, filename)

    print(f"Saved: {filename}")
    print(f"MAE seconds: {mae:.2f}")
    print(f"Quantile coverage: {coverage:.4f}")
    print(f"Pinball loss: {pinball:.4f}")
    print(f"Training time: {(time.time()-start)/60:.2f} minutes",
          flush=True)

print("\nALL THREE MODELS TRAINED.", flush=True)
