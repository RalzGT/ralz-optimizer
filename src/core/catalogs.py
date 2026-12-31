from typing import Any, Dict, FrozenSet, List

PRIVACY_TWEAKS: List[Dict[str, Any]] = [
    {
        "id": "advertising_id",
        "title": "Bloquear ID de Publicidad y Rastreo de Aplicaciones",
        "what_it_does": "Windows asigna un identificador único a tu cuenta para perfilar anuncios dentro de apps.",
        "impact": "Reduce anuncios personalizados sin afectar el rendimiento ni funciones del sistema.",
        "risk": "bajo",
        "hive": "HKCU",
        "reg_path": r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
        "reg_value": "Enabled",
        "optimized_val": 0,
        "apply_cmd": r'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo" /v Enabled /t REG_DWORD /d 0 /f',
        "restore_cmd": r'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo" /v Enabled /t REG_DWORD /d 1 /f',
        "requires_admin": False,
    },
    {
        "id": "bing_start_search",
        "title": "Desactivar Búsqueda Web de Bing en el Menú Inicio",
        "what_it_does": "Envía cada pulsación del buscador de Windows a Bing para mostrar resultados de internet.",
        "impact": "El menú Inicio responde mucho más rápido y busca únicamente tus archivos y programas locales.",
        "risk": "bajo",
        "hive": "HKCU",
        "reg_path": r"Software\Policies\Microsoft\Windows\Explorer",
        "reg_value": "DisableSearchBoxSuggestions",
        "optimized_val": 1,
        "apply_cmd": r'reg add "HKCU\Software\Policies\Microsoft\Windows\Explorer" /v DisableSearchBoxSuggestions /t REG_DWORD /d 1 /f',
        "restore_cmd": r'reg delete "HKCU\Software\Policies\Microsoft\Windows\Explorer" /v DisableSearchBoxSuggestions /f',
        "requires_admin": False,
    },
    {
        "id": "start_suggestions",
        "title": "Ocultar Sugerencias y Apps Promocionadas en Inicio",
        "what_it_does": "Descarga recomendaciones comerciales y accesos sugeridos silenciosamente en el menú Inicio.",
        "impact": "Mantiene el menú Inicio limpio y evita descargas promocionales en segundo plano.",
        "risk": "bajo",
        "hive": "HKCU",
        "reg_path": r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
        "reg_value": "SubscribedContent-338388Enabled",
        "optimized_val": 0,
        "apply_cmd": r'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SubscribedContent-338388Enabled /t REG_DWORD /d 0 /f',
        "restore_cmd": r'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SubscribedContent-338388Enabled /t REG_DWORD /d 1 /f',
        "requires_admin": False,
    },
    {
        "id": "allow_telemetry",
        "title": "Reducir Telemetría de Diagnóstico de Windows al Mínimo",
        "what_it_does": "Limita por política de sistema el nivel de recolección de diagnósticos enviados a Microsoft.",
        "impact": "Disminuye tráfico y escritura en segundo plano; puede deshabilitar compilaciones de Windows Insider.",
        "risk": "bajo",
        "hive": "HKLM",
        "reg_path": r"SOFTWARE\Policies\Microsoft\Windows\DataCollection",
        "reg_value": "AllowTelemetry",
        "optimized_val": 0,
        "apply_cmd": r'reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection" /v AllowTelemetry /t REG_DWORD /d 0 /f',
        "restore_cmd": r'reg delete "HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection" /v AllowTelemetry /f',
        "requires_admin": True,
    },
    {
        "id": "activity_history",
        "title": "Desactivar Historial de Actividad en la Nube",
        "what_it_does": "Registra las aplicaciones, documentos y sitios abiertos para sincronizarlos con tu cuenta Microsoft.",
        "impact": "Mejora tu privacidad local; el historial reciente entre distintos dispositivos dejará de sincronizarse.",
        "risk": "bajo",
        "hive": "HKLM",
        "reg_path": r"SOFTWARE\Policies\Microsoft\Windows\System",
        "reg_value": "PublishUserActivities",
        "optimized_val": 0,
        "apply_cmd": r'reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\System" /v PublishUserActivities /t REG_DWORD /d 0 /f',
        "restore_cmd": r'reg delete "HKLM\SOFTWARE\Policies\Microsoft\Windows\System" /v PublishUserActivities /f',
        "requires_admin": True,
    },
]


WINDOWS_SERVICES: List[Dict[str, Any]] = [
    {
        "name": "DiagTrack",
        "title": "Experiencias del Usuario Conectado y Telemetría (DiagTrack)",
        "what_it_does": "Servicio principal que recopila telemetría de uso y diagnósticos continuos en segundo plano.",
        "impact": "Libera CPU, disco y red sin afectar programas cotidianos. En equipos Insider puede pedir reactivarse.",
        "risk": "bajo",
        "default_start": "Automatic",
    },
    {
        "name": "dmwappushservice",
        "title": "Enrutamiento de Mensajes Push WAP (dmwappushservice)",
        "what_it_does": "Canal auxiliar utilizado para enrutar paquetes de telemetría y gestión remota.",
        "impact": "Sin impacto en PCs personales; solo se requiere en equipos corporativos administrados por MDM/Intune.",
        "risk": "bajo",
        "default_start": "Manual",
    },
    {
        "name": "MapsBroker",
        "title": "Administrador de Mapas Descargados (MapsBroker)",
        "what_it_does": "Comprueba y descarga actualizaciones de mapas sin conexión en segundo plano.",
        "impact": "Ahorra recursos si usas Google Maps en navegador; desactiva mapas offline en la app Mapas de Windows.",
        "risk": "bajo",
        "default_start": "Automatic",
    },
    {
        "name": "Fax",
        "title": "Servicio Heredado de Fax (Fax)",
        "what_it_does": "Mantiene soporte antiguo para envío y recepción de faxes mediante módem telefónico.",
        "impact": "Ningún efecto negativo salvo que conectes una máquina o módem físico de fax.",
        "risk": "bajo",
        "default_start": "Manual",
    },
    {
        "name": "wisvc",
        "title": "Servicio Windows Insider (wisvc)",
        "what_it_does": "Gestiona la inscripción y telemetría adicional del programa beta Windows Insider.",
        "impact": "Seguro de apagar en instalaciones estables; impide descargar versiones preliminares Insider.",
        "risk": "bajo",
        "default_start": "Manual",
    },
    {
        "name": "lfsvc",
        "title": "Servicio de Geolocalización (lfsvc)",
        "what_it_does": "Monitorea la ubicación geográfica aproximada del equipo para aplicaciones de Windows.",
        "impact": "Widgets del clima o mapas locales pedirán que escribas tu ciudad manualmente.",
        "risk": "bajo",
        "default_start": "Manual",
    },
    {
        "name": "SysMain",
        "title": "SysMain / Superfetch (SysMain)",
        "what_it_does": "Analiza patrones de uso y precarga programas frecuentes en la memoria RAM.",
        "impact": "En SSD NVMe rápidos suele reducir picos de disco/RAM; si usas disco duro mecánico (HDD) déjalo activo.",
        "risk": "medio",
        "default_start": "Automatic",
    },
    {
        "name": "WSearch",
        "title": "Indexador de Windows Search (WSearch)",
        "what_it_does": "Indexa constantemente archivos y correos en disco para acelerar búsquedas del Explorador.",
        "impact": "Reduce lecturas en disco, pero buscar archivos desde Inicio será más lento (se recomienda instalar Everything).",
        "risk": "medio",
        "default_start": "Automatic",
    },
    {
        "name": "Spooler",
        "title": "Cola de Impresión (Print Spooler)",
        "what_it_does": "Administra trabajos de impresión locales, en red y exportación mediante 'Microsoft Print to PDF'.",
        "impact": "Ahorra memoria si jamás imprimes, pero NO podrás usar impresoras físicas ni 'Print to PDF' mientras esté apagado.",
        "risk": "medio",
        "default_start": "Automatic",
    },
    {
        "name": "XblAuthManager",
        "title": "Autenticación de Xbox Live (XblAuthManager)",
        "what_it_does": "Gestiona el inicio de sesión y logros de Xbox Network en Windows.",
        "impact": "Útil si solo juegas en Steam/Epic; si usas PC Game Pass, Minecraft o Forza no podrás iniciar sesión.",
        "risk": "medio",
        "default_start": "Manual",
    },
]


BLOATWARE_ITEMS: List[Dict[str, Any]] = [
    {
        "id": "cortana",
        "title": "Cortana (Asistente Heredado)",
        "what_it_does": "Paquete UWP del antiguo asistente por voz preinstalado en Windows.",
        "impact": "Libera espacio sin afectar la búsqueda del sistema. Reinstalable desde Microsoft Store.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Microsoft.549981C3F5F10"],
        "command": 'Get-AppxPackage "*Microsoft.549981C3F5F10*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "msn_news_weather",
        "title": "Noticias, Clima y Finanzas de MSN (Bing Apps)",
        "what_it_does": "Aplicaciones preinstaladas de noticias, bolsa y pronóstico meteorológico de MSN.",
        "impact": "Elimina procesos de actualización de feeds; el widget del clima en la barra de tareas puede quedar vacío.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Microsoft.BingNews", "Microsoft.BingWeather", "Microsoft.BingFinance"],
        "command": 'Get-AppxPackage "*Microsoft.Bing*" | Where-Object {$_.Name -notlike "*Search*"} | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "solitaire",
        "title": "Microsoft Solitaire & Casual Games",
        "what_it_does": "Colección de juegos casuales preinstalados con anuncios integrados.",
        "impact": "Sin impacto en el sistema operativo.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Microsoft.MicrosoftSolitaireCollection"],
        "command": 'Get-AppxPackage "*MicrosoftSolitaireCollection*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "clipchamp",
        "title": "Microsoft Clipchamp",
        "what_it_does": "Editor de video basado en web incluido de fábrica en Windows 11.",
        "impact": "Ningún efecto en reproducción multimedia; puedes volver a bajarlo desde la Store si lo necesitas.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Clipchamp.Clipchamp"],
        "command": 'Get-AppxPackage "*Clipchamp*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "feedback_tips",
        "title": "Centro de Opiniones y Consejos de Windows",
        "what_it_does": "Apps Feedback Hub y Tips para enviar encuestas y mostrar tutoriales básicos.",
        "impact": "Sin impacto en uso normal; ya no podrás enviar reportes mediante la app Feedback Hub.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Microsoft.WindowsFeedbackHub", "Microsoft.Getstarted"],
        "command": 'Get-AppxPackage "*WindowsFeedbackHub*", "*Microsoft.Getstarted*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "maps_mixed_reality",
        "title": "Mapas de Windows y Portal de Realidad Mixta",
        "what_it_does": "Visor de mapas UWP y entorno heredado para cascos Windows Mixed Reality.",
        "impact": "Ninguno salvo que utilices visores VR antiguos compatibles con Mixed Reality.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Microsoft.WindowsMaps", "Microsoft.MixedReality.Portal"],
        "command": 'Get-AppxPackage "*WindowsMaps*", "*MixedReality.Portal*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "copilot_app",
        "title": "Microsoft Copilot (Aplicación Preinstalada)",
        "what_it_does": "Cliente empaquetado del asistente IA Copilot integrado en la barra de Windows.",
        "impact": "Quita la app local de Copilot sin afectar el sistema ni el acceso vía navegador web.",
        "risk": "bajo",
        "kind": "appx",
        "detect_tokens": ["Microsoft.Copilot", "Microsoft.Windows.Ai.Copilot.Provider"],
        "command": 'Get-AppxPackage "*Microsoft.Copilot*", "*Ai.Copilot.Provider*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "phone_link",
        "title": "Enlace Móvil (Microsoft Phone Link)",
        "what_it_does": "Sincroniza llamadas, fotos y notificaciones de tu teléfono en segundo plano.",
        "impact": "Ahorra RAM permanente si no conectas tu celular a Windows; si lo usas, déjalo instalado.",
        "risk": "medio",
        "kind": "appx",
        "detect_tokens": ["Microsoft.YourPhone"],
        "command": 'Get-AppxPackage "*Microsoft.YourPhone*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "xbox_overlays",
        "title": "Apps de Xbox y Superposición Game Bar",
        "what_it_does": "Aplicación Xbox y overlay de captura/chat (Win+G) que corren junto a los juegos.",
        "impact": "Reduce procesos si solo juegas en Steam; NO lo quites si usas PC Game Pass o grabación Win+G.",
        "risk": "medio",
        "kind": "appx",
        "detect_tokens": ["Microsoft.GamingApp", "Microsoft.XboxGamingOverlay", "Microsoft.XboxApp"],
        "command": 'Get-AppxPackage "*Microsoft.GamingApp*", "*XboxGamingOverlay*", "*Microsoft.XboxApp*" | Remove-AppxPackage -ErrorAction SilentlyContinue',
        "requires_admin": False,
    },
    {
        "id": "onedrive",
        "title": "Microsoft OneDrive (Sincronización en la Nube)",
        "what_it_does": "Cliente Win32 que respalda continuamente Escritorio, Documentos e Imágenes en la nube.",
        "impact": "Elimina su consumo de red/CPU al iniciar, pero tus carpetas locales dejarán de sincronizarse con OneDrive.",
        "risk": "medio",
        "kind": "onedrive",
        "detect_tokens": ["OneDrive"],
        "command": 'winget uninstall --id "Microsoft.OneDrive" -e --silent --accept-source-agreements',
        "requires_admin": False,
    },
    {
        "id": "microsoft_edge",
        "title": "Microsoft Edge (Navegador · Conserva WebView2)",
        "what_it_does": "Desinstala el navegador Microsoft Edge protegiendo el motor Edge WebView2 que requieren otras apps.",
        "impact": "Asegúrate de tener otro navegador instalado (ej. Vivaldi/Firefox). Enlaces microsoft-edge:// dejarán de abrir y Windows Update podría reinstalarlo en parches mayores.",
        "risk": "alto",
        "kind": "edge",
        "detect_tokens": ["msedge.exe"],
        "command": 'winget uninstall --id "Microsoft.Edge" -e --silent --accept-source-agreements',
        "requires_admin": True,
    },
]


WINGET_APPS: List[Dict[str, str]] = [
    # Navegadores
    {
        "id": "Vivaldi.Vivaldi",
        "name": "Vivaldi Browser",
        "category": "Navegadores",
        "desc": "Navegador rápido y muy personalizable con gestión avanzada de pestañas y sin rastreo intrusivo.",
    },
    {
        "id": "Brave.Brave",
        "name": "Brave Browser",
        "category": "Navegadores",
        "desc": "Basado en Chromium con bloqueador nativo de anuncios, rastreadores y huellas digitales.",
    },
    {
        "id": "Mozilla.Firefox",
        "name": "Mozilla Firefox",
        "category": "Navegadores",
        "desc": "Navegador independiente de código abierto con fuerte protección contra rastreo.",
    },
    {
        "id": "LibreWolf.LibreWolf",
        "name": "LibreWolf",
        "category": "Navegadores",
        "desc": "Edición endurecida de Firefox enfocada en privacidad y sin telemetría de fábrica.",
    },
    # Utilidades
    {
        "id": "7zip.7zip",
        "name": "7-Zip",
        "category": "Utilidades",
        "desc": "Compresor y extractor ultraligero de código abierto compatible con 7z, ZIP, RAR y TAR.",
    },
    {
        "id": "voidtools.Everything",
        "name": "Everything Search",
        "category": "Utilidades",
        "desc": "Localiza cualquier archivo en discos NTFS en milisegundos (reemplazo ideal de Windows Search).",
    },
    {
        "id": "Microsoft.PowerToys",
        "name": "Microsoft PowerToys",
        "category": "Utilidades",
        "desc": "Herramientas avanzadas para Windows 11: FancyZones, lanzador rápido, selector de color y más.",
    },
    {
        "id": "AntibodySoftware.WizTree",
        "name": "WizTree",
        "category": "Utilidades",
        "desc": "Mapa visual ultrarrápido para descubrir al instante qué carpetas consumen espacio en tu SSD.",
    },
    {
        "id": "ShareX.ShareX",
        "name": "ShareX",
        "category": "Utilidades",
        "desc": "Capturas de pantalla avanzadas, grabación de regiones, OCR y anotaciones sin publicidad.",
    },
    {
        "id": "LocalSend.LocalSend",
        "name": "LocalSend",
        "category": "Utilidades",
        "desc": "Transfiere archivos por Wi-Fi local entre Windows, Android, iOS y Linux sin usar la nube.",
    },
    # Multimedia y Gaming
    {
        "id": "VideoLAN.VLC",
        "name": "VLC Media Player",
        "category": "Multimedia y Gaming",
        "desc": "Reproductor multimedia universal de código abierto con todos los códecs integrados.",
    },
    {
        "id": "Discord.Discord",
        "name": "Discord",
        "category": "Multimedia y Gaming",
        "desc": "Plataforma de comunicación por voz de baja latencia, video y comunidades.",
    },
    {
        "id": "OBSProject.OBSStudio",
        "name": "OBS Studio",
        "category": "Multimedia y Gaming",
        "desc": "Estándar abierto para grabación de pantalla y transmisión en directo con aceleración GPU.",
    },
    {
        "id": "Valve.Steam",
        "name": "Steam",
        "category": "Multimedia y Gaming",
        "desc": "Cliente oficial de Valve para biblioteca de juegos, actualizaciones y SteamInput.",
    },
    {
        "id": "HeroicGamesLauncher.HeroicGamesLauncher",
        "name": "Heroic Games Launcher",
        "category": "Multimedia y Gaming",
        "desc": "Lanzador ligero y abierto para bibliotecas de Epic Games, GOG y Amazon Prime Gaming.",
    },
    # Desarrollo
    {
        "id": "Microsoft.VisualStudioCode",
        "name": "Visual Studio Code",
        "category": "Desarrollo",
        "desc": "Editor de código moderno con depurador integrado, soporte Git y ecosistema de extensiones.",
    },
    {
        "id": "Git.Git",
        "name": "Git para Windows",
        "category": "Desarrollo",
        "desc": "Sistema de control de versiones distribuido junto con consola Git Bash.",
    },
    {
        "id": "Microsoft.WindowsTerminal",
        "name": "Windows Terminal",
        "category": "Desarrollo",
        "desc": "Terminal moderna con pestañas múltiples, perfiles personalizados y renderizado por GPU.",
    },
    {
        "id": "Notepad++.Notepad++",
        "name": "Notepad++",
        "category": "Desarrollo",
        "desc": "Editor de texto nativo en C++ de apertura instantánea, ideal para logs y scripts rápidos.",
    },
    {
        "id": "Python.Python.3.12",
        "name": "Python 3.12",
        "category": "Desarrollo",
        "desc": "Intérprete oficial de Python 3.12 con pip para automatización y desarrollo.",
    },
]


def build_service_disable_cmd(service_name: str) -> str:
    return (
        f'Stop-Service -Name "{service_name}" -Force -ErrorAction SilentlyContinue; '
        f'Set-Service -Name "{service_name}" -StartupType Disabled'
    )


def build_service_restore_cmd(service_name: str, start_type: str = "Manual") -> str:
    normalized = start_type.capitalize()
    if normalized not in ("Automatic", "Manual", "Disabled"):
        normalized = "Manual"
    return f'Set-Service -Name "{service_name}" -StartupType {normalized}'


def build_winget_install_cmd(package_id: str) -> str:
    return (
        f'winget install --id "{package_id}" -e '
        f"--accept-package-agreements --accept-source-agreements --silent"
    )


WINGET_UPGRADE_ALL_CMD = (
    "winget upgrade --all --accept-package-agreements --accept-source-agreements --silent"
)


def get_approved_catalog_commands() -> FrozenSet[str]:
    cmds = {WINGET_UPGRADE_ALL_CMD}
    for item in PRIVACY_TWEAKS:
        cmds.add(item["apply_cmd"])
        cmds.add(item["restore_cmd"])
    for svc in WINDOWS_SERVICES:
        sname = svc["name"]
        cmds.add(build_service_disable_cmd(sname))
        for st in ("Automatic", "Manual", "Disabled"):
            cmds.add(build_service_restore_cmd(sname, st))
    for bloat in BLOATWARE_ITEMS:
        cmds.add(bloat["command"])
    for app in WINGET_APPS:
        cmds.add(build_winget_install_cmd(app["id"]))
    return frozenset(cmds)