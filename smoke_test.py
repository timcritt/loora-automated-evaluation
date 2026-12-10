
from appium import webdriver
from appium.options.android import UiAutomator2Options

options = UiAutomator2Options()

options.platform_name = "Android"
options.automation_name = "UiAutomator2"
options.device_name = "Pixel_8"
options.udid = "emulator-5554"
options.app_package = "com.loora.app"
options.no_reset = True

options.set_capability("appium:uiautomator2ServerLaunchTimeout", 120000)
options.set_capability("appium:adbExecTimeout", 60000)

print("Connecting to Appium...")

driver = webdriver.Remote(
    "http://127.0.0.1:4723",
    options=options
)

try:
    print("Appium session established.")
    print("Android version:", driver.capabilities.get("platformVersion"))
    print("Loora installed:", driver.is_app_installed("com.loora.app"))
    print("Screen dimensions:", driver.get_window_size())
    print("SMOKE TEST PASSED")
finally:
    driver.quit()
