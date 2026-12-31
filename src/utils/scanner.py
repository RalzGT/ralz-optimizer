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
        """Retrieves active power scheme and sleep settings (read-only)."""
        results: Dict[str, Any] = {
            "active_scheme": None,
            "available_schemes": [],
            "sleep_settings": {
                "ac_timeout": "Desconocido",
                "dc_timeout": "Desconocido",
            },
        }
        guid_re = r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
        active_guid = None

        try:
            res_act = subprocess.run(
                ["powercfg", "/getactivescheme"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if res_act.returncode == 0:
                m_act = re.search(guid_re, res_act.stdout)
                if m_act:
                    active_guid = m_act.group(1).lower()

            res_list = subprocess.run(
                ["powercfg", "/list"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if res_list.returncode == 0:
                for line in res_list.stdout.splitlines():
                    m = re.search(guid_re + r"\s+\(([^)]+)\)\s*(\*?)", line)
                    if m:
                        guid, name, star = m.group(1), m.group(2).strip(), m.group(3)
                        is_active = (star == "*") or (active_guid is not None and guid.lower() == active_guid)
                        results["available_schemes"].append({
                            "name": name,
                            "guid": guid,
                            "active": is_active,
                        })
                        if is_active:
                            results["active_scheme"] = {"name": name, "guid": guid}

            if not results["active_scheme"] and results["available_schemes"]:
                first = results["available_schemes"][0]
                results["active_scheme"] = {"name": first["name"], "guid": first["guid"]}

            res_sleep = subprocess.run(
                ["powercfg", "/query", "SCHEME_CURRENT", "SUB_SLEEP", "STANDBYIDLE"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if res_sleep.returncode == 0:
                hex_vals = re.findall(r"0x([0-9a-fA-F]{8})", res_sleep.stdout)
                if len(hex_vals) >= 2:
                    ac_sec = int(hex_vals[-2], 16)
                    dc_sec = int(hex_vals[-1], 16)
                    results["sleep_settings"]["ac_timeout"] = "Nunca" if ac_sec == 0 else f"{ac_sec // 60} min"
                    results["sleep_settings"]["dc_timeout"] = "Nunca" if dc_sec == 0 else f"{dc_sec // 60} min"
        except Exception:
            pass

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
