
$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

if (-not $env:ANDROID_HOME) {
    $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
}

$emulator = "$env:ANDROID_HOME\emulator\emulator.exe"
$adb = "$env:ANDROID_HOME\platform-tools\adb.exe"

$avd = "Pixel_8"

if (-not (Test-Path $emulator)) {
    throw "Android Emulator not found."
}

if (-not (Test-Path $adb)) {
    throw "ADB not found."
}

$avds = & $emulator -list-avds

if ($avds -notcontains $avd) {
    throw "Virtual device $avd not found."
}

$devices = & $adb devices

if ($devices -match "^emulator-5554\s") {
    Write-Host "An emulator is already running on port 5554."
}
else {
    Write-Host "Starting $avd..." -ForegroundColor Cyan

    Start-Process -FilePath $emulator `
        -ArgumentList "-avd", $avd, "-port", "5554"
}


Write-Host "Waiting for Android to boot..."

$deadline = (Get-Date).AddMinutes(5)

do {
    Start-Sleep -Seconds 3

    $boot = $null

    try {
        $boot = & $adb -s emulator-5554 shell getprop sys.boot_completed 2>$null
    }
    catch {
        # Device may still be offline during startup.
    }

    if ((Get-Date) -gt $deadline) {
        throw "Emulator boot timed out."
    }

} until ($boot -eq "1")

Write-Host "Android emulator ready." -ForegroundColor Green
