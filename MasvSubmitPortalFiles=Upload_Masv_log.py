import os
import mysql.connector
import uuid
import time
import win32net
# ==========================
# CONFIG
# ==========================

mysql_host = "172.31.14.60"
mysql_user = "walter"
mysql_password = "godofwar2013"
mysql_database = "adlytics"

SHARE_PATH = r"\\172.31.14.180\C$"
share_user = r"Administrator"
share_pass = r"/@MJT;aG:!R|3m*[Mt(7"

BASE_PATH = r"\\172.31.14.180\C$\Users\Administrator\Desktop\Projects\masv_downloader\download_meta\\"

TEST_FILENAME = "Media Host Bulk Uploads - 202603250911-metadata.json"


# ==========================
# MYSQL CONNECTION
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
        print("⚠ Share may already be connected or failed:", e)
        return True

def get_conn():
    return mysql.connector.connect(
        host=mysql_host,
        user=mysql_user,
        password=mysql_password,
        database=mysql_database
    )


# ==========================
# COPY ROW
# ==========================

def copy_row():

    if not mount_network_share():
        print("❌ Cannot access network share — stopping")
        return

    if not os.path.exists(BASE_PATH):
        print("❌ BASE_PATH not accessible:", BASE_PATH)
        return

    conn = get_conn()
    cursor = conn.cursor(dictionary=True)

    # get source row
    cursor.execute("""
        SELECT filename, dt, sender
        FROM adlytics.Upload_Masv_log
        WHERE filename = %s
    """, (TEST_FILENAME,))

    rows = cursor.fetchall()

    if not rows:
        print("No rows found.")
        return

    inserted = 0

    for row in rows:

        filename = row["filename"]
        dt = row["dt"]
        sender = row["sender"]


        search_key = filename.split(" - ")[-1]
        search_key = os.path.splitext(search_key)[0]

        print(f"\n🔎 Searching for file containing: {search_key}")

        matched_file = None

        try:
            all_files = os.listdir(BASE_PATH)
        except Exception as e:
            print("❌ Cannot access base path:", e)
            continue

        for f in all_files:

            if f.lower() in ["thumbs.db", "desktop.ini"]:
             continue

            if search_key.lower() in f.lower():
               matched_file = f
               break

        if not matched_file:
           print("⏭ No matching file found — skipping")
           continue

        full_path = os.path.join(BASE_PATH, matched_file)

        print("\n📄 Found file:", full_path)
        db_path = full_path.split("C$\\")[-1]
        db_path = "C$\\" + db_path

        # ==========================
        # SAFE FILESIZE (your logic)
        # ==========================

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

        print("📦 Filesize:", filesize)

        # ==========================
        # CLEANSED CODE
        # ==========================

        cleansed_code = os.path.splitext(filename)[0]

        # ==========================
        # GENERATE UUID
        # ==========================

        asset_id = str(uuid.uuid4())

        # ==========================
        # DUPLICATE CHECK
        # ==========================

        cursor.execute("""
            SELECT COUNT(*) AS cnt
            FROM adlytics_test_db.MasvSubmitPortalFiles
            WHERE original_path = %s
        """, (db_path,))

        if cursor.fetchone()["cnt"] > 0:
            print("⏭ Skipping duplicate:", filename)
            continue

        # ==========================
        # INSERT
        # ==========================

        cursor.execute("""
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
        """, (
            asset_id,
            filename,
            filename,
            sender,
            full_path,
            full_path,
            full_path,
            dt,
            filesize,
            cleansed_code,
            3
        ))

        conn.commit()
        inserted += 1

        print("✅ Inserted:", filename)

    cursor.close()
    conn.close()

    print("\n==========================")
    print("DONE — Inserted:", inserted)
    print("==========================\n")


# ==========================
# RUN
# ==========================

if __name__ == "__main__":
    copy_row()