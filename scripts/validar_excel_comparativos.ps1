# SPDX-License-Identifier: GPL-3.0-or-later
# Run in an interactive Windows session with licensed Microsoft Excel.
# Requires Python with the repository requirements, pytest, pywin32 and pypdfium2.
[CmdletBinding()]
param(
    [string]$Python = "python",
    [string]$AlicanteBC3 = "",
    [string]$EvidenceDirectory = ""
)
$ErrorActionPreference = "Stop"
if ($env:OS -ne "Windows_NT") { throw "Se necesita Windows con Excel de escritorio." }
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $EvidenceDirectory) {
    $EvidenceDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ("ingepresupuestos-excel-" + [guid]::NewGuid().ToString("N"))
}
$null = New-Item -ItemType Directory -Force -Path $EvidenceDirectory
$evidence = (Resolve-Path $EvidenceDirectory).Path
if (Test-Path (Join-Path $evidence "excel.xml")) { throw "Use un directorio de evidencias nuevo." }
if ($AlicanteBC3) {
    $source = (Resolve-Path $AlicanteBC3).Path
} else {
    $source = Join-Path $evidence "alicante.zip"
    if (Test-Path $source) { throw "El fichero de destino ya existe." }
    Invoke-WebRequest -UseBasicParsing -Uri "https://www.alicante.es/docs/contratacion/Ciudad_Justicia_BC3.zip" -OutFile $source
}
$expectedHash = "07b7afa5ec28f2a73c8a93f3b5992e6c4e0a4a06ae8e88f8f108fa5dcc171324"
$actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash.ToLowerInvariant()
if ($actualHash -ne $expectedHash) { throw "La fuente no coincide con el ZIP oficial validado; no se ejecuta la prueba." }
$vars = @("VALIDAR_EXCEL","VALIDAR_CALC","ALICANTE_BC3","QT_QPA_PLATFORM","COMPARATIVOS_EVIDENCIA")
$old = @{}
foreach ($name in $vars) { $old[$name] = [Environment]::GetEnvironmentVariable($name,"Process") }
Push-Location $root
try {
    & $Python -c "import pytest, win32com.client, openpyxl, pypdfium2, PySide6"
    if ($LASTEXITCODE -ne 0) { throw "Faltan dependencias. Instale requirements.txt, pytest, pywin32 y pypdfium2 en el entorno de Python seleccionado." }
    $revision = "No disponible (fuentes sin metadatos Git)"
    if ((Test-Path ".git") -and (Get-Command git -ErrorAction SilentlyContinue)) {
        $revision = (& git rev-parse HEAD).Trim()
    }
    @{
        revision = $revision
        sha256_bc3_zip = $actualHash
        fecha_utc = [DateTime]::UtcNow.ToString("o")
        motor = "Microsoft Excel de escritorio mediante COM; no se admite sustitucion por Calc"
    } | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $evidence "revision.json")
    $env:VALIDAR_EXCEL = "1"
    $env:VALIDAR_CALC = "0"
    $env:ALICANTE_BC3 = $source
    $env:QT_QPA_PLATFORM = "offscreen"
    $env:COMPARATIVOS_EVIDENCIA = $evidence
    & $Python -m pytest tests/test_comparativos_certificaciones.py -k "excel_dinamico and not landaben_bc3_integro" -v -s -rs "--junitxml=$evidence\excel.xml" 2>&1 |
        Tee-Object -FilePath (Join-Path $evidence "excel.txt")
    $code = $LASTEXITCODE
    if ($code -ne 0) { throw "Validacion de Excel fallida (codigo $code). Consulte $evidence." }
    [xml]$result = Get-Content -Raw (Join-Path $evidence "excel.xml")
    $suites = @($result.SelectNodes("//testsuite"))
    $tests = ($suites | ForEach-Object { [int]$_.tests } | Measure-Object -Sum).Sum
    $skips = ($suites | ForEach-Object { [int]$_.skipped } | Measure-Object -Sum).Sum
    if ($tests -lt 10 -or $skips -ne 0) { throw "Validacion incompleta: $tests pruebas, $skips omitidas." }
    if (-not (Select-String -Quiet -SimpleMatch "Microsoft Excel" (Join-Path $evidence "excel.txt"))) {
        throw "No consta la ejecucion del motor de Excel en la evidencia."
    }
    Write-Host "Validacion nativa superada. Evidencias: $evidence"
} finally {
    foreach ($name in $vars) {
        [Environment]::SetEnvironmentVariable($name,$old[$name],"Process")
    }
    Pop-Location
}
