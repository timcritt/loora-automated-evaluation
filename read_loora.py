from appium import webdriver
from appium.options.android import UiAutomator2Options
from selenium.webdriver.common.by import By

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
    options=options
)

try:
    text_views = driver.find_elements(By.CLASS_NAME, "android.widget.TextView")

    for element in text_views:
        text = element.text.strip()
        if text:
            print(text)

finally:
    driver.quit()