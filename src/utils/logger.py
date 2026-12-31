import logging
import sys

def setup_logger():
    logger = logging.getLogger("RalzOptimizer")
    logger.setLevel(logging.DEBUG)

    # Console handler
    c_handler = logging.StreamHandler(sys.stdout)
    c_handler.setLevel(logging.DEBUG)

    # Formatter
    fmt = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    c_handler.setFormatter(fmt)

    logger.addHandler(c_handler)
    return logger

logger = setup_logger()

def log_action(action_type, command, dry_run=True):
    if dry_run:
        logger.info(f"[DRY-RUN] Would execute {action_type}: {command}")
    else:
        logger.info(f"Executing {action_type}: {command}")
