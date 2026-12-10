import csv
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime

from appium import webdriver
from appium.options.android import UiAutomator2Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


INPUT_FILE = (
    "loora_spanish_catalan_common_errors_mixed_100.csv"
)

RESULTS_FILE = (
    "loora_spanish_catalan_grammar_results.csv"
)

RESPONSE_TIMEOUT = 45
STABLE_FOR_SECONDS = 3
ELEMENT_WAIT_SECONDS = 10
DELAY_BETWEEN_TESTS = 1

# Important: if something goes wrong, stop rather than risk
# associating a late Loora response with the next test.
STOP_ON_FAILURE = True


FIELDNAMES = [
    "id",
    "attempt",
    "learner_utterance",
    "gold_correction",
    "error_category",
    "utterance_type",
    "case_type",
    "expected_action",
    "loora_response",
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
    Read the Android UI from one XML snapshot.

    This avoids StaleElementReferenceException when
    Loora's Compose UI recomposes.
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

        if not text:
            continue

        bounds = element.attrib.get(
            "bounds",
            "",
        )

        match = BOUNDS_PATTERN.match(
            bounds
        )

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


def send_utterance(driver, utterance):
    """
    Send the learner utterance exactly as written.

    Loora is NOT told that the sentence contains an error
    and is NOT asked to correct it.
    """

    wait = WebDriverWait(
        driver,
        ELEMENT_WAIT_SECONDS,
    )

    input_box = wait.until(
        lambda d: d.find_element(
            By.CLASS_NAME,
            "android.widget.EditText",
        )
    )

    input_box.clear()

    input_box.send_keys(
        utterance
    )

    send_button = wait.until(
        lambda d: d.find_element(
            By.XPATH,
            "//android.widget.TextView"
            "[@text='Send']/..",
        )
    )

    send_button.click()


def wait_for_response(
    driver,
    utterance,
):
    """
    Find the Loora response appearing beneath the learner's
    newly submitted utterance.

    This is more robust than comparing response text with
    previous responses, because Loora may repeat the exact
    same correction phrase across different tests.
    """

    deadline = (
        time.time()
        + RESPONSE_TIMEOUT
    )

    prompt_seen = False
    prompt_last_seen = None

    last_candidate = None
    stable_since = None

    while time.time() < deadline:

        try:
            texts = visible_texts(
                driver
            )

            # User messages are right-aligned.
            prompt_candidates = [
                item
                for item in texts
                if (
                    item["text"] == utterance
                    and item["x"] >= 200
                )
            ]

            candidate = None

            if prompt_candidates:

                prompt_seen = True
                prompt_last_seen = time.time()

                prompt_item = max(
                    prompt_candidates,
                    key=lambda item: item["y"],
                )

                prompt_y = prompt_item["y"]

                # Loora messages are left-aligned.
                response_candidates = [
                    item
                    for item in texts
                    if (
                        item["x"] < 200
                        and item["y"] > prompt_y
                        and item["text"]
                        not in UI_TEXT
                    )
                ]

                if response_candidates:
                    candidate = max(
                        response_candidates,
                        key=lambda item: item["y"],
                    )["text"]

            elif (
                prompt_seen
                and prompt_last_seen is not None
                and time.time()
                - prompt_last_seen
                > 1
            ):
                """
                If the user's bubble has scrolled off screen after
                the response appeared, use the lowest visible
                Loora message as a fallback.
                """

                response_candidates = [
                    item
                    for item in texts
                    if (
                        item["x"] < 200
                        and item["text"]
                        not in UI_TEXT
                    )
                ]

                if response_candidates:
                    candidate = max(
                        response_candidates,
                        key=lambda item: item["y"],
                    )["text"]

            if candidate:

                if (
                    candidate
                    != last_candidate
                ):
                    last_candidate = (
                        candidate
                    )

                    stable_since = (
                        time.time()
                    )

                elif (
                    stable_since is not None
                    and
                    time.time()
                    - stable_since
                    >= STABLE_FOR_SECONDS
                ):
                    return candidate

        except Exception as exc:
            print(
                "Temporary response-read "
                f"error: "
                f"{type(exc).__name__}: "
                f"{exc}"
            )

        time.sleep(0.5)

    return None


def load_test_items():
    if not os.path.exists(
        INPUT_FILE
    ):
        raise FileNotFoundError(
            f"Could not find {INPUT_FILE}"
        )

    with open(
        INPUT_FILE,
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        reader = csv.DictReader(
            file
        )

        required = {
            "id",
            "learner_utterance",
            "gold_correction",
            "error_category",
            "utterance_type",
            "case_type",
            "expected_action",
        }

        actual = set(
            reader.fieldnames or []
        )

        missing = (
            required - actual
        )

        if missing:
            raise ValueError(
                "Input CSV is missing columns: "
                + ", ".join(
                    sorted(missing)
                )
            )

        return list(reader)


def load_result_state():
    """
    Determine the latest status for every test.

    Also count how many attempts have already been made.

    Latest status:
        captured    -> skip
        timeout     -> retry
        error       -> retry
        interrupted -> retry
    """

    latest_status = {}
    attempt_counts = {}

    if not os.path.exists(
        RESULTS_FILE
    ):
        return (
            latest_status,
            attempt_counts,
        )

    with open(
        RESULTS_FILE,
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(
            file
        )

        for row in reader:

            test_id = row.get(
                "id"
            )

            status = (
                row.get(
                    "status",
                    "",
                )
                .strip()
                .lower()
            )

            if not test_id:
                continue

            try:
                test_id = int(
                    test_id
                )

            except ValueError:
                continue

            latest_status[
                test_id
            ] = status

            attempt_counts[
                test_id
            ] = (
                attempt_counts.get(
                    test_id,
                    0,
                )
                + 1
            )

    return (
        latest_status,
        attempt_counts,
    )


def write_result(
    writer,
    file,
    row,
    attempt,
    response,
    status,
    error_message,
):
    writer.writerow({
        "id": row["id"],
        "attempt": attempt,

        "learner_utterance":
            row["learner_utterance"],

        "gold_correction":
            row["gold_correction"],

        "error_category":
            row["error_category"],

        "utterance_type":
            row["utterance_type"],

        "case_type":
            row["case_type"],

        "expected_action":
            row["expected_action"],

        "loora_response":
            response,

        "timestamp":
            datetime.now().isoformat(),

        "status":
            status,

        "error":
            error_message,
    })

    # Save immediately.
    file.flush()


def main():

    items = load_test_items()

    print(
        f"Loaded {len(items)} "
        "grammar benchmark items."
    )

    errors = sum(
        row["case_type"] == "error"
        for row in items
    )

    controls = sum(
        row["case_type"] == "control"
        for row in items
    )

    print(
        f"Error items: {errors}"
    )

    print(
        f"Control items: {controls}"
    )

    (
        latest_status,
        attempt_counts,
    ) = load_result_state()

    completed = {
        test_id
        for test_id, status
        in latest_status.items()
        if status == "captured"
    }

    print(
        f"{len(completed)} "
        "tests already captured."
    )

    print(
        "Connecting to Appium..."
    )

    driver = create_driver()

    file_exists = os.path.exists(
        RESULTS_FILE
    )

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

            for position, row in enumerate(
                items,
                start=1,
            ):

                test_id = int(
                    row["id"]
                )

                if test_id in completed:

                    print(
                        f"Skipping completed "
                        f"test {test_id}"
                    )

                    continue

                attempt = (
                    attempt_counts.get(
                        test_id,
                        0,
                    )
                    + 1
                )

                utterance = row[
                    "learner_utterance"
                ]

                print()
                print("=" * 80)

                print(
                    f"TEST "
                    f"{position}/{len(items)}"
                )

                print(
                    f"ID: {test_id}"
                )

                print(
                    "Type: "
                    f"{row['utterance_type']}"
                )

                print(
                    "Category: "
                    f"{row['error_category']}"
                )

                print(
                    "Case: "
                    f"{row['case_type']}"
                )

                print(
                    f"Utterance: "
                    f"{utterance}"
                )

                print("=" * 80)

                response = ""
                status = "error"
                error_message = ""

                try:

                    send_utterance(
                        driver,
                        utterance,
                    )

                    print(
                        "Sent. Waiting for Loora..."
                    )

                    response = wait_for_response(
                        driver,
                        utterance,
                    )

                    if response:

                        status = "captured"

                        print()
                        print("Loora:")
                        print(response)

                    else:

                        status = "timeout"

                        error_message = (
                            "No stable Loora response "
                            f"detected within "
                            f"{RESPONSE_TIMEOUT} seconds."
                        )

                        print()
                        print(
                            error_message
                        )

                except KeyboardInterrupt:

                    status = "interrupted"

                    error_message = (
                        "Run interrupted by user."
                    )

                    print()
                    print(
                        "Run interrupted."
                    )

                    write_result(
                        writer,
                        file,
                        row,
                        attempt,
                        response,
                        status,
                        error_message,
                    )

                    print(
                        f"Saved test "
                        f"{test_id}: "
                        f"{status}"
                    )

                    break

                except Exception as exc:

                    status = "error"

                    error_message = (
                        f"{type(exc).__name__}: "
                        f"{exc}"
                    )

                    print()
                    print(
                        f"ERROR: "
                        f"{error_message}"
                    )

                write_result(
                    writer,
                    file,
                    row,
                    attempt,
                    response,
                    status,
                    error_message,
                )

                print(
                    f"Saved test "
                    f"{test_id}: "
                    f"{status}"
                )

                attempt_counts[
                    test_id
                ] = attempt

                if (
                    STOP_ON_FAILURE
                    and status
                    in {
                        "error",
                        "timeout",
                    }
                ):

                    print()
                    print(
                        "Stopping after failure "
                        "to avoid mismatching "
                        "responses with later tests."
                    )

                    print(
                        "Fix Loora/Appium and "
                        "run the script again."
                    )

                    break

                time.sleep(
                    DELAY_BETWEEN_TESTS
                )

    finally:

        try:
            driver.quit()

        except Exception:
            pass

    print()
    print("=" * 80)
    print("Run finished.")
    print(
        f"Results saved to: "
        f"{RESULTS_FILE}"
    )
    print("=" * 80)


if __name__ == "__main__":
    main()