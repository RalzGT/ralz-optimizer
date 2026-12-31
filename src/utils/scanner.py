import os
import subprocess
import winreg
import json
import sys
import re
from pathlib import Path
from typing import Dict, Any, List

class SystemScanner:
    def __init__(self):
        self.temp_dir = os.environ.get("TEMP", "")
        self.local_app_data = os.environ.get("LOCALAPPDATA", "")

    def scan_temp_files(self) -> Dict[str, Any]:
        """Calculates the weight and count of files in %TEMP% and thumbcache_*.db."""
        temp_mb = 0
        temp_count = 0
        thumbcache_mb = 0
        thumbcache_count = 0

    def scan_temp_files(self) -> Dict[str, Any]:
        """Calculates the weight and count of files in %TEMP% and thumbcache_*.db."""
        temp_mb = 0
        temp_count = 0
        thumbcache_mb = 0
        thumbcache_count = 0

        # Scan %TEMP%
        if self.temp_dir:
            try:
                # Use scandir for efficiency
                with os.scandir(self.temp_dir) as it:
                    for entry in it:
                        if entry.is_file():
                            temp_mb += entry.stat().st_size
                            temp_count += 1
            except Exception:
                # Handle permission errors gracefully
                pass

        # Scan thumbcache_*.db
        explorer_path = Path(self.local_app_data) / "Microsoft" / "Windows" / "Explorer"
        if explorer_path.exists():
            try:
                # Use glob to find thumbcache files
                for db_file in explorer_path.glob("thumbcache_*.db"):
                    thumbcache_mb += db_file.stat().st_size
                    thumbcache_count += 1
            except Exception:
                pass

        return {
            "temp_mb": round(temp_mb / (1024 * 1024), 2),
            "temp_count": temp_count,
            "thumbcache_mb": round(thumbcache_mb / (1024 * 1024), 2),
            "thumbcache_count": thumbcache_count
        }

    def scan_hibernation(self) -> Dict[str, Any]:
        """Detects if hibernation is active and estimates hiberfil.sys size."""
        status = "Unknown"
        hiber_size_gb = None

        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power", 0, winreg.KEY_READ)
            value, _ = winreg.QueryValueEx(key, "HibernateEnabled")
            status = "Enabled" if value == 1 else "Disabled"
            winreg.CloseKey(key)
        except Exception as e:
            status = f"Error: {e}"

        hiber_path = Path("C:/hiberfil.sys")
        if hiber_path.exists():
            try:
                hiber_size_gb = round(hiber_path.stat().st_size / (1024**3), 2)
            except Exception:
                pass

        return {
            "hibernation_status": status,
            "hiberfil_size_gb": hiber_size_gb
        }

    def scan_power_and_sleep(self) -> Dict[str, Any]:
        """Retrieves active power scheme and sleep settings."""
        results = {
            "active_scheme": None,
            "available_schemes": [],
            "sleep_settings": {
                "ac_timeout": "Unknown",
                "dc_timeout": "Unknown"
            }
        }

        try:
            # Get active scheme and available schemes
            res_list = subprocess.run(
                ["powercfg", "/list"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if res_list.returncode == 0:
                # Regex: ([0-9a-fA-F-]{36})\s+\(([^)]+)\)
                # Example: 381b4281-57ba-4e6a-811a-182a342a1250 (Balanced)
                matches = re.findall(r"([0-9a-fA-F-]{36})\s+\(([^)]+)\)", res_list.stdout)
                for guid, name in matches:
                    active = "*" in name
                    results["available_schemes"].append({
                        "name": name,
                        "guid": guid,
                        "active": active
                    })
                    if active:
                        results["active_scheme"] = {"name": name, "guid": guid}

            # Get active scheme GUID
            res_active = subprocess.run(
                ["powercfg", "/getactivescheme"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if res_active.returncode == 0:
                active_guid = res_active.stdout.strip()
                for scheme in results["available_schemes"]:
                    if scheme["guid"] == active_guid:
                        scheme["active"] = True
                        results["active_scheme"] = {"name": scheme["name"], "guid": scheme["guid"]}

            # Get sleep settings for the current scheme
            res_sleep = subprocess.run(
                ["powercfg", "/query", "SCHEME_CURRENT", "SUB_SLEEP", "STANDBYIDLE"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if res_sleep.returncode == 0:
                # Find hex values r"0x([0-9a-fA-F]{8})"
                hex_matches = re.findall(r"0x([0-9a-fA-F]{8})", res_sleep.stdout)
                if len(hex_matches) >= 2:
                    # The last two values
                    # The penúltimo (second to last) is CA/AC in seconds
                    # The último (last) is CC/DC in seconds
                    ac_val = int(hex_matches[-2], 16)
                    dc_val = int(hex_matches[-1], 16)

                    def format_time(seconds):
                        if seconds == 0:
                            return "Nunca"
                        return f"{seconds // 60} min"

                    results["sleep_settings"]["ac_timeout"] = format_time(ac_val)
                    results["sleep_settings"]["dc_timeout"] = format_time(dc_val)

        except Exception as e:
            results["error"] = str(e)

        return results

    def scan_visual_and_gaming(self) -> Dict[str, Any]:
        """Reads visual effects and Game Mode status."""
        results = {}
        try:
            # Transparency
            key_trans = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", 0, winreg.KEY_READ)
            val, _ = winreg.QueryValueEx(key_trans, "EnableTransparency")
            results["enable_transparency"] = bool(val)
            winreg.CloseKey(key_trans)

            # Animations
            key_anim = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop\WindowMetrics", 0, winreg.KEY_READ)
            val, _ = winreg.QueryValueEx(key_anim, "MinAnimate")
            # 0 = disabled, 1 = enabled
            results["min_animate"] = bool(val)
            winreg.CloseKey(key_anim)

            # Game Mode
            key_game = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar", 0, winreg.KEY_READ)
            val, _ = winreg.QueryValueEx(key_game, "AutoGameModeEnabled")
            results["auto_game_mode_enabled"] = bool(val)
            winreg.CloseKey(key_game)
        except Exception as e:
            results["error"] = f"Registry scan error: {e}"

        return results

    def scan_startup_apps(self) -> List[Dict[str, Any]]:
        """Reads startup applications from registry and startup folder."""
        apps = []
        # HKCU Run
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
            i = 0
            while True:
                try:
                    name, _ = winreg.EnumKey(key, i)
                    _, command = winreg.QueryValueEx(key, name)
                    if name.lower() != "desktop.ini":
                        apps.append({
                            "name": name,
                            "command": command,
                            "enabled": True,
                            "source": "HKCU"
                        })
                    i += 1
                except OSError:
                    break
            winreg.CloseKey(key)
        except Exception:
            pass

        # HKLM Run
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
            i = 0
            while True:
                try:
                    name, _ = winreg.EnumKey(key, i)
                    _, command = winreg.QueryValueEx(key, name)
                    if name.lower() != "desktop.ini":
                        apps.append({
                            "name": name,
                            "command": command,
                            "enabled": True,
                            "source": "HKLM"
                        })
                    i += 1
                except OSError:
                    break
            winreg.CloseKey(key)
        except Exception:
            pass

        # Startup Folder
        try:
            startup_path = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
            if startup_path.exists():
                for entry in startup_path.iterdir():
                    if entry.is_file() or entry.is_dir():
                        if entry.name.lower() != "desktop.ini":
                            apps.append({
                                "name": entry.name,
                                "command": str(entry.absolute()),
                                "enabled": True,
                                "source": "Carpeta Inicio"
                            })
        except Exception:
            pass

        return apps

    def scan_all(self) -> Dict[str, Any]:
        """Executes all scans and returns a structured dictionary."""
        return {
            "temp_files": self.scan_temp_files(),
            "hibernation": self.scan_hibernation(),
            "power_and_sleep": self.scan_power_and_sleep(),
            "visual_and_gaming": self.scan_visual_and_gaming(),
            "startup_apps": self.scan_startup_apps()
        }

if __name__ == "__main__":
    scanner = SystemScanner()
    results = scanner.scan_all()
    print(json.dumps(results, indent=2, ensure_ascii=False))
