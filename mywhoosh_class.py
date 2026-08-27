from dotenv import load_dotenv
from datetime import datetime, timezone
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

load_dotenv()

# The website login form is gated behind a reCAPTCHA that cannot be solved
# headlessly, so this talks to the same API the native app uses. The token it
# returns is also accepted by the activity service, so no browser is involved.
API_LOGIN_URL = "https://services.mywhoosh.com/http-service/api/login"
ACTIVITIES_URL = "https://service14.mywhoosh.com/v2/rider/profile/activities"
DOWNLOAD_URL = "https://service14.mywhoosh.com/v2/rider/profile/download-activity-file"
DEVICE_ID_FILE = ".mywhoosh_device_id"
PAGE_SIZE = 50


class MyWhooshSession:
    def __init__(self):
        self.email = os.getenv("MW_EMAIL")
        self.password = os.getenv("MW_PASSWORD")
        self.downloads_path = os.path.join(os.getcwd(), "activities")
        os.makedirs(self.downloads_path, exist_ok=True)
        self.device_id = self.get_device_id()
        self.access_token = None
        self.whoosh_id = None

    def __enter__(self):
        self.login()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.access_token = None

    def get_device_id(self):
        """The API expects a device id that is stable across runs."""
        if os.path.exists(DEVICE_ID_FILE):
            with open(DEVICE_ID_FILE, encoding="utf-8") as f:
                device_id = f.read().strip()
            if device_id:
                return device_id
        device_id = str(uuid.uuid4())
        with open(DEVICE_ID_FILE, "w", encoding="utf-8") as f:
            f.write(device_id)
        return device_id

    def post(self, url, payload, authenticated=True):
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["Authorization"] = f"Bearer {self.access_token}"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        last_error = None
        # The gateway occasionally answers with a bare 403 before letting a
        # client through, so a couple of retries are worth it.
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return json.loads(response.read())
            except urllib.error.HTTPError as e:
                last_error = f"HTTP {e.code}"
                if e.code < 500 and e.code != 403:
                    try:
                        message = json.loads(e.read()).get("message")
                    except (ValueError, OSError):
                        message = None
                    raise RuntimeError(
                        f"MyWhoosh request to {url} failed: {message or last_error}"
                    )
            except urllib.error.URLError as e:
                last_error = str(e.reason)
            time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"MyWhoosh request to {url} failed: {last_error}")

    def login(self):
        if not self.email or not self.password:
            raise RuntimeError("MW_EMAIL and MW_PASSWORD must be set in .env")

        data = self.post(
            API_LOGIN_URL,
            {
                "Username": self.email,
                "Password": self.password,
                "Platform": "Android",
                "Action": 1001,
                "CorrelationId": str(uuid.uuid4()),
                "DeviceId": self.device_id,
                "Authorization": "",
            },
            authenticated=False,
        )

        # Bad credentials come back as HTTP 200 with Success set to false.
        if not data.get("Success"):
            raise RuntimeError(
                f"MyWhoosh login rejected: {data.get('Message', 'unknown error')}"
            )

        self.access_token = data["AccessToken"]
        self.whoosh_id = data.get("WhooshId", "")
        print("Logged into MyWhoosh.")

    def get_activities(self):
        """Every activity on the account, newest first."""
        activities = []
        page = 1
        while True:
            data = self.post(
                ACTIVITIES_URL,
                {"page": page, "limit": PAGE_SIZE, "sortDate": "DESC"},
            )["data"]
            activities.extend(data["results"])
            if page >= data["totalPages"]:
                break
            page += 1
        print(f"MyWhoosh - {len(activities)} activities loaded.")
        return activities

    def utc(self, timestamp):
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)

    def get_activity_start(self, activity):
        """When the ride started, as UTC 'YYYY-MM-DD HH:MM'.

        Returns None for activities the service reports without a date - they
        cannot be matched against Garmin, so syncing them would upload a
        duplicate on every run.
        """
        if not activity.get("date"):
            return None
        return self.utc(activity["date"]).strftime("%Y-%m-%d %H:%M")

    def get_activity_date(self, activity):
        """The ride's UTC date, for bounding the Garmin lookup."""
        return self.utc(activity["date"]).strftime("%Y-%m-%d")

    def download_activity_file(self, activity):
        # The service hands back a short-lived presigned S3 link to the .fit file.
        url = self.post(DOWNLOAD_URL, {"fileId": activity["activityFileId"]})["data"]
        filename = os.path.basename(urllib.parse.urlparse(url).path)
        if not filename.endswith(".fit"):
            filename = f"{activity['activityFileId']}.fit"
        destination = os.path.join(self.downloads_path, filename)
        with urllib.request.urlopen(url, timeout=120) as response:
            content = response.read()
        with open(destination, "wb") as f:
            f.write(content)
        return destination
