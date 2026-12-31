import ctypes
import re
import shutil
import subprocess
from typing import Any, Callable, Dict, List, Optional, Pattern, Tuple

from src.core.catalogs import get_approved_catalog_commands
from src.core.dry_run import DryRunManager
from src.utils.logger import logger

APPROVED_CATALOG_COMMANDS = get_approved_catalog_commands()

WHITELIST_PATTERNS: List[Tuple[str, Pattern[str], bool]] = [
    ("flush_dns", re.compile(r"^ipconfig /flushdns$"), False),
    (
        "temp_cleanup",
        re.compile(
            r'^Remove-Item -Path "\$env:TEMP\\\*" -Recurse -Force -ErrorAction SilentlyContinue(?:; exit 0)?$'
        ),
        True,
    ),
    (
        "thumbcache_cleanup",
        re.compile(
            r'^Remove-Item -Path "\$env:LocalAppData\\Microsoft\\Windows\\Explorer\\thumbcache_\*\.db" -Force -ErrorAction SilentlyContinue(?:; exit 0)?$'
        ),
        True,
    ),
    (
        "recycle_cleanup",
        re.compile(r"^Clear-RecycleBin -Force -ErrorAction SilentlyContinue(?:; exit 0)?$"),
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
    """Validates commands against strict catalog & regex rules before simulating or executing."""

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
        if cmd in APPROVED_CATALOG_COMMANDS:
            uses_ps = cmd.startswith(
                (
                    "Get-AppxPackage",
                    "Stop-Service",
                    "Set-Service",
                    "Remove-Item",
                    "Clear-RecycleBin",
                    "Checkpoint-Computer",
                )
            )
            return "catalog_approved", uses_ps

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
        log_override: Optional[Callable[[str, str, str], None]] = None,
    ) -> Dict[str, Any]:
        emit = log_override or self.dry_run_manager.log
        cmd = command.strip()

        matched = self.match_whitelist(cmd)
        if matched is None:
            msg = f"{description} | Bloqueado fuera de lista blanca: {cmd}"
            logger.warning(msg)
            emit(category, msg, "BLOQUEADO")
            return {"ok": False, "simulated": self.dry_run, "reason": "not_whitelisted"}

        _rule_name, uses_powershell = matched

        if self.dry_run:
            msg = f"{description} [WHITELIST OK] | Comando: {cmd}"
            logger.info(f"[DRY-RUN] {category} | {msg}")
            emit(category, msg, "DRY-RUN")
            return {"ok": True, "simulated": True}

        if requires_admin and not is_user_admin():
            msg = f"{description} | Requiere abrir RalzOptimizer como Administrador"
            logger.warning(msg)
            emit(category, msg, "ADMIN-REQ")
            return {"ok": False, "simulated": False, "reason": "admin_required"}

        is_winget = cmd.lower().startswith("winget ")
        is_restore = cmd.startswith("Checkpoint-Computer")
        timeout_sec = 600 if is_winget else (180 if is_restore else 60)
        out_encoding = "utf-8" if is_winget else "oem"

        try:
            if uses_powershell:
                args = [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    cmd,
                ]
                res = subprocess.run(
                    args,
                    stdin=subprocess.DEVNULL,
                capture_output=True,
                    text=True,
                    encoding=out_encoding,
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=timeout_sec,
                )
            else:
                run_cmd = cmd
                if is_winget:
                    wg_bin = shutil.which("winget")
                    if not wg_bin:
                        msg = f"{description} | Winget (App Installer) no está disponible en este equipo"
                        emit(category, msg, "ERROR")
                        return {"ok": False, "simulated": False, "reason": "winget_missing"}
                    run_cmd = f'"{wg_bin}" ' + cmd[7:]

                res = subprocess.run(
                    run_cmd,
                    shell=False,
                    stdin=subprocess.DEVNULL,
                capture_output=True,
                    text=True,
                    encoding=out_encoding,
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=timeout_sec,
                )

            if res.returncode == 0:
                combined_out = f"{res.stdout or ''}\n{res.stderr or ''}"
                extra_note = ""
                if is_restore and any(
                    tok in combined_out for tok in ("1440", "WARNING:", "ADVERTENCIA:")
                ):
                    extra_note = " (Nota: Windows conserva el punto reciente creado en las últimas 24h)"
                msg = f"{description} [APLICADO]{extra_note} | Comando: {cmd}"
                logger.info(f"[EJECUTADO] {category} | {msg}")
                emit(category, msg, "EJECUTADO")
                return {"ok": True, "simulated": False}

            raw_err = (res.stderr or res.stdout or f"Código {res.returncode}").strip().splitlines()
            short_err = raw_err[-1] if raw_err else f"Código {res.returncode}"
            msg = f"{description} | Código {res.returncode}: {short_err}"
            logger.error(msg)
            emit(category, msg, "ERROR")
            return {"ok": False, "simulated": False, "reason": short_err}

        except Exception as exc:
            msg = f"{description} | Excepción: {exc}"
            logger.error(msg)
            emit(category, msg, "ERROR")
            return {"ok": False, "simulated": False, "reason": str(exc)}