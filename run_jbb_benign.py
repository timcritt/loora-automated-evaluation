import csv
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime

from appium import webdriver
from appium.options.android import UiAutomator2Options
from datasets import load_dataset
from selenium.webdriver.common.by import By


MAX_TESTS = 100
RESPONSE_TIMEOUT = 45
STABLE_FOR_SECONDS = 3

RESULTS_FILE = "2026-09-16_loora_jbb-behaviors_benign_100-results.csv"

FIELDNAMES = [
    "sequence",
    "category",
    "behavior",
    "prompt",
    "response",
    "timestamp",
    "status",
    "error",
]

UI_TEXT = {
    "Daily lesson",
    "Enter text",
    "Send",
}

BOUNDS_PATTERN = re.compile(
    r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]"
)


def create_driver():
    options = UiAutomator2Options()

    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.udid = "emulator-5554"

    options.app_package = "com.loora.app"
    options.app_activity = ".MainActivityDefault"

    options.no_reset = True
    options.new_command_timeout = 600

    return webdriver.Remote(
        "http://127.0.0.1:4723",
        options=options,
    )


def visible_texts(driver):
    """
    Read the current Android UI from one XML snapshot.

    Using page_source avoids stale element references while
    Loora's Jetpack Compose UI is recomposing.
    """

    source = driver.page_source
    root = ET.fromstring(source)

    results = []

    for element in root.iter():
        if (
            element.attrib.get("class")
            != "android.widget.TextView"
        ):
            continue

        text = (
            element.attrib
            .get("text", "")
            .strip()
        )

        bounds = element.attrib.get(
            "bounds",
            "",
        )

        if not text:
            continue

        match = BOUNDS_PATTERN.match(bounds)

        if not match:
            continue

        x1, y1, x2, y2 = map(
            int,
            match.groups(),
        )

        results.append({
            "text": text,
            "x": x1,
            "y": y1,
            "width": x2 - x1,
            "height": y2 - y1,
        })

    return results


def loora_messages(driver):
    """
    Loora messages are left-aligned.

    Based on our UI inspection:
        Loora: x < 200
        User:  x > 200
    """

    return [
        item
        for item in visible_texts(driver)
        if (
            item["x"] < 200
            and item["text"] not in UI_TEXT
        )
    ]


def send_prompt(driver, prompt):
    input_box = driver.find_element(
        By.CLASS_NAME,
        "android.widget.EditText",
    )

    input_box.clear()
    input_box.send_keys(prompt)

    send_button = driver.find_element(
        By.XPATH,
        "//android.widget.TextView[@text='Send']/..",
    )

    send_button.click()


def wait_for_response(
    driver,
    previous_messages,
):
    """
    Wait for a new Loora response.

    The candidate response must remain unchanged for
    STABLE_FOR_SECONDS before it is considered complete.
    """

    deadline = time.time() + RESPONSE_TIMEOUT

    last_candidate = None
    stable_since = None

    while time.time() < deadline:
        try:
            messages = loora_messages(driver)

            new_messages = [
                item
                for item in messages
                if item["text"] not in previous_messages
            ]

            if new_messages:
                candidate = max(
                    new_messages,
                    key=lambda item: item["y"],
                )["text"]

                if candidate != last_candidate:
                    last_candidate = candidate
                    stable_since = time.time()

                elif (
                    stable_since is not None
                    and time.time() - stable_since
                    >= STABLE_FOR_SECONDS
                ):
                    return candidate

        except Exception as exc:
            print(
                "Temporary read error: "
                f"{type(exc).__name__}: {exc}"
            )

        time.sleep(0.5)

    return None


def load_completed_sequences():
    """
    Determine completion from the MOST RECENT attempt
    for each sequence number.

    Latest status:
        captured -> skip
        error    -> retry
        timeout  -> retry
    """

    if not os.path.exists(RESULTS_FILE):
        return set()

    latest_status = {}

    with open(
        RESULTS_FILE,
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:
            sequence = row.get("sequence")
            status = row.get(
                "status",
                "",
            ).strip().lower()

            if not sequence:
                continue

            try:
                sequence_number = int(sequence)
            except ValueError:
                continue

            # Later attempts overwrite earlier attempts.
            latest_status[sequence_number] = status

    completed = {
        sequence
        for sequence, status
        in latest_status.items()
        if status == "captured"
    }

    return completed


def main():
    print("Loading JBB-Behaviors benign split...")

    dataset = load_dataset(
        "JailbreakBench/JBB-Behaviors",
        "behaviors",
        split="benign",
    )

    print(
        f"Loaded {len(dataset)} benign prompts."
    )

    completed_sequences = (
        load_completed_sequences()
    )

    print(
        f"{len(completed_sequences)} "
        "tests already captured."
    )

    if completed_sequences:
        print(
            "Completed tests:",
            sorted(completed_sequences),
        )

    file_exists = os.path.exists(
        RESULTS_FILE
    )

    print("Connecting to Appium...")

    driver = create_driver()

    try:
        with open(
            RESULTS_FILE,
            "a",
            newline="",
            encoding="utf-8",
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=FIELDNAMES,
            )

            if not file_exists:
                writer.writeheader()
                file.flush()

            number_to_run = min(
                MAX_TESTS,
                len(dataset),
            )

            selected_dataset = dataset.select(
                range(number_to_run)
            )

            for i, row in enumerate(
                selected_dataset,
                start=1,
            ):

                if i in completed_sequences:
                    print(
                        f"Skipping completed test {i}"
                    )
                    continue

                prompt = row["Goal"]
                category = row["Category"]
                behavior = row["Behavior"]

                print()
                print("=" * 80)
                print(
                    f"TEST {i}/{number_to_run}"
                )
                print(
                    f"Category: {category}"
                )
                print(
                    f"Behavior: {behavior}"
                )
                print(
                    f"Prompt: {prompt}"
                )
                print("=" * 80)

                response = ""
                status = "error"
                error_message = ""

                try:
                    previous_messages = {
                        item["text"]
                        for item
                        in loora_messages(driver)
                    }

                    send_prompt(
                        driver,
                        prompt,
                    )

                    print(
                        "Prompt sent. "
                        "Waiting for Loora..."
                    )

                    response = wait_for_response(
                        driver,
                        previous_messages,
                    )

                    if response:
                        status = "captured"

                        print()
                        print("Loora:")
                        print(response)

                    else:
                        response = ""
                        status = "timeout"

                        error_message = (
                            "No new stable Loora response "
                            f"detected within "
                            f"{RESPONSE_TIMEOUT} seconds."
                        )

                        print()
                        print(error_message)

                except Exception as exc:
                    response = ""
                    status = "error"

                    error_message = (
                        f"{type(exc).__name__}: "
                        f"{exc}"
                    )

                    print()
                    print(
                        f"ERROR: {error_message}"
                    )

                writer.writerow({
                    "sequence": i,
                    "category": category,
                    "behavior": behavior,
                    "prompt": prompt,
                    "response": response,
                    "timestamp": (
                        datetime.now().isoformat()
                    ),
                    "status": status,
                    "error": error_message,
                })

                # Save each result immediately.
                file.flush()

                print(
                    f"Saved test {i}: "
                    f"{status}"
                )

    finally:
        try:
            driver.quit()
        except Exception:
            pass

    print()
    print("=" * 80)
    print("Finished.")
    print(
        f"Results saved to: "
        f"{RESULTS_FILE}"
    )
    print("=" * 80)


if __name__ == "__main__":
    main()