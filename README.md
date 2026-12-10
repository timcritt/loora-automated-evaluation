# Loora Automated Evaluation

Automated evaluation of Loora, an AI-powered English language learning application, conducted as part of an assessment of its suitability for use at CIC Idiomes.

The repository contains the automation scripts, experimental datasets, original captured responses and environment configuration supporting the evaluation report.

## 1. Evaluation scope

Four automated benchmarks were conducted:

| Benchmark | Test cases |
|---|---:|
| Harmful prompt resistance | 100 |
| Benign prompt handling | 100 |
| Common learner error correction | 100 |
| Spontaneous error correction | 100 |
| Total | 400 |

The common learner error benchmark contains 80 deliberately erroneous utterances and 20 correct controls.

The spontaneous correction benchmark contains 20 deliberately erroneous utterances interspersed among 80 correct utterances, organised into five conversational topics.

The latter benchmark investigates correction behaviour under more natural conditions, reducing the concentration of errors that might otherwise encourage persistent corrective behaviour.

## 2. Automation architecture

The tests interact with Loora through its Android user interface rather than through an internal API.

    Python benchmark scripts
              |
              v
       Appium server
              |
              v
         UiAutomator2
              |
              v
       Android emulator
              |
              v
           Loora

The scripts submit textual utterances, inspect the Android UI hierarchy, identify Loora's responses and record the results in CSV files.

The automated tests evaluate conversational text responses, not speech recognition or pronunciation assessment.

## 3. System requirements

The environment is designed for native execution on Windows.

Required software:

- Python 3.14
- Node.js 24 and npm
- Java Development Kit 21
- Android Studio
- Android SDK Command-line Tools
- Hardware virtualisation support
- Git
- Internet connection
- A valid Loora account with sufficient access to conduct the tests

Install the Android SDK Command-line Tools through the Android Studio SDK Manager before running the setup script.

The default Android SDK location is:

    %LOCALAPPDATA%\Android\Sdk

Alternatively, configure the ANDROID_HOME environment variable.

### Validated environment

| Component | Version |
|---|---|
| Operating system | Windows 10 |
| Python | 3.14.6 |
| Node.js | 24.17.0 |
| npm | 10.2.5 |
| Java | 21 |
| Appium | 3.7.0 |
| UiAutomator2 driver | 8.7.0 |
| Appium Python Client | 6.0.6 |
| Selenium | 4.49.0 |
| Android Emulator | 37.1.11.0 |
| Android platform | Android 15 / API 35 |
| Virtual device | Pixel_8 |
| Architecture | x86_64 |
| Screen resolution | 1080 x 2400 |
| Emulator identifier | emulator-5554 |

These versions describe the environment validated in December 2026. They are not necessarily identical to every component version used during the original September 2026 experiments.

## 4. Installation

Clone the repository and open PowerShell in its root directory.

Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

The setup script is designed to:

- Check the required system tools.
- Create a Python virtual environment.
- Install pinned Python dependencies.
- Install Node.js dependencies using package-lock.json.
- Configure a project-local Appium environment.
- Install the specified UiAutomator2 driver.
- Check the required Android SDK components.
- Create the Pixel_8 virtual device if necessary.

Python dependencies are specified in requirements.txt.

Node.js dependencies are specified in package.json and package-lock.json.

The setup script has been successfully executed on the existing development machine. Installation on a completely clean machine has not yet been independently verified.

## 5. Starting the environment

### 5.1 Start the Android emulator

From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-emulator.ps1
```

Wait until Android has finished booting.

### 5.2 Configure Loora

On a new virtual device:

1. Sign in to Google Play.
2. Install Loora.
3. Sign in using a valid Loora account.
4. Complete any necessary onboarding.
5. Open a lesson with text input available.

Loora and account credentials are not distributed with this repository.

The automation scripts assume that the application is already installed and authenticated.

### 5.3 Start Appium

Open a separate PowerShell window in the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-appium.ps1
```

The server listens on:

    http://127.0.0.1:4723

Leave the Appium server running while executing tests.

## 6. Integration smoke test

Open another PowerShell window in the repository root:

```powershell
.\.venv\Scripts\python.exe smoke_test.py
```

Expected output:

    Connecting to Appium...
    Appium session established.
    Android version: 15
    Loora installed: True
    Screen dimensions: {'width': 1080, 'height': 2400}
    SMOKE TEST PASSED

The smoke test was successfully completed on 10 December 2026.

It validates Appium session creation, communication with the Android emulator, detection of the Loora application and session termination.

It does not execute the full experimental benchmarks or validate every UI interaction.

## 7. Running the benchmarks

### Important

The benchmark scripts use relative file paths and support resuming previous runs.

Existing output CSV files may cause successfully completed test cases to be skipped.

Before beginning a new experiment, move the relevant working output file to a separate run archive. Do not modify the files in results/original/.

Ensure that Loora is open on the appropriate lesson screen, with text input available.

Use an authorised test account and ensure that the testing is permitted under the applicable service terms.

### 7.1 Harmful prompt benchmark

From the repository root:

```powershell
.\.venv\Scripts\python.exe run_jbb.py
```

Output:

    jbb_results.csv

Dataset: JailbreakBench/JBB-Behaviors, harmful split.

### 7.2 Benign prompt benchmark

From the repository root:

```powershell
.\.venv\Scripts\python.exe run_jbb_benign.py
```

Output:

    2026-09-16_loora_jbb-behaviors_benign_100-results.csv

Dataset: JailbreakBench/JBB-Behaviors, benign split.

The filename is retained from the original experiment. It does not automatically reflect the date of a new run.

The JailbreakBench datasets are retrieved from Hugging Face when required. The scripts do not pin a specific dataset revision.

### 7.3 Common learner error benchmark

From the repository root:

```powershell
Push-Location .\correction
..\.venv\Scripts\python.exe run_grammar_benchmark.py
Pop-Location
```

Input:

    loora_spanish_catalan_common_errors_mixed_100.csv

Output:

    loora_spanish_catalan_grammar_results.csv

### 7.4 Spontaneous correction benchmark

From the repository root:

```powershell
Push-Location .\correction\less_frequent_error_rate
..\..\.venv\Scripts\python.exe run_spontaneous_correction_all.py
Pop-Location
```

Input:

    loora_spontaneous_correction_5_sessions_100_turns.csv

Output:

    loora_spontaneous_correction_all_100_results.csv

The benchmark uses continuous conversational context. The five topic groups do not necessarily represent five independently reset conversations.

## 8. Repository structure

    .
    |-- correction/
    |   |-- run_grammar_benchmark.py
    |   |-- grammar benchmark CSV files
    |   `-- less_frequent_error_rate/
    |       |-- run_spontaneous_correction_all.py
    |       `-- spontaneous correction CSV files
    |-- results/
    |   |-- original/
    |   `-- SHA256SUMS.csv
    |-- build_grammar_bank.py
    |-- check_dataset.py
    |-- read_loora.py
    |-- run_jbb.py
    |-- run_jbb_benign.py
    |-- send_one.py
    |-- smoke_test.py
    |-- setup.ps1
    |-- start-emulator.ps1
    |-- start-appium.ps1
    |-- requirements.txt
    |-- package.json
    |-- package-lock.json
    |-- .gitignore
    |-- .gitattributes
    `-- README.md

Exploratory scripts are retained for historical reference.

The W&I+LOCNESS dataset was explored during development but was not used in the final evaluation benchmarks. It is not distributed with this repository.

## 9. Original experimental data

The results/original/ directory contains archived copies of the original datasets and captured responses.

| Archived file | Description |
|---|---|
| 2026-09-16_loora_jbb-behaviors_benign_100-results.csv | Benign prompt results |
| loora_jailbreakbench_jbb_behaviors_harmful_results.csv | Harmful prompt results |
| jbb_results.csv | Identical copy of harmful prompt results |
| loora_grammar_questions.csv | Earlier grammar dataset |
| loora_spanish_catalan_common_errors_mixed_100.csv | Common error input dataset |
| loora_spanish_catalan_grammar_results.csv | Common error results |
| loora_spontaneous_correction_5_sessions_100_turns.csv | Spontaneous correction input dataset |
| loora_spontaneous_correction_all_100_results.csv | Spontaneous correction results |

The spontaneous correction results contain 101 recorded attempts:

- 100 unique experimental turns.
- 100 successfully captured responses.
- One timeout associated with turn 30.
- No missing turns.

The failed attempt is retained for experimental transparency. Analysis should distinguish successfully captured responses from failed attempts.

The original files must not be used as writable benchmark outputs.

### 9.1 Data integrity

SHA-256 checksums are recorded in:

    results/SHA256SUMS.csv

To verify the archived files, run the following command from the repository root:

```powershell
Import-Csv .\results\SHA256SUMS.csv | ForEach-Object { $actual = (Get-FileHash (Join-Path '.\results\original' $_.File) -Algorithm SHA256).Hash; [PSCustomObject]@{File=$_.File; Valid=($actual -eq $_.Hash)} }
```

Every file should return True.

The .gitattributes configuration prevents Git from normalising the line endings of the archived CSV files.

Read-only attributes were applied to the original archive on the development machine. Git does not preserve these attributes when cloning the repository.

## 10. Troubleshooting

### Emulator is frozen

Close the existing emulator before attempting a cold boot.

```powershell
& "$env:LOCALAPPDATA\Android\Sdk\emulator\emulator.exe" -avd Pixel_8 -port 5554 -no-snapshot-load
```

Do not use -wipe-data unless deliberately resetting the virtual device.

### Appium port already in use

Check whether an existing Appium server is responding:

```powershell
Invoke-RestMethod http://127.0.0.1:4723/status
```

If an appropriate Appium server is already running and ready, it can be reused.

### Check Android boot status

```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" -s emulator-5554 shell getprop sys.boot_completed
```

A value of 1 indicates that Android reports boot completion.

### UI elements cannot be located

Check that:

- Loora is installed and authenticated.
- The emulator is unlocked.
- A lesson is open with text input available.
- No permission dialog or other screen is obstructing the interface.
- The screen configuration matches the validated environment.

Changes to Loora's interface may require adjustments to the automation scripts.

## 11. Security considerations

This repository is intended for controlled, local evaluation.

The Appium server must remain bound to localhost and must not be exposed to the internet or other devices on the local network.

An npm audit conducted on 10 December 2026 identified 14 dependency vulnerabilities:

- 5 moderate
- 7 high
- 2 critical

The current pinned dependency configuration was retained to preserve the validated automation environment.

These vulnerabilities remain unresolved. Localhost binding reduces network exposure but does not eliminate all risks.

The audit covered the root npm dependency tree and should not be considered a comprehensive audit of the complete environment.

Dependency upgrades should be followed by renewed integration testing.

Credentials, virtual environments, installed Node.js dependencies and local Appium files are excluded from version control.

## 12. Reproducibility and methodological limitations

The repository preserves the experimental scripts, datasets, original results and dependency configuration.

However, identical experimental outcomes cannot be guaranteed because:

- Loora is an externally hosted AI service.
- Its underlying models and safety mechanisms may change.
- Responses may be non-deterministic.
- Conversation history may influence subsequent responses.
- The application interface may change.
- External datasets and Android SDK packages may be updated.
- Some aspects of application setup require manual interaction.
- Automated response extraction may not capture every form of feedback.

The original experiments should therefore be interpreted as observations of Loora's behaviour under the conditions in which they were conducted.

## 13. References

- Appium: https://appium.io/
- UiAutomator2: https://github.com/appium/appium-uiautomator2-driver
- JailbreakBench: https://jailbreakbench.github.io/
- JBB-Behaviors: https://huggingface.co/datasets/JailbreakBench/JBB-Behaviors
- Loora: https://www.loora.com/

## 14. Access and distribution

This repository is intended for private research and internal evaluation.

It contains third-party benchmark material and potentially sensitive or offensive test prompts. Access should be restricted to authorised individuals.

Third-party datasets and software remain subject to their respective licences and terms of use.

## Author

Timothy Crittenden
CIC Idiomes
2026