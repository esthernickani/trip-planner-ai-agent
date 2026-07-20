from pathlib import Path

def create_directories():
    folders = [
        "data/feedback",
        "data/cache",
        "data/user_state",
        "data/exports"
    ]

    for folder in folders:
        Path(folder).mkdir(parents=True, exist_ok=True)

