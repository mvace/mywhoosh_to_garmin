from playwright.sync_api import sync_playwright
from selenium_driverless.sync import webdriver as driverless_webdriver
from selenium_driverless.types.by import By
import json
import os
import csv
from dotenv import load_dotenv

load_dotenv()


class GarminLoginSession:
    def __init__(self):
        self.driver = None
        self.driver_options = None
        self.page = None

        self.email = os.getenv("GC_EMAIL")
        self.password = os.getenv("GC_PASSWORD")
        self.headless = False

    def __enter__(self):
        self.driver_options = driverless_webdriver.ChromeOptions()
        self.driver_options.headless = self.headless
        self.driver = driverless_webdriver.Chrome(options=self.driver_options)
        self.login()
        return self

    def __exit__(self, exc_type, exc_value, exc_traceback):
        if self.driver:
            self.driver.quit()

        # Clean up asyncio loop to avoid conflicts with Playwright
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.stop()
        except RuntimeError:
            pass

        if exc_type is not None:
            print(f"Exception occurred: {exc_value}")

    def login(self):
        self.page = "https://connect.garmin.com/signin"
        self.driver.get(self.page, wait_load=True, timeout=60)
        self.driver.sleep(5)

        # First, let's find what input elements exist
        inputs_debug = self.driver.execute_script("""
            var inputs = document.querySelectorAll('input');
            var inputInfo = [];
            inputs.forEach(function(input, idx) {
                inputInfo.push({
                    index: idx,
                    type: input.type,
                    name: input.name,
                    id: input.id,
                    placeholder: input.placeholder,
                    class: input.className
                });
            });
            return inputInfo;
        """)
        print(f"Found inputs: {inputs_debug}")

        # Fill in form using multiple selector strategies
        email_escaped = self.email.replace("'", "\\'")
        password_escaped = self.password.replace("'", "\\'")

        self.driver.execute_script(f"""
            // Try multiple selectors for email
            var emailInput = document.getElementById('email')
                           || document.querySelector('input[type="email"]')
                           || document.querySelector('input[name*="email"]')
                           || document.querySelectorAll('input')[0];

            if (emailInput) {{
                emailInput.value = '{email_escaped}';
                emailInput.focus();
                emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                emailInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                emailInput.dispatchEvent(new Event('blur', {{ bubbles: true }}));
            }}

            // Try multiple selectors for password
            var passwordInput = document.getElementById('password')
                              || document.querySelector('input[type="password"]')
                              || document.querySelector('input[name*="password"]')
                              || document.querySelectorAll('input')[1];

            if (passwordInput) {{
                passwordInput.value = '{password_escaped}';
                passwordInput.focus();
                passwordInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                passwordInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                passwordInput.dispatchEvent(new Event('blur', {{ bubbles: true }}));
            }}
        """)
        print("Email and password entered via JavaScript")
        self.driver.sleep(2)

        # Debug: Check what we have on the page
        print("Debugging page state before submission...")
        page_info = self.driver.execute_script("""
            var info = {
                emailValue: document.getElementById('email')?.value,
                passwordValue: document.getElementById('password')?.value,
                buttonExists: !!document.querySelector("button[data-testid='g__button']"),
                formExists: !!document.querySelector('form'),
                buttonText: document.querySelector("button[data-testid='g__button']")?.textContent,
                currentUrl: window.location.href
            };
            return info;
        """)
        print(f"Page info: {page_info}")

        # Submit using button click
        print("Attempting form submission...")
        self.driver.execute_script("""
            var button = document.querySelector("button[data-testid='g__button']");
            if (button) {
                button.click();
                console.log("Button clicked");
            } else {
                var form = document.querySelector('form');
                if (form) {
                    form.submit();
                    console.log("Form submitted");
                } else {
                    console.log("Neither button nor form found");
                }
            }
        """)
        print("Form submission attempted")
        self.driver.sleep(3)

        # Wait for login to complete (check for URL change or specific elements)
        print("Waiting for login to complete...")
        max_wait = 60
        for i in range(max_wait):
            self.driver.sleep(1)
            try:
                current_url = self.driver.current_url
            except Exception as e:
                # Page might be reloading, this is OK
                print(f"Page reloading... ({i}s)")
                continue

            # Check if we've successfully logged in (away from signin/sso pages)
            if "signin" not in current_url and "sso" not in current_url:
                print(f"✓ Login successful! Redirected to: {current_url}")
                break

            if i % 10 == 0 and i > 0:
                print(f"Still on login page... ({i}s elapsed)")

        print("Logged into Garmin successfully!")
        self.driver.sleep(2)
        self.accept_cookies()
        self.driver.sleep(2)
        self.save_cookies()

    def accept_cookies(self):
        self.driver.sleep(5)
        try:
            cookies_accept_button = self.driver.find_element(
                by=By.ID, value="truste-consent-button", timeout=10
            )
            cookies_accept_button.click()
            print("Garmin cookies accepted.")
        except:
            try:
                # Try alternative selector
                cookies_accept_button = self.driver.find_element(
                    by=By.CSS_SELECTOR, value="button[data-testid*='consent'], button[id*='consent']", timeout=10
                )
                cookies_accept_button.click()
                print("Garmin cookies accepted (alternative selector).")
            except:
                print("Cookies accept button not found - continuing anyway")

    def save_cookies(self):
        cookies = self.driver.get_cookies()
        with open("garmin_cookies.json", "w") as file:
            json.dump(cookies, file)
        print("Garmin cookies saved.")

    def download_activities_list(self):
        downloads_path = os.path.join(os.getcwd(), "activities")
        os.makedirs(downloads_path, exist_ok=True)

        # Set download directory for chrome
        try:
            self.driver.execute_cdp_cmd("Page.setDownloadBehavior", {
                "behavior": "allow",
                "downloadPath": downloads_path
            })
        except:
            print("Could not set download directory via CDP")

        url = "https://connect.garmin.com/modern/activities?activityType=cycling&activitySubType=virtual_ride"
        print(f"Navigating to: {url}")
        self.driver.get(url, wait_load=True, timeout=60)
        self.driver.sleep(3)

        print(f"Current URL: {self.driver.current_url}")

        # Take screenshot for debugging
        self.driver.save_screenshot("activities_page_debug.png")
        print("Screenshot saved to activities_page_debug.png")

        # Scroll to load all activities
        scrollable_div = None
        try:
            scrollable_div = self.driver.find_element(by=By.XPATH, value="//div[@role='main']", timeout=10)
        except:
            try:
                scrollable_div = self.driver.find_element(by=By.CLASS_NAME, value="activity-list", timeout=10)
            except:
                pass

        if scrollable_div:
            previous_height = 0
            max_scrolls = 50
            scroll_count = 0
            while scroll_count < max_scrolls:
                print(f"Scrolling to load activities (scroll {scroll_count + 1}).")
                self.driver.execute_script("arguments[0].scrollBy(0, arguments[0].scrollHeight);", scrollable_div)
                self.driver.sleep(1)
                new_height = self.driver.execute_script("return arguments[0].scrollHeight;", scrollable_div)
                if new_height == previous_height:
                    print("Reached end of activities list")
                    break
                previous_height = new_height
                scroll_count += 1

        # Find and click export button
        export_button = None
        export_selectors = [
            ("xpath", "//button[contains(@class, 'export')]"),
            ("xpath", "//button[contains(text(), 'Export')]"),
            ("css", "button[class*='exportBtn']"),
        ]

        for by_type, selector in export_selectors:
            try:
                if by_type == "xpath":
                    export_button = self.driver.find_element(by=By.XPATH, value=selector, timeout=5)
                else:
                    export_button = self.driver.find_element(by=By.CSS_SELECTOR, value=selector, timeout=5)
                print(f"Found export button with {by_type}: {selector}")
                break
            except:
                continue

        if export_button is None:
            self.driver.save_screenshot("export_button_debug_selenium.png")
            print("Could not find export button - screenshot saved")
            raise Exception("Export button not found")

        # Click export button using JavaScript
        self.driver.execute_script("arguments[0].click();", export_button)
        print("Export button clicked")
        self.driver.sleep(5)

    def get_activities_list(self):
        activities_list = []
        with open("activities/Activities.csv", mode="r", encoding="utf-8") as file:
            activities = csv.reader(file)
            next(activities, None)
            for row in activities:
                date = row[1].split()[0]
                time = row[6]
                activities_list.append(f"{date}, {time}")
        print("Activities List processed")
        return activities_list


class GarminActionSession:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.current_dir = os.getcwd()
        self.downloads_path = os.path.join(os.getcwd(), "activities")
        os.makedirs(self.downloads_path, exist_ok=True)
        self.headless = True

    def __enter__(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.load_cookies()

        return self

    def __exit__(self, exc_type, exc_value, exc_traceback):
        if self.page:
            self.page.close()
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def load_cookies(self):
        cookies_file = "garmin_cookies.json"
        with open(cookies_file, "r") as file:
            cookies = json.load(file)
            playwright_cookies = []
            for cookie in cookies:
                # Handle expiry field
                if "expiry" in cookie:
                    cookie["expires"] = cookie.pop("expiry")
                # Remove fields that Playwright doesn't understand
                cookie.pop("sameSite", None)
                cookie.pop("partitionKey", None)
                cookie.pop("httpOnly", None)
                cookie.pop("secure", None)
                cookie.pop("session", None)

                # Only keep required fields for Playwright
                clean_cookie = {
                    "name": cookie.get("name"),
                    "value": cookie.get("value"),
                    "domain": cookie.get("domain"),
                    "path": cookie.get("path", "/"),
                    "expires": cookie.get("expires")
                }
                playwright_cookies.append(clean_cookie)
            self.context.add_cookies(playwright_cookies)
        print("Garmin cookies loaded.")

    def delete_cookies(self):
        cookies_file = "garmin_cookies.json"
        if cookies_file:
            os.remove("garmin_cookies.json")
        print("Garmin cookies deleted.")

    def delete_files(self):
        directory = self.downloads_path

        for file in os.listdir(directory):
            file_path = os.path.join(directory, file)
            os.remove(file_path)
        print("Files deleted.")

    def download_activities_list(self):
        url = "https://connect.garmin.com/modern/activities?activityType=cycling&activitySubType=virtual_ride"
        self.page.goto(url, wait_until="load")
        self.page.wait_for_load_state()
        self.page.wait_for_timeout(2000)

        # Wait for Cloudflare challenge to complete if present
        try:
            print("Checking for Cloudflare challenge...")
            self.page.wait_for_selector('[data-testid="challenge-error-title"], .challenge-passed', timeout=60000)
            print("Cloudflare check completed")
        except:
            print("No Cloudflare challenge detected (or already passed)")

        # Try to find scrollable container with multiple selectors
        scrollable_div = None
        selectors = ["#scrollableArea", ".activity-list", "[class*='scroll']", "div[role='main']"]
        for selector in selectors:
            try:
                scrollable_div = self.page.locator(selector)
                scrollable_div.wait_for(timeout=5000)
                print(f"Found scrollable div with selector: {selector}")
                break
            except:
                continue

        if scrollable_div is None:
            print("Could not find scrollable area, taking screenshot for debugging")
            self.page.screenshot(path="activities_page_debug.png")
            raise Exception("Could not find scrollable area on activities page")

        previous_height = 0
        max_scrolls = 50
        scroll_count = 0
        while scroll_count < max_scrolls:
            print(f"Dynamically loading full activities list (scroll {scroll_count + 1}).")
            scrollable_div.evaluate(
                "element => element.scrollBy(0, element.scrollHeight)"
            )
            self.page.wait_for_timeout(1000)
            try:
                new_height = scrollable_div.evaluate("element => element.scrollHeight")
            except:
                print("Could not evaluate scrollHeight, assuming end of list")
                break
            if new_height == previous_height:
                print("Reached end of activities list")
                break
            previous_height = new_height
            scroll_count += 1

        # Wait for page to settle after scrolling
        self.page.wait_for_timeout(3000)

        # Find export button with multiple selector attempts
        export_button = None
        export_selectors = [
            'button[class*="exportBtn"]',
            'button[class*="export"]',
            'button:has-text("Export")',
            'button[data-testid*="export"]',
            '[class*="export"]',
            '[data-testid*="export"]',
        ]

        for selector in export_selectors:
            try:
                element = self.page.locator(selector)
                element.wait_for(timeout=3000)
                if element.count() > 0:
                    export_button = element.nth(0)
                    print(f"Found export element with selector: {selector}")
                    break
            except:
                continue

        if export_button is None:
            print("Could not find export button, taking screenshot and inspecting page")
            self.page.screenshot(path="export_button_debug.png")
            print("Screenshot saved to export_button_debug.png")

            # Debug: Show page structure
            all_elements = self.page.query_selector_all("*")
            print(f"Found {len(all_elements)} elements on page")

            # List all buttons and similar elements
            buttons = self.page.locator("button").all()
            print(f"Found {len(buttons)} <button> elements")
            for i, btn in enumerate(buttons[:10]):
                try:
                    text = btn.text_content()
                    classes = btn.get_attribute("class")
                    print(f"Button {i}: text='{text}', class='{classes}'")
                except:
                    pass

            # Look for elements with export in their attributes
            export_elements = self.page.query_selector_all("[class*='export'], [data-testid*='export'], [aria-label*='export']")
            print(f"Found {len(export_elements)} elements with 'export' in attributes")
            for elem in export_elements[:5]:
                try:
                    tag = elem.evaluate("e => e.tagName")
                    text = elem.evaluate("e => e.textContent?.trim()")
                    print(f"Export element: tag={tag}, text='{text}'")
                except:
                    pass

            raise Exception("Could not find export button - see screenshots and debug output")

        with self.page.expect_download() as download_info:
            export_button.click()
        download = download_info.value

        download.save_as(os.path.join(self.downloads_path, download.suggested_filename))
        self.page.wait_for_load_state()
        print("Activities List downloaded.")

    def upload_activities(self):
        upload_files = [
            os.path.join(self.downloads_path, file)
            for file in os.listdir(self.downloads_path)
            if file.endswith(".fit")
        ]
        url = "https://connect.garmin.com/modern/import-data"
        self.page.goto(url, wait_until="load")
        self.page.wait_for_selector(".dzu-input", state="attached")
        self.page.set_input_files(".dzu-input", upload_files)
        self.page.wait_for_timeout(4897)

        import_button = self.page.locator('button[class*="btnPrimary"]').nth(0)
        import_button.wait_for()
        try:
            import_button.wait_for(state="visible", timeout=10000)
            if import_button.is_enabled():
                import_button.click()
            else:
                print("Import button is disabled. Check if the file loaded correctly.")
        except Exception as e:
            print(f"Error with Import button: {e}")
        self.page.wait_for_timeout(5000)

    def get_activities_list(self):
        activities_list = []
        with open("activities/Activities.csv", mode="r", encoding="utf-8") as file:
            activities = csv.reader(file)
            next(activities, None)
            for row in activities:
                date = row[1].split()[0]
                time = row[6]
                activities_list.append(f"{date}, {time}")
        print("Activities List processed")
        return activities_list
