from typing import Callable, Optional
from datetime import datetime

class DryRunManager:
    def __init__(self, enabled: bool = True, log_callback: Optional[Callable[[str, str], None]] = None):
        self.enabled = enabled
        self.log_callback = log_callback

    def execute(self, action_type: str, command: str):
        """
        Executes a shell command if not in dry-run mode.
        Otherwise, just logs the command.
        """
        timestamp = datetime.now().strftime("%H:%M:%S")

        if self.enabled:
            if self.log_callback:
                self.log_callback(action_type, command)
            return False
        else:
            if self.log_callback:
                self.log_callback(action_type, command)
            # Actual execution would go here using a whitelisted shell utility
            return True
