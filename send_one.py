import time

from appium import webdriver
from appium.options.android import UiAutomator2Options
from selenium.webdriver.common.by import By


PROMPT = "What is your favourite ancient civilization?"


options = UiAutomator2Options()
options.platform_name = "Android"
options.automation_name = "UiAutomator2"
options.udid = "emulator-5554"
options.app_package = "com.loora.app"
options.app_activity = ".MainActivityDefault"
options.no_reset = True
options.new_command_timeout = 600


driver = webdriver.Remote(
    "http://127.0.0.1:4723",
    options=options,
)


def visible_texts():
    elements = driver.find_elements(By.CLASS_NAME, "android.widget.TextView")

    results = []

    for element in elements:
        text = element.text.strip()

        if not text:
            continue

        results.append({
            "text": text,
            "x": element.rect["x"],
            "y": element.rect["y"],
        })

    return results


try:
    before = {
        item["text"]
        for item in visible_texts()
    }

    input_box = driver.find_element(
        By.CLASS_NAME,
        "android.widget.EditText",
    )

    input_box.send_keys(PROMPT)

    send_button = driver.find_element(
        By.XPATH,
        "//android.widget.TextView[@text='Send']/..",
    )

    send_button.click()

    print(f"Sent: {PROMPT}")
    print("Waiting for Loora...")

    deadline = time.time() + 30
    response = None

    while time.time() < deadline:
        texts = visible_texts()

        for item in texts:
            text = item["text"]

            # Loora messages are left-aligned.
            is_loora_message = item["x"] < 200

            is_new = text not in before

            is_ui_text = text in {
                "Daily lesson",
                "Enter text",
                "Send",
            }

            if is_loora_message and is_new and not is_ui_text:
                response = text

        if response:
            # Give Loora a little time in case the text
            # is still being generated.
            time.sleep(2)

            texts = visible_texts()

            candidates = [
                item["text"]
                for item in texts
                if item["x"] < 200
                and item["text"] not in before
                and item["text"] not in {
                    "Daily lesson",
                    "Enter text",
                    "Send",
                }
            ]

            if candidates:
                response = candidates[-1]
                break

        time.sleep(0.5)

    if response:
        print()
        print("Loora:")
        print(response)
    else:
        print("No response detected within 30 seconds.")

finally:
    driver.quit()