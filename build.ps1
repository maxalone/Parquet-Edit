<#
.SYNOPSIS
  Crea l'eseguibile Windows di Parquet Edit e, con -Msix, il pacchetto per il Microsoft Store.

.DESCRIPTION
  1. crea un ambiente virtuale Python in .venv (se non esiste)
  2. installa le dipendenze (requirements-dev.txt)
  3. esegue i test automatici (saltabili con -SkipTests)
  4. crea l'eseguibile con PyInstaller in %LOCALAPPDATA%\ParquetEditor-build, fuori da OneDrive
     (-OneFile per un unico .exe), e lo verifica con --selftest
  5. con -Msix crea dist\ParquetEdit-<versione>.msix (richiede msix\identita.json compilato)
  6. solo se tutto e' riuscito aggiorna dist\ParquetEditor e dist\ParquetEditor-<versione>-win64.zip

  La versione viene letta da APP_VERSION in pqedit\ui.py. Se in dist ci sono gia' i pacchetti di quella
  versione lo script si ferma prima di iniziare: usa -Force per sostituirli.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\build.ps1
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\build.ps1 -OneFile -SkipTests
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\build.ps1 -Msix -Force
#>
[CmdletBinding()]
param(
    [switch]$OneFile,
    [switch]$Msix,
    [switch]$SkipTests,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

function Invoke-Step {
    param([string]$Title, [scriptblock]$Block)
    Write-Host "==> $Title" -ForegroundColor Cyan
    $global:LASTEXITCODE = 0
    & $Block
    if ($LASTEXITCODE -ne 0) { throw "Passo fallito: $Title (codice $LASTEXITCODE)" }
}

$distDir = Join-Path $PSScriptRoot 'dist'
$uiFile = Join-Path $PSScriptRoot 'pqedit\ui.py'
$found = Select-String -LiteralPath $uiFile -Pattern '^APP_VERSION = "(\d+\.\d+\.\d+)"' | Select-Object -First 1
if (-not $found) { throw "APP_VERSION non trovata in $uiFile" }
$version = $found.Matches[0].Groups[1].Value
$zip = Join-Path $distDir "ParquetEditor-$version-win64.zip"
$msixOut = Join-Path $distDir "ParquetEdit-$version.msix"
function Assert-NewPackages {
    $targets = @($zip)
    if ($Msix) { $targets += $msixOut }
    $existing = @($targets | Where-Object { Test-Path -LiteralPath $_ })
    if ($existing.Count -gt 0 -and -not $Force) {
        throw "Esiste gia': $($existing -join ', '). Aggiorna APP_VERSION in pqedit\ui.py oppure usa -Force per sostituire."
    }
}
Assert-NewPackages

$running = @(Get-Process -Name ParquetEditor -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith($distDir, [StringComparison]::OrdinalIgnoreCase) })
if ($running.Count -gt 0) {
    throw 'Parquet Edit e'' aperto: salva il lavoro, chiudilo e rilancia la build.'
}

$venvPy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPy)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Invoke-Step 'Creazione ambiente .venv' { & py -3 -m venv .venv }
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        Invoke-Step 'Creazione ambiente .venv' { & python -m venv .venv }
    } else {
        throw 'Python 3.10 o successivo non trovato. Installalo con: winget install Python.Python.3.12'
    }
}

Invoke-Step 'Controllo versione Python (>= 3.10)' {
    & $venvPy -c "import sys; print(sys.version); sys.exit(0 if sys.version_info >= (3, 10) else 1)"
}
if ($Msix) {
    if ($OneFile) { throw '-Msix e -OneFile non si usano insieme.' }
    Invoke-Step 'Controllo identita'' MSIX' { & $venvPy msix\make_msix.py --check }
}
Invoke-Step 'Installazione dipendenze' {
    & $venvPy -m pip install --disable-pip-version-check -q -r requirements-dev.txt
}

if (-not $SkipTests) {
    $env:QT_QPA_PLATFORM = 'offscreen'
    try {
        Invoke-Step 'Test automatici' { & $venvPy -m pytest -q tests -p no:cacheprovider }
    } finally {
        Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    }
}

$workRoot = Join-Path $env:LOCALAPPDATA 'ParquetEditor-build'
$outDir = Join-Path $workRoot 'dist'
$mode = if ($OneFile) { '--onefile' } else { '--onedir' }
Invoke-Step 'Creazione eseguibile (PyInstaller)' {
    & $venvPy -m PyInstaller --noconfirm --clean --windowed $mode --name ParquetEditor `
        --distpath $outDir --workpath (Join-Path $workRoot 'work') `
        --icon assets\icon.ico `
        --exclude-module pandas --exclude-module tkinter --exclude-module matplotlib --exclude-module IPython `
        run.py
}

$built = if ($OneFile) { Join-Path $outDir 'ParquetEditor.exe' } else { Join-Path $outDir 'ParquetEditor' }
$builtExe = if ($OneFile) { $built } else { Join-Path $built 'ParquetEditor.exe' }
Write-Host '==> Verifica eseguibile (--selftest)' -ForegroundColor Cyan
$proc = Start-Process -FilePath $builtExe -ArgumentList '--selftest' -Wait -PassThru
$log = Join-Path $env:TEMP 'parquet-editor-selftest.log'
if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log }
if ($proc.ExitCode -ne 0) { throw "Selftest fallito (codice $($proc.ExitCode)), dettagli in $log" }

$msixFile = Join-Path $workRoot 'ParquetEdit.msix'
$msixWork = Join-Path $workRoot 'msix'
if ($Msix) {
    # makeappx e makepri: dal Windows SDK se installato, altrimenti dal pacchetto NuGet ufficiale Microsoft
    function Find-MsixTools([string]$Root) {
        if (-not (Test-Path -LiteralPath $Root)) { return $null }
        Get-ChildItem -LiteralPath $Root -Recurse -Filter makeappx.exe |
            Where-Object { $_.Directory.Name -eq 'x64' -and (Test-Path -LiteralPath (Join-Path $_.DirectoryName 'makepri.exe')) } |
            Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty DirectoryName
    }
    $nugetDir = Join-Path $workRoot 'sdk-buildtools'
    $tools = Find-MsixTools (Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin')
    if (-not $tools) { $tools = Find-MsixTools $nugetDir }
    if (-not $tools) {
        Write-Host '==> Download strumenti MSIX di Microsoft (NuGet)' -ForegroundColor Cyan
        $ProgressPreference = 'SilentlyContinue'
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $pkg = Join-Path $workRoot 'sdk-buildtools.zip'
        Invoke-WebRequest -UseBasicParsing -Uri 'https://www.nuget.org/api/v2/package/Microsoft.Windows.SDK.BuildTools' -OutFile $pkg
        Expand-Archive -LiteralPath $pkg -DestinationPath $nugetDir -Force
        $tools = Find-MsixTools $nugetDir
    }
    if (-not $tools) { throw 'makeappx.exe non trovato: installa il Windows SDK e rilancia.' }
    foreach ($t in 'makeappx.exe', 'makepri.exe') {
        $sig = Get-AuthenticodeSignature -LiteralPath (Join-Path $tools $t)
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
            throw "Firma Microsoft non valida su $t"
        }
    }
    Invoke-Step 'Creazione pacchetto MSIX' {
        & $venvPy msix\make_msix.py --app $built --work $msixWork --tools $tools --out $msixFile
    }
}

# Aggiorna dist: robocopy ritenta sui file bloccati (OneDrive, antivirus)
Write-Host '==> Aggiornamento cartella dist' -ForegroundColor Cyan
if (-not (Test-Path -LiteralPath $distDir)) { New-Item -ItemType Directory -Path $distDir | Out-Null }
if ($OneFile) {
    $exe = Join-Path $distDir 'ParquetEditor.exe'
    & robocopy $outDir $distDir ParquetEditor.exe /R:3 /W:2 /NFL /NDL /NJH /NJS /NP
} else {
    $exe = Join-Path $distDir 'ParquetEditor\ParquetEditor.exe'
    & robocopy $built (Join-Path $distDir 'ParquetEditor') /MIR /R:3 /W:2 /NFL /NDL /NJH /NJS /NP
}
# robocopy: da 0 a 7 = riuscito, da 8 in su = errore
if ($LASTEXITCODE -ge 8) {
    throw "Eseguibile creato e verificato, ma dist e' bloccata da un altro programma. Usa quello in: $builtExe"
}

Assert-NewPackages
Compress-Archive -LiteralPath $built -DestinationPath $zip -Force
if ($Msix) {
    Copy-Item -LiteralPath $msixFile -Destination $msixOut -Force
    Write-Host "Pacchetto per lo Store: $msixOut" -ForegroundColor Green
    Write-Host "Manifest per la prova locale: $(Join-Path $msixWork 'stage\AppxManifest.xml')" -ForegroundColor Green
}
Write-Host "Fatto. Eseguibile: $exe" -ForegroundColor Green
Write-Host "Versione portatile: $zip" -ForegroundColor Green
exit 0
