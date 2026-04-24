import os
import mysql.connector
import time
from datetime import datetime
import schedule

# Windows network authentication
import win32net


SHARE_PATH = r"\\172.31.14.181\C$"

ROOT_FOLDER = r"\\172.31.14.181\C$\Signiant\DMS_AFRICA"



share_user = r"Administrator"
share_pass = r"/@MJT;aG:!R|3m*[M(7"
mysql_host = "172.31.14.61"
mysql_user = "waltes"
mysql_password = "godifwar2013"
mysql_database = "adlytics"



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


def get_mysql_conn():

    return mysql.connector.connect(
        host=mysql_host,
        user=mysql_user,
        password=mysql_password,
        database=mysql_database
    )


def process_dms_africa():

    print("\n===============================")
    print("Running DMS AFRICA Scan:", datetime.now())
    print("===============================\n")

    if not mount_network_share():
        print("Stopping — network authentication failed")
        return

    try:
        conn = get_mysql_conn()
        cursor = conn.cursor(dictionary=True)
    except Exception as e:
        print("❌ DB connection failed:", e)
        return

    inserted = 0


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

            print(f"\n🔎 Processing TEST file_id: {file_id}")


            try:

                cursor.execute("""
                    SELECT date_added
                    FROM mediahost_services.dms_africa_uploads
                    WHERE file_id = %s
                """, (file_id,))

                row = cursor.fetchone()

            except Exception as e:
                print("⚠ DB query failed:", e)
                continue

            if not row:
                print("⏭ No DB record found — skipping")
                continue

            dt = row["date_added"]

            print("✔ DB Record Found")
            print("   Date Added:", dt)

            try:
                files = os.listdir(file_id_path)
            except Exception as e:
                print("⚠ Cannot access file_id folder:", e)
                continue

            if not files:
                print("⏭ Folder empty — skipping")
                continue

            for filename in files:
                
                if filename.lower() in ["thumbs.db", "desktop.ini"]:
                   print("⏭ Skipping system file:", filename)
                   continue

                full_path = os.path.join(file_id_path, filename)

                if os.path.isdir(full_path):
                    continue

                print("📄 Found file:", full_path)
                db_path = full_path.split("C$\\", 1)[-1]
                db_path = "C:\\" + db_path

                try:
                    filesize = os.path.getsize(full_path)
                except Exception as e:
                    print("⚠ First attempt failed, retrying:", e)
                    time.sleep(0.2)
                    try:
                        filesize = os.path.getsize(full_path)
                    except Exception as e:
                        print("❌ Failed to get file size:", e)
                        filesize = None
                

                cleansed_code = os.path.splitext(filename)[0]

                print(f"📦 Size: {filesize} bytes | Clean name: {cleansed_code}")

                cursor.execute("""
                    SELECT COUNT(*) AS cnt
                    FROM adlytics_test_db.MasvSubmitPortalFiles
                    WHERE cleansed_code=%s AND filename=%s AND date_added=%s
                """, (cleansed_code, filename, dt))

                result = cursor.fetchone()

                if result["cnt"] > 0:
                    print("⏭ Already inserted — skipping")
                    continue

                insert_sql = """
                    INSERT INTO adlytics_test_db.MasvSubmitPortalFiles
                    (
                        assetID,
                        filename,
                        package_name,
                        sender_email,
                        package_path,
                        local_file_path,
                        original_path,
                        date_added,
                        filesize,
                        cleansed_code,
                        portal_id   
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """

                try:

                    cursor.execute(insert_sql, (
                        file_id,
                        filename,
                        filename,
                        sender,
                        db_path,
                        db_path,
                        db_path,
                        dt,
                        filesize,
                        cleansed_code,
                        3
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


if __name__ == "__main__":

    process_dms_africa()

    schedule.every(1).hours.do(process_dms_africa)

    print("Scheduler running every 1 hour...")

    while True:
        schedule.run_pending()
        time.sleep(5)