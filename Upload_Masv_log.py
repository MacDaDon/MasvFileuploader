import os
import json
import mysql.connector
import re
import time
from datetime import datetime, timedelta
import schedule

# NEW: required for proper Windows network authentication
import win32net
import win32netcon

# ==========================
#      CONFIG
# ==========================

# UNC share
SHARE_PATH = r"\\172.31.14.180\C$"

# After mount, use the LOCAL PATH
FOLDER_PATH = r"\\172.31.14.180\C$\Users\Administrator\Desktop\Projects\masv_downloader\download_meta"

share_user = r"Administrator"
share_pass = r"/@MJT;aG:!R|3m*[Mt(7"

mysql_host = "172.31.14.60"
mysql_user = "Roney"
mysql_password = "fdsdgfdg5285&*("
mysql_database = "adlytics"

TS_REGEX = re.compile(r"(\d{12})")


# ==========================
#   NETWORK AUTHENTICATION
# ==========================

def mount_network_share():
    """
    Uses Windows API (NetUseAdd) to authenticate to:
    \\172.31.14.180\C$
    """
    try:
        print("\nConnecting to network share...")

        use_info = {
            'remote': SHARE_PATH,
            'username': share_user,
            'password': share_pass,
            'domain': None
        }

        win32net.NetUseAdd(None, 2, use_info)

        print("✅ Authenticated successfully:", SHARE_PATH)
        return True

    except Exception as e:
        print("❌ Network authentication failed:", e)
        return False


# ==========================
#      PROCESS FILES
# ==========================

def extract_dt_from_filename(filename):
    m = TS_REGEX.search(filename)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y%m%d%H%M")
    except Exception:
        return None


def get_mysql_conn():
    return mysql.connector.connect(
        host=mysql_host,
        user=mysql_user,
        password=mysql_password,
        database=mysql_database
    )


def process_recent_files():
    print("\n=== Running MASV JSON Scan ===", datetime.now())

    # Step 1: Authenticate to 172.31.14.180
    if not mount_network_share():
        print("Stopping — authentication failed.")
        return

    cutoff = datetime.now() - timedelta(days=3)
    recent = []

    # Step 2: Scan the remote folder
    try:
        for name in os.listdir(FOLDER_PATH):
            if not name.lower().endswith(".json"):
                continue

            dt = extract_dt_from_filename(name)
            if dt and dt >= cutoff:
                recent.append((dt, name))

    except Exception as e:
        print("Folder access error:", e)
        return

    if not recent:
        print("No JSON files within last 3 days.")
        return

    # newest files first
    recent.sort(key=lambda t: t[0], reverse=True)

    # Step 3: DB connection
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()
    except Exception as e:
        print("DB connection error:", e)
        return

    cursor.execute("SELECT COALESCE(MAX(id), 0) FROM Upload_Masv_log")
    last_id = cursor.fetchone()[0]

    inserted = 0

    # Step 4: Process each JSON file
    for file_dt, filename in recent:

        # Check duplicate dt + filename
        cursor.execute("""
            SELECT COUNT(*) 
            FROM Upload_Masv_log 
            WHERE dt = %s AND filename = %s
        """, (file_dt.strftime("%Y-%m-%d %H:%M:%S"), filename))

        if cursor.fetchone()[0] > 0:
            print("Already inserted:", filename)
            continue

        path = os.path.join(FOLDER_PATH, filename)

        try:
            with open(path, "r") as fh:
                data = json.load(fh)
        except Exception as e:
            print("Bad JSON:", filename, e)
            continue

        sender = data.get("sender email", "")
        order_num = data.get("Adstream Order Number", "")
        advertiser = data.get("Advertiser", "")
        brand = data.get("Brand", "")
        campaign = data.get("Campaign", "")

        last_id += 1

        insert_sql = """
            INSERT INTO Upload_Masv_log
            (id, sender, order_number, flightcode, advertiser, brand, campaign, 
             type, duration, dt, filename)
            VALUES (%s, %s, %s, '', %s, %s, %s, NULL, NULL, %s, %s)
        """

        try:
            cursor.execute(insert_sql, (
                last_id,
                sender,
                order_num,
                advertiser,
                brand,
                campaign,
                file_dt.strftime("%Y-%m-%d %H:%M:%S"),
                filename
            ))
            conn.commit()
            inserted += 1
            print("Inserted:", filename)

        except Exception as e:
            print("Insert failed:", filename, e)

    cursor.close()
    conn.close()
    print(f"\n=== DONE. Inserted {inserted} file(s). ===\n")


# ==========================
#         SCHEDULER
# ==========================

if __name__ == "__main__":
    process_recent_files()
    schedule.every(1).hours.do(process_recent_files)

    print("Scheduler running every 1 hour...")

    while True:
        schedule.run_pending()
        time.sleep(5)
