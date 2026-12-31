import os
import time
from typing import Any, Dict

import psutil


class TelemetryProvider:
    @staticmethod
    def format_uptime() -> str:
        try:
            elapsed = max(0, int(time.time() - psutil.boot_time()))
            days, rem = divmod(elapsed, 86400)
            hours, rem = divmod(rem, 3600)
            mins, _ = divmod(rem, 60)
            if days > 0:
                return f"{days}d {hours:02d}h {mins:02d}m"
            return f"{hours}h {mins:02d}m"
        except Exception:
            return "N/D"

    @staticmethod
    def get_system_stats() -> Dict[str, Any]:
        sys_drive = os.environ.get("SystemDrive", "C:") + "\\"
        cpu = psutil.cpu_percent(interval=None)
        cores = psutil.cpu_count(logical=True) or 1
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(sys_drive)

        return {
            "cpu_usage": cpu,
            "cpu_cores": cores,
            "ram_usage": mem.percent,
            "ram_used_gb": mem.used / (1024 ** 3),
            "ram_total_gb": mem.total / (1024 ** 3),
            "disk_usage": disk.percent,
            "disk_used_gb": disk.used / (1024 ** 3),
            "disk_total_gb": disk.total / (1024 ** 3),
            "drive_letter": sys_drive.rstrip("\\"),
            "uptime": TelemetryProvider.format_uptime(),
        }