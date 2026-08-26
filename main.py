from garmin_class import GarminLoginSession, GarminActionSession
from mywhoosh_class import MyWhooshSession


def sync():
    with GarminLoginSession() as garmin_login, GarminActionSession() as garmin:
        garmin.download_activities_list()
        garmin_activities = garmin.get_activities_list()

    try:
        with MyWhooshSession() as mywhoosh:
            activities_downloaded = mywhoosh.download_activities(
                activities_list=garmin_activities
            )
    except Exception as e:
        print(f"Error while syncing from MyWhoosh: {e}")
        garmin.delete_cookies()
        garmin.delete_files()
        raise

    if activities_downloaded:
        print("Activities Downloaded")
    else:
        print("No Activities to be synced")
        garmin.delete_cookies()
        garmin.delete_files()
        return

    with GarminActionSession() as garmin:
        garmin.upload_activities()
        garmin.delete_cookies()
        garmin.delete_files()


if __name__ == "__main__":
    sync()
