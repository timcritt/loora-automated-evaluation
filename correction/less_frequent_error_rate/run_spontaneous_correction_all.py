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
    "loora_spontaneous_correction_5_sessions_100_turns.csv"
)

RESULTS_FILE = (
    "loora_spontaneous_correction_all_100_results.csv"
)

RESPONSE_TIMEOUT = 45
STABLE_FOR_SECONDS = 3
ELEMENT_WAIT_SECONDS = 10
DELAY_BETWEEN_TURNS = 1

# Stop rather than risk assigning a late response
# to the following test.
STOP_ON_FAILURE = True


UI_TEXT = {
    "Daily lesson",
    "Enter text",
    "Send",
}


BOUNDS_PATTERN = re.compile(
    r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]"
)


FIELDNAMES = [
    "global_turn",
    "session_id",
    "session_turn",
    "topic",
    "attempt",
    "learner_utterance",
    "case_type",
    "expected_action",
    "error_category",
    "gold_correction",
    "loora_response",
    "timestamp",
    "status",
    "error",
]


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
    Read the current Android UI using a single XML snapshot.

    This avoids stale-element problems when Loora's
    Compose UI recomposes.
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
    Send only the conversational learner utterance.

    Loora receives no indication that this is a
    grammar test.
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
    Find the Loora response associated with the newly
    submitted learner utterance.

    User messages are right-aligned.
    Loora messages are left-aligned.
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
                prompt_last_seen = (
                    time.time()
                )

                prompt_item = max(
                    prompt_candidates,
                    key=lambda item: item["y"],
                )

                prompt_y = (
                    prompt_item["y"]
                )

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
                and prompt_last_seen
                is not None
                and time.time()
                - prompt_last_seen
                > 1
            ):
                """
                If the user message has scrolled off screen,
                use the lowest visible Loora message.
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

                if candidate != last_candidate:

                    last_candidate = candidate
                    stable_since = time.time()

                elif (
                    stable_since is not None
                    and time.time()
                    - stable_since
                    >= STABLE_FOR_SECONDS
                ):

                    return candidate

        except Exception as exc:

            print(
                "Temporary response-read error: "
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

        rows = list(reader)

    rows.sort(
        key=lambda row: int(
            row["global_turn"]
        )
    )

    if len(rows) != 100:
        raise RuntimeError(
            f"Expected 100 turns, "
            f"but found {len(rows)}."
        )

    return rows


def load_result_state():
    """
    Latest attempt determines whether a turn is complete.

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

            global_turn = row.get(
                "global_turn"
            )

            if not global_turn:
                continue

            try:
                global_turn = int(
                    global_turn
                )

            except ValueError:
                continue

            status = (
                row.get(
                    "status",
                    "",
                )
                .strip()
                .lower()
            )

            latest_status[
                global_turn
            ] = status

            attempt_counts[
                global_turn
            ] = (
                attempt_counts.get(
                    global_turn,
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
        "global_turn":
            row["global_turn"],

        "session_id":
            row["session_id"],

        "session_turn":
            row["session_turn"],

        "topic":
            row["topic"],

        "attempt":
            attempt,

        "learner_utterance":
            row["learner_utterance"],

        "case_type":
            row["case_type"],

        "expected_action":
            row["expected_action"],

        "error_category":
            row["error_category"],

        "gold_correction":
            row["gold_correction"],

        "loora_response":
            response,

        "timestamp":
            datetime.now().isoformat(),

        "status":
            status,

        "error":
            error_message,
    })

    # Persist every turn immediately.
    file.flush()


def main():

    rows = load_test_items()

    target_count = sum(
        row["case_type"]
        == "target_error"
        for row in rows
    )

    control_count = sum(
        row["case_type"]
        == "control"
        for row in rows
    )

    print()
    print("=" * 80)
    print(
        "LOORA SPONTANEOUS CORRECTION BENCHMARK"
    )
    print(
        f"Total turns: {len(rows)}"
    )
    print(
        f"Target errors: {target_count}"
    )
    print(
        f"Controls: {control_count}"
    )
    print(
        "Context: continuous"
    )
    print(
        f"Results: {RESULTS_FILE}"
    )
    print("=" * 80)
    print()

    (
        latest_status,
        attempt_counts,
    ) = load_result_state()

    completed = {
        turn
        for turn, status
        in latest_status.items()
        if status == "captured"
    }

    if completed:

        print(
            f"{len(completed)} turns "
            "already captured."
        )

    print(
        "Connecting to Appium..."
    )

    driver = create_driver()

    file_exists = os.path.exists(
        RESULTS_FILE
    )

    previous_session = None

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

            for row in rows:

                global_turn = int(
                    row["global_turn"]
                )

                session_id = int(
                    row["session_id"]
                )

                session_turn = int(
                    row["session_turn"]
                )

                if (
                    previous_session
                    != session_id
                ):

                    print()
                    print("#" * 80)

                    print(
                        f"TOPIC {session_id}/5: "
                        f"{row['topic']}"
                    )

                    print("#" * 80)

                    previous_session = (
                        session_id
                    )

                if global_turn in completed:

                    print(
                        f"Skipping captured "
                        f"global turn "
                        f"{global_turn}"
                    )

                    continue

                attempt = (
                    attempt_counts.get(
                        global_turn,
                        0,
                    )
                    + 1
                )

                utterance = row[
                    "learner_utterance"
                ]

                print()
                print("-" * 80)

                print(
                    f"GLOBAL TURN "
                    f"{global_turn}/100"
                )

                print(
                    f"Topic: "
                    f"{row['topic']}"
                )

                print(
                    f"Topic turn: "
                    f"{session_turn}/20"
                )

                print(
                    f"You: {utterance}"
                )

                print("-" * 80)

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

                    response = (
                        wait_for_response(
                            driver,
                            utterance,
                        )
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

                    write_result(
                        writer,
                        file,
                        row,
                        attempt,
                        response,
                        status,
                        error_message,
                    )

                    print()
                    print(
                        "Interrupted. "
                        "Current turn saved."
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

                attempt_counts[
                    global_turn
                ] = attempt

                print(
                    f"Saved global turn "
                    f"{global_turn}: "
                    f"{status}"
                )

                if (
                    STOP_ON_FAILURE
                    and status
                    in {
                        "timeout",
                        "error",
                    }
                ):

                    print()
                    print(
                        "Stopping after failure "
                        "to avoid associating a "
                        "late response with the "
                        "next turn."
                    )

                    print(
                        "Run this same script "
                        "again to resume."
                    )

                    break

                time.sleep(
                    DELAY_BETWEEN_TURNS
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
        f"Results: "
        f"{RESULTS_FILE}"
    )
    print("=" * 80)


if __name__ == "__main__":
    main()