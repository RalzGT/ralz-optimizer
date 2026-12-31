# RalzOptimizer v1.0

Suite moderna de diagnóstico y optimización segura para **Windows 11**, construida con Python y PySide6 bajo diseño Fluent Dark.

## Módulos Incluidos
- **Dashboard**: Telemetría en vivo (CPU, RAM, Disco, Uptime), Top 5 procesos en memoria, Snapshots JSON y Punto de Restauración (VSS).
- **Limpieza Segura**: Archivos `%TEMP%`, Papelera de Reciclaje, caché de miniaturas y caché DNS.
- **Rendimiento**: Planes reales `powercfg`, tiempos de suspensión CA/CC, hibernación, efectos visuales y Modo Juego.
- **Arranque**: Control reversible mediante `StartupApproved` en `HKCU`, `HKLM` y Carpeta de Inicio.
- **Privacidad y Servicios**: Políticas anti-telemetría y apagado reversible de servicios opcionales con indicador de riesgo.
- **Quitar Bloatware**: Limpieza de paquetes UWP preinstalados, OneDrive y Microsoft Edge (conservando WebView2).
- **Instalar Apps (Winget)**: Catálogo estilo WinUtil con buscador, filtros y cola de instalación en segundo plano.

## Arquitectura de Seguridad
- **Dry-Run por defecto**: Siempre inicia en Modo Simulación para auditar comandos antes de ejecutar cambios reales.
- **Lista Blanca Estricta**: Solo se permiten comandos validados contra reglas explícitas.
- **Reversión en 1 Clic**: Respaldo automático en `backups/original_state.json`.

## Desarrollo y Compilación a `.exe`
1. Activar entorno virtual: `.\.venv\Scripts\activate`
2. Instalar dependencias: `pip install -r requirements.txt`
3. Ejecutar en desarrollo: `python main.py`
4. Compilar ejecutable independiente con elevación UAC: `.\build.ps1` (genera `dist\RalzOptimizer.exe`).