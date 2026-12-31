from src.utils.logger import log_action

class DryRunManager:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    def execute(self, action_type: str, command: str):
        """
        Executes a shell command if not in dry-run mode.
        Otherwise, just logs the command.
        """
        if self.enabled:
            log_action(action_type, command, dry_run=True)
            return False
        else:
            log_action(action_type, command, dry_run=False)
            # Actual execution would go here using a whitelisted shell utility
            return True
