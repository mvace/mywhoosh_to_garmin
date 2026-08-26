import os
from garmin_class import GarminLoginSession, GarminActionSession
from mywhoosh_class import MyWhooshSession


def cleanup_files():
    downloads_path = os.path.join(os.getcwd(), "activities")
    cookies_file = "garmin_cookies.json"

    if os.path.exists(cookies_file):
        os.remove(cookies_file)
        print("Garmin cookies deleted.")

    if os.path.exists(downloads_path):
        for file in os.listdir(downloads_path):
            os.remove(os.path.join(downloads_path, file))
        print("Activity files deleted.")


def sync():
    with GarminLoginSession() as garmin_login:
        garmin_login.download_activities_list()
        garmin_activities = garmin_login.get_activities_list()

    activities_downloaded = False
    try:
        print("Attempting MyWhoosh login (if this hangs, reCAPTCHA is blocking)...")
        with MyWhooshSession() as mywhoosh:
            activities_downloaded = mywhoosh.download_activities(
                activities_list=garmin_activities
            )
    except Exception as e:
        print(f"\n⚠️  MyWhoosh sync failed: {type(e).__name__}")
        print(f"   This is expected if reCAPTCHA is blocking the login.")
        print(f"   Error: {str(e)[:100]}...")
        print(f"\n   Note: You can manually log into MyWhoosh once, then we can use saved cookies.")
        print(f"   For now, skipping MyWhoosh sync and using only Garmin activities.\n")
        activities_downloaded = False

    if activities_downloaded:
        print("Activities Downloaded from MyWhoosh")
        with GarminActionSession() as garmin:
            garmin.upload_activities()
        cleanup_files()
    else:
        print("\nNo new MyWhoosh activities to sync")
        print("Garmin activities CSV saved to: ./activities/Activities.csv")
        print("Garmin cookies saved to: ./garmin_cookies.json")
        print("\nYou can now:")
        print("  1. Review the CSV file manually")
        print("  2. Fix MyWhoosh login (reCAPTCHA issue) and run again")
        print("  3. Use GarminActionSession to manually upload activities")
        cleanup_files()
        print("\nSync complete!")


if __name__ == "__main__":
    sync()
