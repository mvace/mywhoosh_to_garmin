from dotenv import load_dotenv
from datetime import datetime
import os

from garminconnect import Garmin

load_dotenv()

TOKEN_STORE = "~/.garminconnect"


class GarminSession:
    def __init__(self):
        self.email = os.getenv("GC_EMAIL")
        self.password = os.getenv("GC_PASSWORD")
        self.client = None

    def __enter__(self):
        self.login()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.client = None

    def login(self):
        if not self.email or not self.password:
            raise RuntimeError("GC_EMAIL and GC_PASSWORD must be set in .env")
        self.client = Garmin(self.email, self.password)
        # Reuses the cached OAuth tokens while they are valid and stores fresh
        # ones after a full login, so this rarely hits Garmin's SSO endpoint.
        # If the account uses MFA, the first run prompts for a code.
        self.client.login(TOKEN_STORE)
        print("Logged into Garmin.")

    def get_synced_starts(self, since):
        """When each existing activity started, as UTC 'YYYY-MM-DD HH:MM'.

        Start time identifies a ride far more reliably than its duration, which
        Garmin and MyWhoosh round differently.
        """
        activities = self.client.get_activities_by_date(since)
        starts = {
            datetime.strptime(
                activity["startTimeGMT"], "%Y-%m-%d %H:%M:%S"
            ).strftime("%Y-%m-%d %H:%M")
            for activity in activities
        }
        print(f"Garmin - {len(activities)} activities since {since}.")
        return starts

    def upload_activities(self, files):
        uploaded = 0
        for path in files:
            name = os.path.basename(path)
            try:
                self.client.upload_activity(path)
            except Exception as e:
                # Garmin answers with a conflict for a ride it already holds.
                if "409" in str(e) or "Conflict" in str(e):
                    print(f"{name} was already in Garmin.")
                else:
                    print(f"Could not upload {name}: {e}")
                continue
            uploaded += 1
            print(f"Uploaded {name}.")
        print(f"{uploaded} of {len(files)} activities uploaded to Garmin.")
        return uploaded
