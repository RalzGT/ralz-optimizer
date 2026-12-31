import ctypes
import re
import subprocess
from typing import Any, Callable, Dict, List, Optional, Pattern, Tuple

from src.core.dry_run import DryRunManager
from src.utils.logger import logger

WHITELIST_PATTERNS: List[Tuple[str, Pattern[str], bool]] = [
    (
        "flush_dns",
        re.compile(r"^ipconfig /flushdns$"),
        False,
    ),
    (
        "temp_cleanup",
        re.compile(r'^Remove-Item -Path "\$env:TEMP\\\*" -Recurse -Force -ErrorAction SilentlyContinue$'),
        True,
    ),
    (
        "thumbcache_cleanup",
        re.compile(
            r'^Remove-Item -Path "\$env:LocalAppData\\Microsoft\\Windows\\Explorer\\thumbcache_\*\.db" -Force -ErrorAction SilentlyContinue$'
        ),
        True,
    ),
    (
        "recycle_cleanup",
        re.compile(r"^Clear-RecycleBin -Force -ErrorAction SilentlyContinue$"),
        True,
    ),
    (
        "restore_point",
        re.compile(
            r'^Checkpoint-Computer -Description "RalzOptimizer Backup" -RestorePointType "MODIFY_SETTINGS"$'
        ),
        True,
    ),
    (
        "power_scheme",
        re.compile(
            r"^powercfg /setactive [0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
        ),
        False,
    ),
    (
        "sleep_timeout",
        re.compile(r"^powercfg /change standby-timeout-(ac|dc) \d{1,4}$"),
        False,
    ),
    (
        "hibernation",
        re.compile(r"^powercfg /hibernate (on|off)$"),
        False,
    ),
    (
        "transparency",
        re.compile(
            r'^reg add "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize" /v EnableTransparency /t REG_DWORD /d [01] /f$'
        ),
        False,
    ),
    (
        "animations",
        re.compile(
            r'^reg add "HKCU\\Control Panel\\Desktop\\WindowMetrics" /v MinAnimate /t REG_SZ /d "[01]" /f$'
        ),
        False,
    ),
    (
        "game_mode",
        re.compile(
            r'^reg add "HKCU\\Software\\Microsoft\\GameBar" /v AutoGameModeEnabled /t REG_DWORD /d [01] /f$'
        ),
        False,
    ),
    (
        "startup_approved",
        re.compile(
            r'^reg add "(HKCU|HKLM)\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\(Run|StartupFolder)" /v "[^"&|<>`\r\n]+" /t REG_BINARY /d (02|03)0000000000000000000000 /f$',
            re.IGNORECASE,
        ),
        False,
    ),
]


def is_user_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class ShellExecutor:
    """Validates commands against strict regex patterns before simulating or running them."""

    def __init__(
        self,
        dry_run: bool = True,
        log_callback: Optional[Callable[[str, str, str], None]] = None,
    ):
        self.dry_run_manager = DryRunManager(enabled=dry_run, log_callback=log_callback)

    @property
    def dry_run(self) -> bool:
        return self.dry_run_manager.enabled

    @dry_run.setter
    def dry_run(self, value: bool) -> None:
        self.dry_run_manager.enabled = bool(value)

    @staticmethod
    def match_whitelist(command: str) -> Optional[Tuple[str, bool]]:
        cmd = command.strip()
        for rule_name, pattern, uses_powershell in WHITELIST_PATTERNS:
            if pattern.match(cmd):
                return rule_name, uses_powershell
        return None

    def execute(
        self,
        category: str,
        description: str,
        command: str,
        requires_admin: bool = False,
    ) -> Dict[str, Any]:
        matched = self.match_whitelist(command)
        if matched is None:
            msg = f"{description} | Rechazado fuera de lista blanca: {command}"
            logger.warning(msg)
            self.dry_run_manager.log(category, msg, prefix="BLOQUEADO")
            return {"ok": False, "simulated": self.dry_run, "reason": "not_whitelisted"}

        _rule_name, uses_powershell = matched

        if self.dry_run:
            msg = f"{description} [WHITELIST OK] | Comando: {command}"
            logger.info(f"[DRY-RUN] {category} | {msg}")
            self.dry_run_manager.log(category, msg, prefix="DRY-RUN")
            return {"ok": True, "simulated": True}

        if requires_admin and not is_user_admin():
            msg = f"{description} | Requiere abrir RalzOptimizer como Administrador ({command})"
            logger.warning(msg)
            self.dry_run_manager.log(category, msg, prefix="ADMIN-REQ")
            return {"ok": False, "simulated": False, "reason": "admin_required"}

        try:
            if uses_powershell:
                args = [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    command,
                ]
                res = subprocess.run(
                    args,
                    capture_output=True,
                    text=True,
                    encoding="oem",
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=45,
                )
            else:
                res = subprocess.run(
                    command,
                    shell=False,
                    capture_output=True,
                    text=True,
                    encoding="oem",
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=30,
                )

            if res.returncode == 0:
                msg = f"{description} [APLICADO] | Comando: {command}"
                logger.info(f"[EJECUTADO] {category} | {msg}")
                self.dry_run_manager.log(category, msg, prefix="EJECUTADO")
                return {"ok": True, "simulated": False}

            err_detail = (res.stderr or res.stdout or f"Código {res.returncode}").strip().splitlines()
            short_err = err_detail[0] if err_detail else f"Código {res.returncode}"
            msg = f"{description} | Falló ({short_err})"
            logger.error(msg)
            self.dry_run_manager.log(category, msg, prefix="ERROR")
            return {"ok": False, "simulated": False, "reason": short_err}

        except Exception as exc:
            msg = f"{description} | Excepción: {exc}"
            logger.error(msg)
            self.dry_run_manager.log(category, msg, prefix="ERROR")
            return {"ok": False, "simulated": False, "reason": str(exc)}