from typing import Callable, Optional


class DryRunManager:
    """Guards execution when dry-run simulation mode is active (default: True)."""

    def __init__(
        self,
        enabled: bool = True,
        log_callback: Optional[Callable[[str, str, str], None]] = None,
    ):
        self.enabled = enabled
        self.log_callback = log_callback

    def log(self, category: str, message: str, prefix: str = "DRY-RUN") -> None:
        if self.log_callback is not None:
            try:
                self.log_callback(category, message, prefix)
            except TypeError:
                self.log_callback(category, message)