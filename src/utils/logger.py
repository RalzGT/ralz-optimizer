import logging
import sys

from src.utils.paths import get_logs_dir


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("RalzOptimizer")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    if sys.stdout is not None:
        c_handler = logging.StreamHandler(sys.stdout)
        c_handler.setFormatter(fmt)
        logger.addHandler(c_handler)

    try:
        log_dir = get_logs_dir()
        f_handler = logging.FileHandler(log_dir / "ralz_optimizer.log", encoding="utf-8")
        f_handler.setFormatter(fmt)
        logger.addHandler(f_handler)
    except Exception:
        pass

    if not logger.handlers:
        logger.addHandler(logging.NullHandler())

    return logger


logger = setup_logger()