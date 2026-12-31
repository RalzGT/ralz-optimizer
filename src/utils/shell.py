import subprocess
from src.core.dry_run import DryRunManager

# Whitelist of allowed commands
ALLOWED_COMMANDS = [
    "ipconfig /flushdns",
    "powercfg /hibernate off",
    "del /q /f %TEMP%\\*",
    "msconfig",
    "Remove-Item -Path \"$env:LocalAppData\\Microsoft\\Windows\\Explorer\" -Recurse -Force",
    "powercfg /setactive 8c5e7123-610c-4381-932b-9723d903c203",
    'reg add "HKCU\Control Panel\Desktop" /v UserPreferencesMask /t REG_BINARY /d 90000000 /f',
    'reg add "HKCU\Software\GameBar" /v EnableGameBar /t REG_DWORD /d 1 /f',
    'Checkpoint-Computer -Description "RalzOptimizer Backup" -RestorePointType "MODIFY_SETTINGS"'
]

class ShellExecutor:
    def __init__(self, dry_run: bool = True):
        self.dry_run_manager = DryRunManager(enabled=dry_run)

    def run_command(self, command: str) -> bool:
        if command not in ALLOWED_COMMANDS:
            raise ValueError(f"Command '{command}' is not in the whitelist.")

        return self.dry_run_manager.execute("SystemCommand", command)

    def run_safe_cleanup(self):
        commands = [
            "ipconfig /flushdns",
            "del /q /f %TEMP%\\*"
        ]
        for cmd in commands:
            self.run_command(cmd)
