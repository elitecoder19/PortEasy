param(
    [string]$PythonVersion = "3.12"
)

$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvDir = Join-Path $ProjectDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$BuildDir = Join-Path $ProjectDir "build"
$DistDir = $BuildDir
$ClientData = Join-Path $BuildDir "client-data"
$BrowserDir = Join-Path $BuildDir "playwright-browsers"
$MainWorkbook = Join-Path $ProjectDir "excel\Master_Port_Data.xlsx"

$venvUsable = $false
if (Test-Path $VenvPython) {
    & $VenvPython -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" *> $null
    $venvUsable = ($LASTEXITCODE -eq 0)
}

if (!$venvUsable) {
    if (Test-Path $VenvDir) {
        $previousVenv = "$VenvDir.previous_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
        Write-Host "Moving the broken or incompatible virtual environment to $previousVenv"
        Move-Item -LiteralPath $VenvDir -Destination $previousVenv
    }
    $pythonLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pythonLauncher) {
        & $pythonLauncher.Source "-$PythonVersion" -m venv $VenvDir
    } else {
        $localPython = Join-Path $env:LOCALAPPDATA "Python\pythoncore-3.12-64\python.exe"
        if (!(Test-Path -LiteralPath $localPython)) {
            throw "Install 64-bit Python $PythonVersion or its Python Launcher before building."
        }
        $pythonVersionOutput = & $localPython --version
        if ($pythonVersionOutput -notmatch "^Python $([regex]::Escape($PythonVersion))(\.|$)") {
            throw "The Python executable at $localPython is not version $PythonVersion."
        }
        & $localPython -m venv $VenvDir
    }
    if ($LASTEXITCODE -ne 0) { throw "Could not create the Windows build environment." }
}

& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $VenvPython -m pip install -r (Join-Path $ProjectDir "requirements-build.txt")
if ($LASTEXITCODE -ne 0) { throw "Installing build requirements failed." }

if (Test-Path $BuildDir) {
    Remove-Item -LiteralPath $BuildDir -Recurse -Force
}
New-Item -ItemType Directory -Path $BuildDir | Out-Null

# Keep Chromium beside the installed application so the client does not need
# Python or a separate browser installation.
$env:PLAYWRIGHT_BROWSERS_PATH = $BrowserDir
& $VenvPython -m playwright install chromium --only-shell
if ($LASTEXITCODE -ne 0) { throw "Playwright Chromium download failed." }

$SitePackagesDir = Join-Path $VenvDir "Lib\site-packages"
$NativeExtensionPackages = @(
    [pscustomobject]@{ Name = "pandas"; Directory = (Join-Path $SitePackagesDir "pandas") },
    [pscustomobject]@{ Name = "playa"; Directory = (Join-Path $SitePackagesDir "playa") }
)
$NativeHiddenImportArgs = @()
foreach ($nativePackage in $NativeExtensionPackages) {
    $nativeModules = @(Get-ChildItem -LiteralPath $nativePackage.Directory -Recurse -File -Filter "*.pyd")
    if ($nativeModules.Count -eq 0) {
        throw "Could not find native modules in $($nativePackage.Directory)."
    }
    foreach ($nativeModule in $nativeModules) {
        $relativeNativePath = $nativeModule.FullName.Substring($nativePackage.Directory.Length + 1)
        $moduleName = "$($nativePackage.Name)." + ($relativeNativePath -replace '\\', '.' -replace '\.cp\d+-win_amd64\.pyd$', '')
        $NativeHiddenImportArgs += @("--hidden-import", $moduleName)
    }
}
$MypycModules = @(Get-ChildItem -LiteralPath $SitePackagesDir -File -Filter "*__mypyc*.pyd")
foreach ($mypycModule in $MypycModules) {
    $moduleName = $mypycModule.Name -replace '\.cp\d+-win_amd64\.pyd$', ''
    $NativeHiddenImportArgs += @("--hidden-import", $moduleName)
}

$pyinstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--windowed",
    "--onedir",
    "--name", "PortEasy",
    "--distpath", $DistDir,
    "--workpath", (Join-Path $BuildDir "pyinstaller-work"),
    "--collect-all", "playwright",
    "--collect-all", "camelot",
    "--collect-all", "openpyxl",
    "--collect-all", "certifi",
    "--collect-all", "bs4",
    "--collect-all", "html5lib",
    "--collect-all", "lxml"
)
$pyinstallerArgs += $NativeHiddenImportArgs
$pyinstallerArgs += (Join-Path $ProjectDir "gui_source_manager.py")
& $VenvPython -m PyInstaller @pyinstallerArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$AppDist = Join-Path $DistDir "PortEasy"

# Pandas imports some Cython extensions dynamically. PyInstaller's pandas hook
# can miss these when its analysis process cannot import a native extension
# (for example, when Windows Application Control blocks that extension).
# Copy package extension files explicitly because some are dynamically
# imported and PyInstaller may not copy them when analysis import is blocked.
foreach ($nativePackage in $NativeExtensionPackages) {
    $packageBundleDir = Join-Path (Join-Path $AppDist "_internal") $nativePackage.Name
    foreach ($nativeModule in (Get-ChildItem -LiteralPath $nativePackage.Directory -Recurse -File -Filter "*.pyd")) {
        $relativeNativePath = $nativeModule.FullName.Substring($nativePackage.Directory.Length + 1)
        $nativeDestination = Join-Path $packageBundleDir $relativeNativePath
        $nativeDestinationDir = Split-Path -Parent $nativeDestination
        New-Item -ItemType Directory -Path $nativeDestinationDir -Force | Out-Null
        Copy-Item -LiteralPath $nativeModule.FullName -Destination $nativeDestination -Force
    }
}
foreach ($mypycModule in $MypycModules) {
    Copy-Item -LiteralPath $mypycModule.FullName -Destination (Join-Path (Join-Path $AppDist "_internal") $mypycModule.Name) -Force
}

# PyInstaller can collect different MSVC runtime versions from Python, Qt,
# NumPy, and other wheels. Windows resolves a DLL by its base name, so an
# older VCRUNTIME in _internal can be loaded before the newer copy shipped
# with Qt. That can make QtCore.pyd fail with ERROR_PROC_NOT_FOUND ("The
# specified procedure could not be found") even though all Qt DLLs exist.
# Put the newest bundled copy of each shared MSVC runtime at the common
# _internal root, which PyInstaller adds to the DLL search path first.
$InternalDir = Join-Path $AppDist "_internal"
$runtimeDllNames = @(
    "VCRUNTIME140.dll",
    "VCRUNTIME140_1.dll",
    "MSVCP140.dll",
    "MSVCP140_1.dll",
    "MSVCP140_2.dll"
)
foreach ($runtimeDllName in $runtimeDllNames) {
    $runtimeCandidates = @(
        Get-ChildItem -LiteralPath $InternalDir -Recurse -File -Filter $runtimeDllName |
            Where-Object { $_.VersionInfo.FileVersion }
    )
    if ($runtimeCandidates.Count -gt 0) {
        $newestRuntime = $runtimeCandidates |
            Sort-Object { [version]$_.VersionInfo.FileVersion } -Descending |
            Select-Object -First 1
        $runtimeVersion = $newestRuntime.VersionInfo.FileVersion
        $rootRuntimePath = Join-Path $InternalDir $runtimeDllName
        if ($newestRuntime.FullName -ne $rootRuntimePath) {
            Copy-Item -LiteralPath $newestRuntime.FullName -Destination $rootRuntimePath -Force
        }
        foreach ($runtimeCandidate in $runtimeCandidates) {
            if ($runtimeCandidate.FullName -ne $rootRuntimePath) {
                Remove-Item -LiteralPath $runtimeCandidate.FullName -Force
            }
        }
        Write-Host "Using $runtimeDllName $runtimeVersion from the common runtime folder."
    }
}

Copy-Item -LiteralPath $BrowserDir -Destination (Join-Path $AppDist "playwright-browsers") -Recurse

$ClientExcel = Join-Path $ClientData "excel"
$ClientPdfs = Join-Path $ClientData "pdfs"
$ClientScheduler = Join-Path $ClientData "scheduler"
New-Item -ItemType Directory -Path $ClientExcel, $ClientPdfs, $ClientScheduler -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $ProjectDir "sources.json") -Destination $ClientData
Copy-Item -LiteralPath (Join-Path $ProjectDir "config.json") -Destination $ClientData
Copy-Item -LiteralPath $MainWorkbook -Destination $ClientExcel
Copy-Item -Path (Join-Path $ProjectDir "pdfs\*") -Destination $ClientPdfs -Recurse
# A new client install should run all enabled sources on its first pass. Keep
# the developer's local scheduler history out of the client package.
[System.IO.File]::WriteAllText(
    (Join-Path $ClientScheduler "last_run.json"),
    "{}",
    [System.Text.UTF8Encoding]::new($false)
)

$innoCompiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (!$innoCompiler) {
    $commonInnoPath = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    if (Test-Path $commonInnoPath) {
        $innoCompilerPath = $commonInnoPath
    } else {
        throw "Install Inno Setup 6 on the build computer, then rerun this script."
    }
} else {
    $innoCompilerPath = $innoCompiler.Source
}

$ReleaseDir = Join-Path $BuildDir "release"
New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null
& $innoCompilerPath "/O$ReleaseDir" (Join-Path $ProjectDir "installer\PortEasy.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup installer compilation failed." }

Write-Host "Windows installer created under $BuildDir\release\PortEasySetup.exe"
