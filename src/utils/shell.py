import subprocess
from src.core.dry_run import DryRunManager
from typing import Optional, Callable

# Whitelist of allowed commands
ALLOWED_COMMANDS = [
    "ipconfig /flushdns",
    "powercfg /hibernate off",
    "del /q /f %TEMP%\\*",
    "msconfig",
    'Remove-Item -Path "$env:LocalAppData\\Microsoft\\Windows\\Explorer\\thumbcache_*.db" -Force -ErrorAction SilentlyContinue',
    'Remove-Item -Path "$env:TEMP\\*" -Recurse -Force -ErrorAction SilentlyContinue',
    "powercfg /list",
    "powercfg /setactive 8c5e7123-610c-4381-932b-9723d903c203",
    'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize" /v EnableTransparency /t REG_DWORD /d 1 /f',
    'reg add "HKCU\Control Panel\Desktop" /v MinAnimate /t REG_SZ /d 0 /f',
    'reg add "HKCU\Software\Microsoft\GameBar" /v AutoGameModeEnabled /t REG_DWORD /d 1 /f',
    'Checkpoint-Computer -Description "RalzOptimizer Backup" -RestorePointType "MODIFY_SETTINGS"'
]

class ShellExecutor:
    def __init__(self, dry_run: bool = True, log_callback: Optional[Callable[[str, str], None]] = None):
        self.dry_run_manager = DryRunManager(enabled=dry_run, log_callback=log_callback)

    def run_command(self, command: str) -> bool:
        if command not in ALLOWED_COMMANDS:
            raise ValueError(f"Command '{command}' is not in the whitelist.")

        return self.dry_run_manager.execute("SystemCommand", command)

    def run_safe_cleanup(self):
        commands = [
            "ipconfig /flushdns",
            'Remove-Item -Path "$env:TEMP\\*" -Recurse -Force -ErrorAction SilentlyContinue'
        ]
        for cmd in commands:
            self.run_command(cmd)
