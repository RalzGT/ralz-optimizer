from typing import Any, Callable, Dict, Optional

from src.core.state import StateManager
from src.utils.shell import ShellExecutor, is_user_admin


class OptimizerEngine:
    """Central coordinator connecting UI actions, state snapshots, and whitelisted execution."""

    def __init__(
        self,
        dry_run: bool = True,
        log_callback: Optional[Callable[[str, str, str], None]] = None,
    ):
        self.shell = ShellExecutor(dry_run=dry_run, log_callback=log_callback)
        self.state = StateManager()
        self.log_callback = log_callback

    @property
    def dry_run(self) -> bool:
        return self.shell.dry_run

    def set_dry_run(self, enabled: bool) -> None:
        self.shell.dry_run = bool(enabled)

    @staticmethod
    def is_admin() -> bool:
        return is_user_admin()

    def execute_action(
        self,
        category: str,
        description: str,
        command: str,
        requires_admin: bool = False,
        log_override: Optional[Callable[[str, str, str], None]] = None,
    ) -> Dict[str, Any]:
        return self.shell.execute(
            category=category,
            description=description,
            command=command,
            requires_admin=requires_admin,
            log_override=log_override,
        )

    def revert_to_saved_state(self, current_scan: Optional[Dict[str, Any]] = None) -> int:
        actions = self.state.build_revert_actions(
            current_scan=current_scan,
            include_unchanged_admin=self.dry_run,
        )
        applied = 0
        for act in actions:
            res = self.execute_action(
                category=act["category"],
                description=act["description"],
                command=act["command"],
                requires_admin=act["requires_admin"],
            )
            if res.get("ok"):
                applied += 1
        return applied