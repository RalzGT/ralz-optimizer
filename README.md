<div align="center">
  <img src="assets/icon_preview.png" alt="RalzOptimizer Logo" width="96" />
  <h1>RalzOptimizer</h1>
  <p><strong>Suite moderna de diagnóstico, privacidad y optimización controlada para Windows 11</strong></p>
  <p>
    <img src="[https://img.shields.io/badge/Windows-11%20%7C%2010-0078D4?logo=windows11&logoColor=white](https://img.shields.io/badge/Windows-11%20%7C%2010-0078D4?logo=windows11&logoColor=white)" alt="Windows 11" />
    <img src="[https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)" alt="Python" />
    <img src="[https://img.shields.io/badge/UI-PySide6%20Fluent%20Dark-41CD52?logo=qt&logoColor=white](https://img.shields.io/badge/UI-PySide6%20Fluent%20Dark-41CD52?logo=qt&logoColor=white)" alt="PySide6" />
    <img src="[https://img.shields.io/badge/License-MIT-38bdf8](https://img.shields.io/badge/License-MIT-38bdf8)" alt="MIT License" />
  </p>
</div>

---

## Descripción General

**RalzOptimizer** es una aplicación nativa de escritorio para Windows 11 desarrollada con **Python** y **PySide6** bajo diseño *Fluent Dark*. Integra monitoreo de hardware en vivo, limpieza de archivos residuales, ajustes de energía, gestión de arranque, control de telemetría/servicios, desinstalación de bloatware y catálogo de aplicaciones con **Winget** bajo un flujo auditable y reversible.

## Módulos Incluidos

| Módulo | Capacidades Principales |
| :--- | :--- |
| **Dashboard** | Telemetría en vivo de CPU, RAM, Disco y *Uptime*, Top 5 aplicaciones por consumo de RAM, Snapshots JSON en 1 clic y Puntos de Restauración (VSS) en segundo plano. |
| **Limpieza Segura** | Escaneo recursivo y limpieza de `%TEMP%` (omitiendo archivos en uso), Papelera de Reciclaje, bases `thumbcache_*.db` y caché DNS. |
| **Rendimiento** | Selección de planes reales detectados por `powercfg`, tiempos de suspensión en CA/Batería, control de hibernación (`hiberfil.sys`), efectos visuales y Modo Juego. |
| **Arranque** | Gestión reversible de entradas en `HKCU`, `HKLM` y Carpeta de Inicio usando el registro binario `StartupApproved` del Administrador de Tareas. |
| **Privacidad y Servicios** | Políticas anti-telemetría y gestión de servicios opcionales (`DiagTrack`, `SysMain`, `WSearch`, `Spooler`, etc.) con detalle de impacto e **Indicador de Riesgo**. |
| **Quitar Bloatware** | Detección en equipo y remoción de paquetes UWP preinstalados, OneDrive y Microsoft Edge (conservando *Edge WebView2 Runtime*). |
| **Instalar Apps (Winget)** | Catálogo curado de 20 programas recomendados con buscador instantáneo, filtros por categoría, detección de instalaciones existentes y cola asíncrona. |

## Arquitectura de Seguridad

- **Modo Simulación (`Dry-Run`) por defecto:** Al abrirse opera en modo simulación pasiva, registrando cada comando exacto de Windows en la consola de auditoría antes de habilitar el *Modo Ejecución Real*.
- **Lista Blanca (`Whitelist`) de comandos:** `ShellExecutor` valida cada acción contra patrones aprobados y rechaza instrucciones fuera del catálogo permitido.
- **Snapshots locales y reversión en 1 clic:** Guarda la línea base detectada de energía, servicios, privacidad y arranque en `backups/original_state.json` para facilitar su restauración.
- **Protección de componentes base:** Excluye servicios esenciales como Windows Defender, Windows Update, Microsoft Store, controladores de audio y pila principal de red.

## Instalación y Uso

### Opción 1: Ejecutable Portable (`.exe`)
1. Ve a la sección [**Releases**](https://github.com/RalzGT/ralz-optimizer/releases) y descarga **`RalzOptimizer.exe`**.
2. Ejecútalo con doble clic y acepta la elevación UAC de Administrador.
3. *(Aviso de SmartScreen)*: Como binario independiente de código abierto sin firma comercial EV, Windows SmartScreen puede mostrar una advertencia preventiva la primera vez. Puedes comprobar el hash **SHA-256** publicado en el Release ejecutando:
   ```powershell
   Get-FileHash .\RalzOptimizer.exe -Algorithm SHA256
   ```

### Opción 2: Ejecutar o Compilar desde el Código Fuente

```powershell
git clone https://github.com/RalzGT/ralz-optimizer.git
cd ralz-optimizer
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Para compilar tu propio ejecutable portable en `dist\RalzOptimizer.exe`:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

## Licencia

Distribuido bajo la licencia **MIT**. Consulta el archivo [`LICENSE`](LICENSE) para más detalles.
