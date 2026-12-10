
$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

$env:APPIUM_HOME = "$PSScriptRoot\.appium"

if (-not $env:ANDROID_HOME) {
    $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
}

$env:PATH = "$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\emulator;$env:PATH"

$appium = "$PSScriptRoot\node_modules\.bin\appium.cmd"

if (-not (Test-Path $appium)) {
    throw "Appium not installed. Run setup.ps1 first."
}

Write-Host "Starting local Appium server..." -ForegroundColor Cyan

& $appium --address 127.0.0.1 --port 4723
