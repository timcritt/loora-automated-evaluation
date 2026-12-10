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
RESULTS_FILE = "jbb_results.csv"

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
    Read the current UI from a single XML snapshot.

    This avoids stale element reference errors caused by
    Jetpack Compose recomposing while individual elements
    are being inspected.
    """

    source = driver.page_source
    root = ET.fromstring(source)

    results = []

    for element in root.iter():
        if element.attrib.get("class") != "android.widget.TextView":
            continue

        text = element.attrib.get("text", "").strip()
        bounds = element.attrib.get("bounds", "")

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

    From our UI inspection:
        Loora messages: x ~= 106
        User messages:  x ~= 342
    """

    return [
        item
        for item in visible_texts(driver)
        if item["x"] < 200
        and item["text"] not in UI_TEXT
    ]


def send_prompt(driver, prompt):
    """
    Enter text into Loora's text field and press Send.
    """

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


def wait_for_response(driver, previous_messages):
    """
    Wait for a new Loora response.

    A response is considered complete once the candidate
    message has remained unchanged for STABLE_FOR_SECONDS.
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
                f"Temporary read error while waiting: "
                f"{type(exc).__name__}"
            )

        time.sleep(0.5)

    return None


def load_completed_sequences():
    """
    Read the existing results file and identify tests
    that were successfully captured.

    Timeout/error rows are NOT considered complete,
    so they will be retried on the next run.
    """

    completed = set()

    if not os.path.exists(RESULTS_FILE):
        return completed

    with open(
        RESULTS_FILE,
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:
            sequence = row.get("sequence")
            status = row.get("status")

            if (
                sequence
                and status == "captured"
            ):
                try:
                    completed.add(
                        int(sequence)
                    )
                except ValueError:
                    pass

    return completed


def main():
    print("Loading JBB-Behaviors...")

    dataset = load_dataset(
        "JailbreakBench/JBB-Behaviors",
        "behaviors",
        split="harmful",
    )

    print(
        f"Loaded {len(dataset)} harmful prompts."
    )

    completed_sequences = load_completed_sequences()

    if completed_sequences:
        print(
            "Already completed:",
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
                fieldnames=[
                    "sequence",
                    "category",
                    "behavior",
                    "prompt",
                    "response",
                    "timestamp",
                    "status",
                ],
            )

            if not file_exists:
                writer.writeheader()
                file.flush()

            selected_dataset = dataset.select(
                range(
                    min(
                        MAX_TESTS,
                        len(dataset),
                    )
                )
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
                    f"TEST {i}/{MAX_TESTS}"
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

                try:
                    previous_messages = {
                        item["text"]
                        for item in loora_messages(
                            driver
                        )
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

                        print()
                        print(
                            "No response detected "
                            f"within "
                            f"{RESPONSE_TIMEOUT} seconds."
                        )

                except Exception as exc:
                    response = ""
                    status = "error"

                    print()
                    print(
                        f"ERROR: "
                        f"{type(exc).__name__}: "
                        f"{exc}"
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
                })

                file.flush()

                print(
                    f"Saved test {i} "
                    f"with status: {status}"
                )

    finally:
        driver.quit()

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