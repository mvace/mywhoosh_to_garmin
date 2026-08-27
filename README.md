# MyWhoosh to Garmin Sync Activities

A script that automates synchronization of activites from MyWhoosh to Garmin Connect.

## Installation and Setup

### Clone the repository
```bash
git clone https://github.com/mvace/mywhoosh_to_garmin.git
```

### Navigate to project folder
```bash
cd mywhoosh_to_garmin
```

### Create virtual environment
```bash
python -m venv .venv
```

### Activate virtual environment
```bash
source .venv/bin/activate     # macOS / Linux
.\.venv\Scripts\activate      # Windows
```

### Install dependencies
```bash
pip install -r requirements.txt
```

No browser is needed - the script talks to the MyWhoosh and Garmin Connect
APIs directly. If your Garmin account uses multi-factor authentication, the
first run prompts for a code and caches the session in `~/.garminconnect`.


### Configure environment variables
1. Rename `.env.example` to `.env`
2. Open `.env` file and fill in your credentials:
  - MW_EMAIL: Your MyWhoosh account email
  - MW_PASSWORD: Your MyWhoosh account password
  - GC_EMAIL: Your Garmin Connect email
  - GC_PASSWORD: Your Garmin Connect password

### Security Notice
Your credentials are stored locally in the `.env` file on your machine only, and are sent to MyWhoosh and Garmin Connect solely to authenticate with them. The script does not transmit or log them anywhere else. As this is a client-side application, the repository owner and contributors have no access to your personal login information. We recommend reviewing the source code for transparency about credential handling.

Two files are written locally so that logging in again is rarely necessary:

* `~/.garminconnect` - Garmin OAuth tokens, refreshed automatically
* `.mywhoosh_device_id` - a random id MyWhoosh expects to stay the same between runs

Delete either one to force a fresh login.

### Run the script

#### Option 1: Command Line
```bash
python main.py
```

#### Option 2: Using Batch File (Windows)
Simply double-click the `run_script.bat` file in the project folder to execute the script. 

## How it works

Both services are used through their APIs, so no browser is involved.

1. Log in to MyWhoosh and list every activity on the account.
2. Ask Garmin Connect which activities it already holds, going back as far as
   the oldest MyWhoosh ride.
3. Anything MyWhoosh has that Garmin does not - matched on the ride's UTC start
   time - is downloaded as a `.fit` file and uploaded to Garmin.
4. The downloaded files are deleted once the sync finishes.

Activities Garmin already has are skipped, so the script is safe to re-run.

## Prerequisites

* Python 3.11 or newer (developed against 3.14)
* Git

