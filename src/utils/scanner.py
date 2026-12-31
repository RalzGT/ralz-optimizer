import concurrent.futures
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import winreg
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import psutil

from src.core.catalogs import BLOATWARE_ITEMS, PRIVACY_TWEAKS, WINDOWS_SERVICES, WINGET_APPS


class _SHQUERYRBINFO64(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("i64Size", ctypes.c_longlong),
        ("i64NumItems", ctypes.c_longlong),
    ]


class _SHQUERYRBINFO32(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("i64Size", ctypes.c_longlong),
        ("i64NumItems", ctypes.c_longlong),
    ]


class SystemScanner:
    """Read-only diagnostic engine for Windows 11/10."""

    def __init__(self):
        self.temp_dir = os.environ.get("TEMP", "")
        self.local_app_data = os.environ.get("LOCALAPPDATA", "")

    def _walk_dir_stats(self, root_dir: str, max_files: int = 30000) -> Tuple[int, int]:
        total_bytes = 0
        total_files = 0
        stack = [root_dir]

        while stack and total_files < max_files:
            current = stack.pop()
            try:
                with os.scandir(current) as it:
                    for entry in it:
                        try:
                            if entry.is_symlink():
                                continue
                            if entry.is_file(follow_symlinks=False):
                                total_bytes += entry.stat(follow_symlinks=False).st_size
                                total_files += 1
                                if total_files >= max_files:
                                    break
                            elif entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                        except OSError:
                            continue
            except OSError:
                continue

        return total_bytes, total_files

    def scan_temp_files(self) -> Dict[str, Any]:
        temp_bytes, temp_count = (0, 0)
        if self.temp_dir and os.path.isdir(self.temp_dir):
            temp_bytes, temp_count = self._walk_dir_stats(self.temp_dir)

        thumb_bytes = 0
        thumb_count = 0
        if self.local_app_data:
            explorer_path = Path(self.local_app_data) / "Microsoft" / "Windows" / "Explorer"
            if explorer_path.exists():
                try:
                    for db_file in explorer_path.glob("thumbcache_*.db"):
                        try:
                            thumb_bytes += db_file.stat().st_size
                            thumb_count += 1
                        except OSError:
                            continue
                except OSError:
                    pass

        return {
            "temp_mb": round(temp_bytes / (1024 * 1024), 2),
            "temp_count": temp_count,
            "thumbcache_mb": round(thumb_bytes / (1024 * 1024), 2),
            "thumbcache_count": thumb_count,
        }

    def scan_recycle_bin(self) -> Dict[str, Any]:
        structs = [_SHQUERYRBINFO64, _SHQUERYRBINFO32] if sys.maxsize > 2 ** 32 else [_SHQUERYRBINFO32, _SHQUERYRBINFO64]
        try:
            shell32 = ctypes.windll.shell32
            for cls in structs:
                info = cls()
                info.cbSize = ctypes.sizeof(cls)
                hr = shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
                if hr == 0:
                    mb = max(0.0, info.i64Size / (1024 * 1024))
                    count = max(0, int(info.i64NumItems))
                    return {"recycle_mb": round(mb, 2), "recycle_count": count}
        except Exception:
            pass
        return {"recycle_mb": 0.0, "recycle_count": 0}

    def scan_hibernation(self) -> Dict[str, Any]:
        status = "Disabled"
        hiber_size_gb = None

        try:
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\Power",
                0,
                winreg.KEY_READ,
            ) as key:
                value, _ = winreg.QueryValueEx(key, "HibernateEnabled")
                status = "Enabled" if int(value) == 1 else "Disabled"
        except Exception:
            pass

        sys_drive = os.environ.get("SystemDrive", "C:")
        hiber_path = Path(f"{sys_drive}/hiberfil.sys")
        try:
            if hiber_path.exists():
                hiber_size_gb = round(hiber_path.stat().st_size / (1024 ** 3), 2)
        except Exception:
            pass

        return {"hibernation_status": status, "hiberfil_size_gb": hiber_size_gb}

    def scan_power_and_sleep(self) -> Dict[str, Any]:
        results: Dict[str, Any] = {
            "active_scheme": None,
            "available_schemes": [],
            "sleep_settings": {
                "ac_timeout": "Desconocido",
                "dc_timeout": "Desconocido",
                "ac_minutes": 0,
                "dc_minutes": 30,
            },
        }
        guid_re = r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
        active_guid = None

        try:
            res_act = subprocess.run(
                ["powercfg", "/getactivescheme"],
                stdin=subprocess.DEVNULL,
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
                stdin=subprocess.DEVNULL,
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
                        results["available_schemes"].append(
                            {"name": name, "guid": guid, "active": is_active}
                        )
                        if is_active:
                            results["active_scheme"] = {"name": name, "guid": guid}

            if not results["active_scheme"] and results["available_schemes"]:
                first = results["available_schemes"][0]
                results["active_scheme"] = {"name": first["name"], "guid": first["guid"]}

            res_sleep = subprocess.run(
                ["powercfg", "/query", "SCHEME_CURRENT", "SUB_SLEEP", "STANDBYIDLE"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if res_sleep.returncode == 0:
                hex_vals = re.findall(r"0x([0-9a-fA-F]{8})", res_sleep.stdout)
                if len(hex_vals) >= 2:
                    ac_min = int(hex_vals[-2], 16) // 60
                    dc_min = int(hex_vals[-1], 16) // 60
                    results["sleep_settings"]["ac_minutes"] = ac_min
                    results["sleep_settings"]["dc_minutes"] = dc_min
                    results["sleep_settings"]["ac_timeout"] = "Nunca" if ac_min == 0 else f"{ac_min} min"
                    results["sleep_settings"]["dc_timeout"] = "Nunca" if dc_min == 0 else f"{dc_min} min"
        except Exception:
            pass

        return results

    def scan_visual_and_gaming(self) -> Dict[str, Any]:
        enable_transparency = True
        min_animate = True
        auto_game_mode = True

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                0,
                winreg.KEY_READ,
            ) as key:
                val, _ = winreg.QueryValueEx(key, "EnableTransparency")
                enable_transparency = int(val) != 0
        except Exception:
            pass

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Control Panel\Desktop\WindowMetrics",
                0,
                winreg.KEY_READ,
            ) as key:
                val, _ = winreg.QueryValueEx(key, "MinAnimate")
                min_animate = str(val).strip() != "0"
        except Exception:
            pass

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\GameBar",
                0,
                winreg.KEY_READ,
            ) as key:
                val, _ = winreg.QueryValueEx(key, "AutoGameModeEnabled")
                auto_game_mode = int(val) != 0
        except Exception:
            pass

        return {
            "enable_transparency": enable_transparency,
            "min_animate": min_animate,
            "auto_game_mode_enabled": auto_game_mode,
        }

    def _read_startup_approved_map(self, hive, subkey: str) -> Dict[str, bool]:
        approved: Dict[str, bool] = {}
        try:
            with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                i = 0
                while True:
                    try:
                        name, data, _ = winreg.EnumValue(key, i)
                        if isinstance(data, (bytes, bytearray)) and len(data) >= 1:
                            approved[name.lower()] = (data[0] & 1) == 0
                        i += 1
                    except OSError:
                        break
        except Exception:
            pass
        return approved

    def scan_startup_apps(self) -> List[Dict[str, Any]]:
        apps: List[Dict[str, Any]] = []
        hkcu_approved = self._read_startup_approved_map(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
        )
        hklm_approved = self._read_startup_approved_map(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
        )
        folder_approved = self._read_startup_approved_map(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder",
        )

        for hive, subkey, src, app_map in [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKCU", hkcu_approved),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKLM", hklm_approved),
        ]:
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                    i = 0
                    while True:
                        try:
                            name, command, _ = winreg.EnumValue(key, i)
                            if name and name.lower() != "desktop.ini":
                                apps.append(
                                    {
                                        "name": name,
                                        "command": str(command),
                                        "enabled": app_map.get(name.lower(), True),
                                        "source": src,
                                    }
                                )
                            i += 1
                        except OSError:
                            break
            except Exception:
                pass

        try:
            startup_path = (
                Path(os.environ.get("APPDATA", ""))
                / "Microsoft"
                / "Windows"
                / "Start Menu"
                / "Programs"
                / "Startup"
            )
            if startup_path.exists():
                for entry in startup_path.iterdir():
                    if entry.is_file() and entry.name.lower() != "desktop.ini":
                        apps.append(
                            {
                                "name": entry.name,
                                "command": str(entry.resolve()),
                                "enabled": folder_approved.get(entry.name.lower(), True),
                                "source": "Carpeta Inicio",
                            }
                        )
        except Exception:
            pass

        return apps

    def scan_top_processes(self, limit: int = 5) -> List[Dict[str, Any]]:
        grouped: Dict[str, Dict[str, Any]] = {}
        total_ram = max(1, psutil.virtual_memory().total)
        ignored = {"system idle process", "system", "registry", "memcompression"}

        try:
            for proc in psutil.process_iter(["name", "memory_info"]):
                try:
                    info = proc.info
                    name = (info.get("name") or "").strip()
                    mem_info = info.get("memory_info")
                    if not name or name.lower() in ignored or mem_info is None:
                        continue
                    rss = int(getattr(mem_info, "rss", 0))
                    bucket = grouped.setdefault(name, {"name": name, "instances": 0, "rss": 0})
                    bucket["instances"] += 1
                    bucket["rss"] += rss
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue
        except Exception:
            return []

        ranked = sorted(grouped.values(), key=lambda x: x["rss"], reverse=True)[:limit]
        return [
            {
                "name": item["name"],
                "instances": item["instances"],
                "ram_mb": round(item["rss"] / (1024 * 1024), 1),
                "ram_percent": round((item["rss"] / total_ram) * 100.0, 1),
            }
            for item in ranked
        ]

    def scan_privacy_tweaks(self) -> Dict[str, Dict[str, Any]]:
        """Checks current registry state of each curated privacy/telemetry policy (read-only)."""
        out: Dict[str, Dict[str, Any]] = {}
        for item in PRIVACY_TWEAKS:
            hive = winreg.HKEY_LOCAL_MACHINE if item["hive"] == "HKLM" else winreg.HKEY_CURRENT_USER
            cur_val = None
            try:
                with winreg.OpenKey(hive, item["reg_path"], 0, winreg.KEY_READ) as key:
                    val, _ = winreg.QueryValueEx(key, item["reg_value"])
                    cur_val = int(val)
            except Exception:
                cur_val = None

            is_optimized = cur_val == int(item["optimized_val"])
            out[item["id"]] = {
                "raw_value": cur_val,
                "optimized": is_optimized,
            }
        return out

    def scan_services(self) -> Dict[str, Dict[str, Any]]:
        """Reads current status and startup type of optional Windows services via psutil (read-only)."""
        out: Dict[str, Dict[str, Any]] = {}
        for item in WINDOWS_SERVICES:
            sname = item["name"]
            try:
                svc = psutil.win_service_get(sname)
                info = svc.as_dict()
                status = str(info.get("status", "stopped")).lower()
                start_type = str(info.get("start_type", "manual")).lower()
                out[sname] = {
                    "exists": True,
                    "status": status,
                    "start_type": start_type,
                    "disabled": start_type == "disabled",
                }
            except Exception:
                out[sname] = {
                    "exists": False,
                    "status": "not_found",
                    "start_type": "not_found",
                    "disabled": True,
                }
        return out

    def scan_bloatware(self) -> Dict[str, bool]:
        """Detects which bloatware packages, OneDrive, and Edge are currently installed (read-only)."""
        appx_names_lower = ""
        try:
            res = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "Get-AppxPackage | Select-Object -ExpandProperty Name",
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=12,
            )
            if res.returncode == 0:
                appx_names_lower = res.stdout.lower()
        except Exception:
            pass

        onedrive_paths = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "OneDrive" / "OneDrive.exe",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft OneDrive" / "OneDrive.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft OneDrive" / "OneDrive.exe",
        ]
        onedrive_present = any(p.exists() for p in onedrive_paths)

        edge_paths = [
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
            / "Microsoft"
            / "Edge"
            / "Application"
            / "msedge.exe",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            / "Microsoft"
            / "Edge"
            / "Application"
            / "msedge.exe",
        ]
        edge_present = any(p.exists() for p in edge_paths)

        detected: Dict[str, bool] = {}
        for item in BLOATWARE_ITEMS:
            kind = item["kind"]
            if kind == "onedrive":
                detected[item["id"]] = onedrive_present
            elif kind == "edge":
                detected[item["id"]] = edge_present
            else:
                detected[item["id"]] = any(tok.lower() in appx_names_lower for tok in item["detect_tokens"])

        return detected

    def _read_registry_uninstall_text(self) -> str:
        names: List[str] = []
        roots = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for hive, path in roots:
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as key:
                    i = 0
                    while True:
                        try:
                            sub_name = winreg.EnumKey(key, i)
                            names.append(sub_name.lower())
                            try:
                                with winreg.OpenKey(key, sub_name, 0, winreg.KEY_READ) as sk:
                                    disp, _ = winreg.QueryValueEx(sk, "DisplayName")
                                    if disp:
                                        names.append(str(disp).lower())
                            except OSError:
                                pass
                            i += 1
                        except OSError:
                            break
            except Exception:
                continue
        return "\n".join(names)

    def scan_installed_winget_apps(self) -> Dict[str, Any]:
        """Detects winget availability and which catalog apps are already installed (read-only)."""
        winget_path = shutil.which("winget")
        winget_available = winget_path is not None
        corpus = self._read_registry_uninstall_text()

        if winget_available:
            try:
                res = subprocess.run(
                    [
                        winget_path,
                        "list",
                        "--accept-source-agreements",
                        "--disable-interactivity",
                    ],
                    stdin=subprocess.DEVNULL,
                capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=12,
                )
                if res.returncode == 0 and res.stdout:
                    corpus += "\n" + res.stdout.lower()
            except Exception:
                pass

        installed_ids: Set[str] = set()
        for app in WINGET_APPS:
            pkg_id = app["id"]
            short_name = app["name"].lower().replace(" browser", "").replace(" search", "")
            if pkg_id.lower() in corpus or short_name in corpus:
                installed_ids.add(pkg_id)

        return {
            "winget_available": winget_available,
            "installed_ids": sorted(installed_ids),
        }

    def scan_all(self) -> Dict[str, Any]:
        """Executes all read-only diagnostic sensors concurrently for snappy startup."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            f_power = pool.submit(self.scan_power_and_sleep)
            f_bloat = pool.submit(self.scan_bloatware)
            f_winget = pool.submit(self.scan_installed_winget_apps)
            f_temp = pool.submit(self.scan_temp_files)

            recycle_bin = self.scan_recycle_bin()
            hibernation = self.scan_hibernation()
            visual_gaming = self.scan_visual_and_gaming()
            startup_apps = self.scan_startup_apps()
            top_processes = self.scan_top_processes(limit=5)
            privacy_tweaks = self.scan_privacy_tweaks()
            services = self.scan_services()

            return {
                "temp_files": f_temp.result(),
                "recycle_bin": recycle_bin,
                "hibernation": hibernation,
                "power_and_sleep": f_power.result(),
                "visual_and_gaming": visual_gaming,
                "startup_apps": startup_apps,
                "top_processes": top_processes,
                "privacy_tweaks": privacy_tweaks,
                "services": services,
                "bloatware": f_bloat.result(),
                "winget": f_winget.result(),
            }


if __name__ == "__main__":
    scanner = SystemScanner()
    print(json.dumps(scanner.scan_all(), indent=2, ensure_ascii=False))