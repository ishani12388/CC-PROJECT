import joblib
import numpy as np
from pathlib import Path

class AlibabaQuantilePredictor:
    def __init__(self, model_dir=None):
        if model_dir is None:
            model_dir = Path(__file__).parent

        self.models = {
            q: joblib.load(Path(model_dir) / f"runtime_p{q}.joblib")
            for q in (50, 80, 90)
        }

    def predict(self, task_type, instance_num, plan_cpu, plan_mem):
        features = [[
            str(task_type),
            np.log1p(float(instance_num)),
            float(plan_cpu),
            float(plan_mem)
        ]]

        predictions = {
            f"p{q}": max(
                1.0,
                float(np.expm1(model.predict(features)[0]))
            )
            for q, model in self.models.items()
        }

        return predictions


if __name__ == "__main__":
    predictor = AlibabaQuantilePredictor()
    result = predictor.predict(1, 1, 100, 0.39)

    print("Runtime predictions:")
    for name, value in result.items():
        print(f"{name}: {value:.2f} seconds")
