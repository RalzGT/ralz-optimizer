$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $py = "python"
}

Write-Host "`n[1/4] Verificando PyInstaller en el entorno virtual..." -ForegroundColor Cyan
& $py -m pip install --quiet --upgrade pyinstaller

Write-Host "[2/4] Generando icono oficial multi-resolucion (assets\icon.ico)..." -ForegroundColor Cyan
& $py tools\generate_icon.py

if (Test-Path "dist\RalzOptimizer.exe") {
    try {
        Remove-Item "dist\RalzOptimizer.exe" -Force
    } catch {
        Write-Host "ERROR: Cierra RalzOptimizer.exe antes de volver a compilar." -ForegroundColor Red
        exit 1
    }
}

Write-Host "[3/4] Empaquetando RalzOptimizer.exe (OneFile + UAC Admin + Fluent Assets)..." -ForegroundColor Cyan
$pyiArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onefile",
    "--windowed",
    "--uac-admin",
    "--name", "RalzOptimizer",
    "--icon", "assets\icon.ico",
    "--version-file", "version_info.txt",
    "--add-data", "src\ui\styles\style.qss;src\ui\styles",
    "--add-data", "assets\icon.ico;assets",
    "--exclude-module", "PySide6.QtWebEngineCore",
    "--exclude-module", "PySide6.QtWebEngineWidgets",
    "--exclude-module", "PySide6.QtQml",
    "--exclude-module", "PySide6.QtQuick",
    "--exclude-module", "PySide6.QtQuickWidgets",
    "--exclude-module", "PySide6.QtMultimedia",
    "--exclude-module", "PySide6.QtSql",
    "--exclude-module", "PySide6.QtTest",
    "--exclude-module", "PySide6.QtPdf",
    "--exclude-module", "PySide6.Qt3DCore",
    "--exclude-module", "PySide6.QtCharts",
    "main.py"
)
& $py @pyiArgs

if (Test-Path "dist\RalzOptimizer.exe") {
    $sizeMb = [math]::Round((Get-Item "dist\RalzOptimizer.exe").Length / 1MB, 2)
    Write-Host "`n[4/4] Compilacion exitosa: dist\RalzOptimizer.exe ($sizeMb MB)" -ForegroundColor Green
} else {
    Write-Host "`nERROR: No se encontro dist\RalzOptimizer.exe tras la compilacion." -ForegroundColor Red
    exit 1
}