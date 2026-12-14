import csv
import statistics
from pathlib import Path

class RuntimePredictor:
    def __init__(self):
        self.groups = {}
        self.all_runtimes = []

    def fit(self, csv_path):
        path = Path(csv_path)

        with path.open(newline="") as f:
            reader = csv.DictReader(f)

            required = {"est", "actual"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError("CSV must contain est and actual columns")

            for row in reader:
                est = int(row["est"])
                actual = float(row["actual"])

                if est <= 0 or actual <= 0:
                    continue

                self.groups.setdefault(est, []).append(actual)
                self.all_runtimes.append(actual)

        if not self.all_runtimes:
            raise ValueError("No valid runtime observations found")

    @staticmethod
    def percentile(values, p):
        values = sorted(values)
        index = round((len(values) - 1) * p)
        return values[index]

    def predict(self, estimated_runtime):
        if not self.all_runtimes:
            raise RuntimeError("Train the predictor before prediction")

        values = self.groups.get(
            int(estimated_runtime), self.all_runtimes
        )

        return {
            "median": statistics.median(values),
            "p80": self.percentile(values, 0.80),
            "p90": self.percentile(values, 0.90),
            "observations": len(values)
        }
