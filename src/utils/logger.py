import logging
import sys
from pathlib import Path


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("RalzOptimizer")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    c_handler = logging.StreamHandler(sys.stdout)
    c_handler.setFormatter(fmt)
    logger.addHandler(c_handler)

    try:
        log_dir = Path(__file__).resolve().parents[2] / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        f_handler = logging.FileHandler(log_dir / "ralz_optimizer.log", encoding="utf-8")
        f_handler.setFormatter(fmt)
        logger.addHandler(f_handler)
    except Exception:
        pass

    return logger


logger = setup_logger()