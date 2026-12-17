
import json
from pathlib import Path


# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Original dataset directory
DATA_DIR = BASE_DIR / "data"


def load_json(filename: str):
    """Load a JSON file from the data directory."""
    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found: {filename}")

    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_all_data():
    """Load all original datasets into one dictionary."""
    return {
        "meta": load_json("meta.json"),
        "students": load_json("students.json"),
        "parents": load_json("parents.json"),
        "coaches": load_json("coaches.json"),
        "roadmaps": load_json("roadmaps.json"),
        "sessions": load_json("sessions.json"),
        "progress_logs": load_json("progress_logs.json"),
        "faqs": load_json("faqs.json"),
    }


if __name__ == "__main__":
    datasets = load_all_data()

    print("Dataset loading successful!\n")

    for name, records in datasets.items():
        if isinstance(records, list):
            print(f"{name}: {len(records)} records")
        else:
            print(f"{name}: loaded")
