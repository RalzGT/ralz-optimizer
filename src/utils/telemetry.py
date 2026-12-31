import psutil

class TelemetryProvider:
    @staticmethod
    def get_system_stats():
        return {
            "cpu_usage": psutil.cpu_percent(interval=None),
            "ram_usage": psutil.virtual_memory().percent,
            "disk_usage": psutil.disk_usage('/').percent
        }
