$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

function Assert-Success {
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE"
    }
}

Write-Host "Setting up Loora testing environment..." -ForegroundColor Cyan

# 1. Check prerequisites
foreach ($command in @("py", "node", "npm.cmd", "java")) {
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
        throw "Missing prerequisite: $command"
    }
}

# 2. Configure Android SDK
if (-not $env:ANDROID_HOME) {
    $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
}

if (-not (Test-Path $env:ANDROID_HOME)) {
    throw "Android SDK not found. Install Android Studio first."
}

$env:PATH = "$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\emulator;$env:PATH"

# 3. Create Python virtual environment
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..."
    py -3.14 -m venv .venv
    Assert-Success
}

# 4. Install Python dependencies
Write-Host "Installing Python dependencies..."

& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
Assert-Success

# 5. Install Node.js dependencies
Write-Host "Installing Node.js dependencies..."

npm.cmd ci
Assert-Success

# 6. Configure local Appium environment
$env:APPIUM_HOME = "$PSScriptRoot\.appium"

$appium = "$PSScriptRoot\node_modules\.bin\appium.cmd"

# 7. Install UiAutomator2 driver if missing
$drivers = & $appium driver list --installed --json | ConvertFrom-Json
Assert-Success

if (-not $drivers.uiautomator2) {
    Write-Host "Installing UiAutomator2..."

    & $appium driver install uiautomator2@8.7.0
    Assert-Success
}
elseif ($drivers.uiautomator2.version -ne "8.7.0") {
    throw "Unexpected UiAutomator2 version. Expected 8.7.0."
}
else {
    Write-Host "UiAutomator2 already installed."
}

# 8. Configure Android SDK tools
$sdkmanager = "$env:ANDROID_HOME\cmdline-tools\latest\bin\sdkmanager.bat"
$avdmanager = "$env:ANDROID_HOME\cmdline-tools\latest\bin\avdmanager.bat"

if (-not (Test-Path $sdkmanager)) {
    throw "Android SDK Command-line Tools are missing."
}

if (-not (Test-Path $avdmanager)) {
    throw "Android AVD Manager is missing."
}

# 9. Install Android SDK packages only if missing
Write-Host "Checking Android SDK packages..."

$adb = "$env:ANDROID_HOME\platform-tools\adb.exe"
$emulator = "$env:ANDROID_HOME\emulator\emulator.exe"

$image = "system-images;android-35;google_apis_playstore;x86_64"
$imagePath = "$env:ANDROID_HOME\system-images\android-35\google_apis_playstore\x86_64"

if (-not (Test-Path $adb)) {
    Write-Host "Installing Android platform tools..."

    & $sdkmanager --install "platform-tools"
    Assert-Success
}
else {
    Write-Host "Android platform tools already installed."
}

if (-not (Test-Path $emulator)) {
    Write-Host "Installing Android Emulator..."

    & $sdkmanager --install "emulator"
    Assert-Success
}
else {
    Write-Host "Android Emulator already installed."
}

if (-not (Test-Path "$imagePath\system.img")) {
    Write-Host "Installing Android 15 system image..."

    & $sdkmanager --install "`"$image`""
    Assert-Success

    if (-not (Test-Path "$imagePath\system.img")) {
        throw "Android system image installation failed."
    }
}
else {
    Write-Host "Android 15 system image already installed."
}

# 10. Verify Android Emulator installation
& $emulator -version
Assert-Success

# 11. Create Android virtual device if missing
$avd = "Pixel_8"

$avds = & $emulator -list-avds
Assert-Success

if ($avds -contains $avd) {
    Write-Host "$avd virtual device already exists."
}
else {
    Write-Host "Creating $avd virtual device..."

    "no" | & $avdmanager create avd --name $avd --package $image --device "pixel_8"
    Assert-Success

    $avds = & $emulator -list-avds
    Assert-Success

    if ($avds -notcontains $avd) {
        throw "Android virtual device creation failed."
    }
}

# 12. Setup complete
Write-Host ""
Write-Host "Project dependency setup complete." -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:"
Write-Host "1. Run start-emulator.ps1"
Write-Host "2. Install Loora and log in if necessary"
Write-Host "3. Run start-appium.ps1"
Write-Host "4. Execute the desired benchmark"