$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot

try {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        & py -3.12 -m venv .venv
    } else {
        $python = Get-Command python -ErrorAction SilentlyContinue
        if (-not $python) {
            throw "Python 3.12 or newer is required. Install Python and rerun this script."
        }
        & python -m venv .venv
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the virtual environment. Check that Python 3.12+ is installed."
    }

    $venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Could not upgrade pip."
    }

    & $venvPython -m pip install -e ".[dev]"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install VoiceFlow development dependencies."
    }
} finally {
    Pop-Location
}
