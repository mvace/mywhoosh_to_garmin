from playwright.sync_api import sync_playwright, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from dotenv import load_dotenv
import os
import csv

load_dotenv()


class MyWhooshSession:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.email = os.getenv("MW_EMAIL")
        self.password = os.getenv("MW_PASSWORD")
        self.downloads_path = os.path.join(os.getcwd(), "activities")
        os.makedirs(self.downloads_path, exist_ok=True)
        self.headless = False

    def __enter__(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.login()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.page:
            self.page.close()
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def login(self):
        url = "https://event.mywhoosh.com/auth/login"

        self.page.goto(url, wait_until="load")
        self.accept_cookies()
        self.page.wait_for_selector("#email", state="visible")
        self.page.fill("#email", self.email)
        self.page.locator("#email").blur()
        self.page.wait_for_timeout(2000)

        self.page.wait_for_selector("#password", state="visible")
        self.page.fill("#password", self.password)
        self.page.locator("#password").blur()
        self.page.wait_for_timeout(2000)

        # Debug: check field values
        email_value = self.page.input_value("#email")
        password_value = self.page.input_value("#password")
        print(f"Email field value: '{email_value}'")
        print(f"Password field value: '{password_value}'")

        self.page.wait_for_selector("button.btn-universal", state="visible")
        submit_button = self.page.locator("button.btn-universal")

        # Click the reCAPTCHA checkbox (the visual "I'm not a robot" checkbox)
        try:
            print("Clicking reCAPTCHA checkbox...")
            # The reCAPTCHA checkbox is typically the first checkbox in the iframe
            recaptcha_checkbox = self.page.locator('iframe[src*="recaptcha"]').first
            if recaptcha_checkbox.count() > 0:
                # Try to click inside the frame
                self.page.evaluate("""
                    const frames = document.querySelectorAll('iframe[src*="recaptcha"]');
                    for (let frame of frames) {
                        try {
                            const doc = frame.contentDocument;
                            const checkbox = doc.querySelector('input[type="checkbox"]');
                            if (checkbox) {
                                checkbox.click();
                                console.log('Clicked reCAPTCHA checkbox');
                                break;
                            }
                        } catch (e) {
                            console.log('Could not access iframe:', e);
                        }
                    }
                """)
            self.page.wait_for_timeout(3000)
        except Exception as e:
            print(f"Could not interact with reCAPTCHA: {e}")
            print("Waiting for reCAPTCHA to auto-solve...")

        # Wait for button to be enabled (up to 10 seconds)
        max_waits = 100
        for i in range(max_waits):
            if submit_button.is_enabled():
                print(f"Button enabled after {i * 100}ms")
                break
            self.page.wait_for_timeout(100)
            if i % 10 == 0:
                is_enabled = submit_button.is_enabled()
                print(f"Button enabled check at {i * 100}ms: {is_enabled}")

        if not submit_button.is_enabled():
            print("WARNING: Button is still disabled")
            # Take screenshot and debug
            self.page.screenshot(path="mywhoosh_login_debug.png")
            print("Screenshot saved to mywhoosh_login_debug.png")

            # Check for other form elements
            form_elements = self.page.query_selector_all("input, textarea, select, button, [role='checkbox']")
            print(f"Found {len(form_elements)} form elements")
            for elem in form_elements[:15]:
                try:
                    tag = elem.evaluate("e => e.tagName")
                    elem_id = elem.evaluate("e => e.id")
                    elem_type = elem.evaluate("e => e.type")
                    elem_value = elem.evaluate("e => e.value")
                    elem_class = elem.evaluate("e => e.className")
                    disabled = elem.evaluate("e => e.disabled")
                    print(f"  {tag}#{elem_id} type={elem_type} value={elem_value} class={elem_class} disabled={disabled}")
                except:
                    pass
            print("Attempting click anyway...")

        submit_button.click()
        self.page.wait_for_timeout(2000)
        print("Logged into MyWhoosh.")

    def accept_cookies(self):
        self.page.wait_for_selector(
            'button[data-testid="uc-accept-all-button"]', state="visible"
        )
        self.page.click('button[data-testid="uc-accept-all-button"]')
        self.page.wait_for_timeout(2000)
        print("MyWhoosh cookies accepted.")

    def download_activities(self, activities_list):
        url = "https://event.mywhoosh.com/user/activities#activities"
        self.page.goto(url, wait_until="load")
        self.page.wait_for_timeout(2000)
        while True:
            try:
                load_more_button = self.page.locator("button.ldmore")
                expect(load_more_button).to_be_visible(timeout=5000)
                load_more_button.click()
                self.page.wait_for_timeout(333)
            except PlaywrightTimeoutError:
                print("MyWhoosh - All activities loaded.")
                break
        self.page.wait_for_timeout(2000)
        data = []
        self.page.wait_for_selector(
            "div.results.table-responsive.container table.table.align-middle tbody",
            state="visible",
        )
        rows = self.page.query_selector_all(
            "div.results.table-responsive.container table.table.align-middle tbody tr"
        )

        activities_download_counter = 0
        for row in rows:
            cells = row.query_selector_all("td")
            row_data = [cell.inner_text() for cell in cells]
            date = row_data[0].split("/")
            date = f"{date[2]}-{date[1]}-{date[0]}"
            time = row_data[7].split(".")
            activity = f"{date}, {time[0]}"
            data.append(activity)
            print(activity)
            if activity in activities_list:
                print("Activity already synced.")
            else:
                print("New activity.")
                with self.page.expect_download() as download_info:
                    download_button = row.query_selector("button.btnDownload")
                    download_button.click()
                download = download_info.value
                download.save_as(
                    os.path.join(self.downloads_path, download.suggested_filename)
                )
                activities_download_counter += 1
                self.page.wait_for_timeout(2000)
        if activities_download_counter:
            return True
        else:
            return False
