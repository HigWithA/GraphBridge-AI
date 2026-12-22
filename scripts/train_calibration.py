import json
from src.calibration.model import WEIGHTS
from src.calibration.trainer import training, train

if __name__ == "__main__":
    model = train(training())
    WEIGHTS.write_text(json.dumps(model,indent=2)+"\n")
    print(model)
