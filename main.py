import os

from garmin_class import GarminSession
from mywhoosh_class import MyWhooshSession


def cleanup_files():
    downloads_path = os.path.join(os.getcwd(), "activities")
    if os.path.exists(downloads_path):
        for file in os.listdir(downloads_path):
            os.remove(os.path.join(downloads_path, file))
        print("Activity files deleted.")


def sync():
    with MyWhooshSession() as mywhoosh, GarminSession() as garmin:
        activities = mywhoosh.get_activities()
        if not activities:
            print("No MyWhoosh activities found.")
            return

        # Only look back as far as the oldest ride we might need to sync.
        oldest = min(a["date"] for a in activities if a.get("date"))
        since = mywhoosh.get_activity_date({"date": oldest})
        synced = garmin.get_synced_starts(since)

        new_activities = []
        for activity in activities:
            start = mywhoosh.get_activity_start(activity)
            if start is None:
                print(
                    f"Skipping activity {activity['activityFileId']} - "
                    "MyWhoosh reports no date for it."
                )
            elif start not in synced:
                new_activities.append(activity)

        if not new_activities:
            print("No new MyWhoosh activities to sync.")
            return

        print(f"{len(new_activities)} new activities to sync.")
        files = []
        for activity in new_activities:
            try:
                files.append(mywhoosh.download_activity_file(activity))
            except Exception as e:
                print(f"Could not download {mywhoosh.get_activity_start(activity)}: {e}")

        if files:
            garmin.upload_activities(files)

    cleanup_files()
    print("Sync complete!")


if __name__ == "__main__":
    sync()
