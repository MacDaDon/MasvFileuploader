import os
import mysql.connector
import time
from datetime import datetime
import schedule

# Windows network authentication
import win32net

# ==========================
# CONFIG
# ==========================

# Network share
SHARE_PATH = r"\\172.31.14.180\C$"

# Folder we will scan
ROOT_FOLDER = r"\\172.31.14.180\C$\Signiant\DMS_AFRICA"

share_user = r"Administrator"
share_pass = r"/@MJT;aG:!R|3m*[Mt(7"

mysql_host = "172.31.14.60"
mysql_user = "Roney"
mysql_password = "fdsdgfdg5285&*("
mysql_database = "adlytics"


# ==========================
# NETWORK AUTHENTICATION
# ==========================

def mount_network_share():

    try:
        print("\nConnecting to network share:", SHARE_PATH)

        use_info = {
            'remote': SHARE_PATH,
            'username': share_user,
            'password': share_pass,
            'domain': None
        }

        win32net.NetUseAdd(None, 2, use_info)

        print("✅ Authenticated successfully")
        return True

    except Exception as e:
        print("⚠ Share connection may already exist or failed:", e)
        return True


# ==========================
# MYSQL CONNECTION
# ==========================

def get_mysql_conn():

    return mysql.connector.connect(
        host=mysql_host,
        user=mysql_user,
        password=mysql_password,
        database=mysql_database
    )


# ==========================
# MAIN PROCESS
# ==========================

def process_dms_africa():

    print("\n===============================")
    print("Running DMS AFRICA Scan:", datetime.now())
    print("===============================\n")

    # Step 1 — Authenticate to server
    if not mount_network_share():
        print("Stopping — network authentication failed")
        return

    try:
        conn = get_mysql_conn()
        cursor = conn.cursor(dictionary=True)
    except Exception as e:
        print("❌ DB connection failed:", e)
        return

    cursor.execute("SELECT COALESCE(MAX(id),0) AS last_id FROM Upload_Masv_log")
    last_id = cursor.fetchone()["last_id"]

    inserted = 0

    # ==========================
    # SCAN ROOT
    # ==========================

    try:
        senders = os.listdir(ROOT_FOLDER)
    except Exception as e:
        print("❌ Cannot access root folder:", e)
        return

    for sender in senders:

        sender_path = os.path.join(ROOT_FOLDER, sender)

        if not os.path.isdir(sender_path):
            continue

        print(f"\n📁 Sender Folder: {sender}")

        try:
            file_ids = os.listdir(sender_path)
        except Exception as e:
            print("⚠ Cannot access sender folder:", e)
            continue

        for file_id in file_ids:

            file_id_path = os.path.join(sender_path, file_id)

            if not os.path.isdir(file_id_path):
                continue

            print(f"\n🔎 Checking file_id: {file_id}")

            # ==========================
            # QUERY DB
            # ==========================

            try:

                cursor.execute("""
                    SELECT flightcode, advertiser, product, campaign, date_added
                    FROM mediahost_services.dms_africa_uploads
                    WHERE file_id = %s
                """, (file_id,))

                row = cursor.fetchone()

            except Exception as e:
                print("⚠ DB query failed:", e)
                continue

            if not row:
                print("⏭ No DB record found — skipping folder")
                continue

            flightcode = row["flightcode"]
            advertiser = row["advertiser"]
            brand = row["product"]
            campaign = row["campaign"]
            dt = row["date_added"]

            print("✔ DB Record Found")
            print("   Flightcode:", flightcode)
            print("   Advertiser:", advertiser)
            print("   Brand:", brand)
            print("   Campaign:", campaign)

            # ==========================
            # FILE SCAN
            # ==========================

            try:
                files = os.listdir(file_id_path)
            except Exception as e:
                print("⚠ Cannot access file_id folder:", e)
                continue

            if not files:
                print("⏭ Folder empty — skipping")
                continue

            for filename in files:

                full_path = os.path.join(file_id_path, filename)

                if os.path.isdir(full_path):
                    continue

                print("📄 Found file:", filename)

                cursor.execute("""
                    SELECT COUNT(*) AS cnt
                    FROM Upload_Masv_log
                    WHERE sender=%s AND filename=%s
                """, (sender, filename))

                result = cursor.fetchone()

                if result["cnt"] > 0:
                    print("⏭ Already logged — skipping")
                    continue

                last_id += 1

                insert_sql = """
                    INSERT INTO Upload_Masv_log
                    (id, sender, order_number, flightcode, advertiser, brand, campaign,
                     type, duration, dt, filename)
                    VALUES (%s,%s,'',%s,%s,%s,%s,NULL,NULL,%s,%s)
                """

                try:

                    cursor.execute(insert_sql, (
                        last_id,
                        sender,
                        flightcode,
                        advertiser,
                        brand,
                        campaign,
                        dt,
                        filename
                    ))

                    conn.commit()

                    inserted += 1

                    print("✅ Inserted:", filename)

                except Exception as e:
                    print("❌ Insert failed:", e)

    cursor.close()
    conn.close()

    print("\n===============================")
    print("SCAN COMPLETE")
    print("Files inserted:", inserted)
    print("===============================\n")


# ==========================
# SCHEDULER
# ==========================

if __name__ == "__main__":

    process_dms_africa()

    schedule.every(1).hours.do(process_dms_africa)

    print("Scheduler running every 1 hour...")

    while True:
        schedule.run_pending()
        time.sleep(5)