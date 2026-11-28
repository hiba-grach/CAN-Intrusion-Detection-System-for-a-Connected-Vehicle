"""Shared project paths, independent of the notebook working directory."""
from pathlib import Path


def find_car_root(start=None):
    current = Path(start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "ml" / "src").is_dir() and (candidate / "README.md").is_file():
            return candidate
        nested = candidate / "Car"
        if (nested / "ml" / "src").is_dir() and (nested / "README.md").is_file():
            return nested
    raise FileNotFoundError(
        f"Could not locate the Car project root from {current}; "
        "expected a Car folder containing ml/src and README.md."
    )


CAR_ROOT = find_car_root(Path(__file__).resolve())
PROJECT_ROOT = CAR_ROOT.parent
DATASET_DIR = PROJECT_ROOT / "Dataset" / "9) Car-Hacking Dataset"
RAW_DIR = CAR_ROOT / "ml" / "data" / "raw"
PROCESSED_DIR = CAR_ROOT / "ml" / "data" / "processed"
RESULTS_DIR = CAR_ROOT / "ml" / "results"
MODELS_DIR = CAR_ROOT / "ml" / "models"

ATTACK_FILES = {
    "dos": "DoS_dataset.csv",
    "fuzzy": "Fuzzy_dataset.csv",
    "gear": "gear_dataset.csv",
    "rpm": "RPM_dataset.csv",
}

if all((DATASET_DIR / name).is_file() for name in ATTACK_FILES.values()):
    RAW_ATTACK_DIR = DATASET_DIR
else:
    RAW_ATTACK_DIR = RAW_DIR

if (RAW_DIR / "normal_run_data.txt").is_file():
    RAW_NORMAL_FILE = RAW_DIR / "normal_run_data.txt"
else:
    RAW_NORMAL_FILE = DATASET_DIR / "normal_run_data" / "normal_run_data.txt"
