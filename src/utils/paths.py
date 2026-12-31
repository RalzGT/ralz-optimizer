import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def get_bundle_dir() -> Path:
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[2]


def get_resource_path(relative_path: str) -> Path:
    return get_bundle_dir() / relative_path


def get_user_data_dir() -> Path:
    if is_frozen():
        exe_dir = Path(sys.executable).resolve().parent
        exe_str = str(exe_dir).lower()
        if "program files" not in exe_str:
            try:
                probe = exe_dir / ".ralz_write_test"
                probe.write_text("", encoding="utf-8")
                probe.unlink(missing_ok=True)
                return exe_dir
            except Exception:
                pass
        appdata = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "RalzOptimizer"
        appdata.mkdir(parents=True, exist_ok=True)
        return appdata

    return Path(__file__).resolve().parents[2]


def get_backups_dir() -> Path:
    path = get_user_data_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_logs_dir() -> Path:
    path = get_user_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path