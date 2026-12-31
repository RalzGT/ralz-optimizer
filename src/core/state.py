import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.catalogs import (
    PRIVACY_TWEAKS,
    WINDOWS_SERVICES,
    build_service_disable_cmd,
    build_service_restore_cmd,
)
from src.utils.logger import logger


def build_startup_approved_cmd(name: str, source: str, enable: bool) -> str:
    hex_data = "020000000000000000000000" if enable else "030000000000000000000000"
    safe_name = name.replace('"', "")
    if source == "HKLM":
        reg_path = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
    elif source == "Carpeta Inicio":
        reg_path = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"
    else:
        reg_path = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
    return rf'reg add "{reg_path}" /v "{safe_name}" /t REG_BINARY /d {hex_data} /f'


class StateManager:
    """Persists system configuration snapshots locally in backups/ for 1-click reversion."""

    def __init__(self, backup_dir: Optional[Path] = None):
        root = Path(__file__).resolve().parents[2]
        self.backup_dir = backup_dir or (root / "backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.original_path = self.backup_dir / "original_state.json"
        self.latest_path = self.backup_dir / "saved_state.json"

    def _extract_payload(self, scan_results: Dict[str, Any], label: str) -> Dict[str, Any]:
        ps = scan_results.get("power_and_sleep", {})
        active_scheme = ps.get("active_scheme") or {}
        sleep_cfg = ps.get("sleep_settings", {})
        hib = scan_results.get("hibernation", {})
        vg = scan_results.get("visual_and_gaming", {})
        apps = scan_results.get("startup_apps", [])
        services = scan_results.get("services", {})
        privacy = scan_results.get("privacy_tweaks", {})

        svc_snapshot: Dict[str, str] = {}
        for sname, sdata in services.items():
            if sdata.get("exists"):
                svc_snapshot[sname] = str(sdata.get("start_type", "manual"))

        priv_snapshot: Dict[str, bool] = {
            pid: bool(pdata.get("optimized", False))
            for pid, pdata in privacy.items()
        }

        return {
            "label": label,
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "saved_time_short": datetime.now().strftime("%H:%M"),
            "power_scheme": {
                "name": active_scheme.get("name"),
                "guid": active_scheme.get("guid"),
            },
            "sleep_minutes": {
                "ac": int(sleep_cfg.get("ac_minutes", 0)),
                "dc": int(sleep_cfg.get("dc_minutes", 30)),
            },
            "hibernation_enabled": hib.get("hibernation_status") == "Enabled",
            "visual_and_gaming": {
                "enable_transparency": bool(vg.get("enable_transparency", True)),
                "min_animate": bool(vg.get("min_animate", True)),
                "auto_game_mode_enabled": bool(vg.get("auto_game_mode_enabled", True)),
            },
            "startup_apps": [
                {
                    "name": a.get("name"),
                    "source": a.get("source"),
                    "enabled": bool(a.get("enabled", True)),
                }
                for a in apps
                if a.get("name")
            ],
            "services": svc_snapshot,
            "privacy_tweaks": priv_snapshot,
        }

    def ensure_initial_snapshot(self, scan_results: Dict[str, Any]) -> Dict[str, Any]:
        """Creates baseline snapshot once, or enriches v0.4 snapshot with newly added service/privacy fields."""
        fresh = self._extract_payload(scan_results, label="Línea Base Inicial")
        if self.original_path.exists():
            try:
                existing = json.loads(self.original_path.read_text(encoding="utf-8"))
                updated = False
                for new_key in ("services", "privacy_tweaks"):
                    if new_key not in existing and fresh.get(new_key):
                        existing[new_key] = fresh[new_key]
                        updated = True
                if updated:
                    self.original_path.write_text(
                        json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8"
                    )
                return existing
            except Exception:
                pass

        self.original_path.write_text(json.dumps(fresh, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info(f"Initial baseline snapshot saved at {self.original_path}")
        return fresh

    def save_manual_snapshot(self, scan_results: Dict[str, Any]) -> Dict[str, Any]:
        payload = self._extract_payload(scan_results, label="Snapshot Manual")
        self.latest_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        if not self.original_path.exists():
            self.original_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info(f"Manual snapshot saved at {self.latest_path}")
        return payload

    def load_active_snapshot(self) -> Optional[Dict[str, Any]]:
        target = self.latest_path if self.latest_path.exists() else self.original_path
        if not target.exists():
            return None
        try:
            return json.loads(target.read_text(encoding="utf-8"))
        except Exception:
            return None

    def build_revert_actions(
        self,
        current_scan: Optional[Dict[str, Any]] = None,
        include_unchanged_admin: bool = True,
    ) -> List[Dict[str, Any]]:
        snap = self.load_active_snapshot()
        if not snap:
            return []

        actions: List[Dict[str, Any]] = []
        scheme = snap.get("power_scheme") or {}
        guid = scheme.get("guid")
        sname = scheme.get("name") or "Original"
        if guid:
            actions.append(
                {
                    "category": "REVERTIR",
                    "description": f"Restaurar plan '{sname}'",
                    "command": f"powercfg /setactive {guid}",
                    "requires_admin": False,
                }
            )

        sleep_m = snap.get("sleep_minutes") or {}
        ac_min = int(sleep_m.get("ac", 0))
        dc_min = int(sleep_m.get("dc", 30))
        actions.append(
            {
                "category": "REVERTIR",
                "description": f"Restaurar suspensión CA ({'Nunca' if ac_min == 0 else f'{ac_min} min'})",
                "command": f"powercfg /change standby-timeout-ac {ac_min}",
                "requires_admin": False,
            }
        )
        actions.append(
            {
                "category": "REVERTIR",
                "description": f"Restaurar suspensión CC ({'Nunca' if dc_min == 0 else f'{dc_min} min'})",
                "command": f"powercfg /change standby-timeout-dc {dc_min}",
                "requires_admin": False,
            }
        )

        hib_target = bool(snap.get("hibernation_enabled", False))
        cur_hib = (current_scan or {}).get("hibernation", {}).get("hibernation_status") == "Enabled"
        if include_unchanged_admin or (hib_target != cur_hib):
            actions.append(
                {
                    "category": "REVERTIR",
                    "description": f"Restaurar hibernación ({'Activada' if hib_target else 'Desactivada'})",
                    "command": f"powercfg /hibernate {'on' if hib_target else 'off'}",
                    "requires_admin": True,
                }
            )

        vg = snap.get("visual_and_gaming") or {}
        tr = 1 if vg.get("enable_transparency", True) else 0
        an = "1" if vg.get("min_animate", True) else "0"
        gm = 1 if vg.get("auto_game_mode_enabled", True) else 0

        actions.append(
            {
                "category": "REVERTIR",
                "description": f"Restaurar transparencias ({'Activadas' if tr else 'Desactivadas'})",
                "command": rf'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize" /v EnableTransparency /t REG_DWORD /d {tr} /f',
                "requires_admin": False,
            }
        )
        actions.append(
            {
                "category": "REVERTIR",
                "description": f"Restaurar animaciones ({'Activadas' if an == '1' else 'Desactivadas'})",
                "command": rf'reg add "HKCU\Control Panel\Desktop\WindowMetrics" /v MinAnimate /t REG_SZ /d "{an}" /f',
                "requires_admin": False,
            }
        )
        actions.append(
            {
                "category": "REVERTIR",
                "description": f"Restaurar Modo Juego ({'Activado' if gm else 'Desactivado'})",
                "command": rf'reg add "HKCU\Software\Microsoft\GameBar" /v AutoGameModeEnabled /t REG_DWORD /d {gm} /f',
                "requires_admin": False,
            }
        )

        # Privacy Tweaks rollback
        saved_priv = snap.get("privacy_tweaks") or {}
        cur_priv = (current_scan or {}).get("privacy_tweaks") or {}
        for item in PRIVACY_TWEAKS:
            pid = item["id"]
            if pid not in saved_priv:
                continue
            was_opt = bool(saved_priv[pid])
            now_opt = bool(cur_priv.get(pid, {}).get("optimized", was_opt))
            needs_adm = bool(item["requires_admin"])
            if (not needs_adm) or include_unchanged_admin or (was_opt != now_opt):
                cmd = item["apply_cmd"] if was_opt else item["restore_cmd"]
                actions.append(
                    {
                        "category": "REVERTIR",
                        "description": f"Restaurar política '{item['title']}'",
                        "command": cmd,
                        "requires_admin": needs_adm,
                    }
                )

        # Services rollback
        saved_svcs = snap.get("services") or {}
        cur_svcs = (current_scan or {}).get("services") or {}
        valid_svc_names = {s["name"] for s in WINDOWS_SERVICES}
        for sname, orig_start in saved_svcs.items():
            if sname not in valid_svc_names:
                continue
            cur_start = str(cur_svcs.get(sname, {}).get("start_type", orig_start)).lower()
            if include_unchanged_admin or (cur_start != str(orig_start).lower()):
                cmd = (
                    build_service_disable_cmd(sname)
                    if str(orig_start).lower() == "disabled"
                    else build_service_restore_cmd(sname, orig_start)
                )
                actions.append(
                    {
                        "category": "REVERTIR",
                        "description": f"Restaurar servicio '{sname}' ({orig_start})",
                        "command": cmd,
                        "requires_admin": True,
                    }
                )

        # Startup apps rollback
        cur_startup_map = {
            (a.get("name"), a.get("source")): bool(a.get("enabled", True))
            for a in (current_scan or {}).get("startup_apps", [])
        }
        for app in snap.get("startup_apps", []):
            nm = app.get("name")
            src = app.get("source", "HKCU")
            en = bool(app.get("enabled", True))
            if not nm:
                continue
            needs_adm = src == "HKLM"
            cur_en = cur_startup_map.get((nm, src), en)
            if (not needs_adm) or include_unchanged_admin or (cur_en != en):
                actions.append(
                    {
                        "category": "REVERTIR",
                        "description": f"Restaurar inicio '{nm}' -> {'Habilitado' if en else 'Deshabilitado'}",
                        "command": build_startup_approved_cmd(nm, src, en),
                        "requires_admin": needs_adm,
                    }
                )

        return actions