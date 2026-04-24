import os
import sqlite3
import mysql.connector
import schedule
import time
import subprocess

# Windows network authentication
import win32net
import win32netcon

# =====================================================
# CONFIG
# =====================================================

SHARE_PATH = r"\\172.31.14.180\portal_db"
SQLITE_DB_PATH = r"\\172.31.14.180\portal_db\db.sqlite3"

share_user = r"Administrator"
share_pass = r"/@MJT;aG:!R|3m*[Mt(7"

mysql_host = "172.31.14.60"
mysql_user = "Roney"
mysql_password = "fdsdgfdg5285&*("
mysql_database = "adlytics"


# =====================================================
# NETWORK AUTH (Same as working MASV script)
# =====================================================

def mount_network_share():
    print("\n🔄 Authenticating to network share...")

    # Step 1 — clean up ANY old connections (fixes error 1219)
    try:
        print("🧹 Clearing stale network connections...")
        subprocess.call(["net", "use", "*", "/delete", "/y"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.call(["net", "use", r"\\172.31.14.180", "/delete", "/y"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print("Cleanup warning:", e)

    # Step 2 — authenticate (EXACT SAME CODE as MASV)
    try:
        print("🔐 Connecting using NetUseAdd...")

        use_info = {
            'remote': SHARE_PATH,
            'username': share_user,
            'password': share_pass,
            'domain': None
        }

        win32net.NetUseAdd(None, 2, use_info)

        print("✔ Authenticated successfully:", SHARE_PATH)
        return True

    except Exception as e:
        print("❌ Network authentication failed:", e)
        return False


# =====================================================
# MAIN TRANSFER
# =====================================================

def transfer_data():

    print("\n=== Running Portal SQLite Sync ===")

    # MUST authenticate first
    if not mount_network_share():
        print("⛔ Cannot reach network share.")
        return

    # Step 1 — connect to SQLite
    try:
        sqlite_connection = sqlite3.connect(SQLITE_DB_PATH)
        sqlite_cursor = sqlite_connection.cursor()
        print("✔ Connected to SQLite")
    except Exception as e:
        print("❌ SQLite error:", e)
        return

    # Step 2 — connect to MySQL
    try:
        mysql_connection = mysql.connector.connect(
            host=mysql_host,
            user=mysql_user,
            password=mysql_password,
            database=mysql_database
        )
        mysql_cursor = mysql_connection.cursor()
        print("✔ Connected to MySQL")
    except Exception as e:
        print("❌ MySQL error:", e)
        sqlite_connection.close()
        return

    # Step 3 — get last ID
    try:
        mysql_cursor.execute("SELECT MAX(id) FROM Upload_Portal_log")
        row = mysql_cursor.fetchone()
        lastid = row[0] if row and row[0] else 0
        print("Last MySQL ID =", lastid)
    except Exception as e:
        print("❌ Failed to read last ID:", e)
        sqlite_connection.close()
        mysql_connection.close()
        return

    # Step 4 — fetch new SQLite rows
    try:
        q = f"SELECT * FROM submissions_complianceupload WHERE id > {lastid}"
        print("Query:", q)
        sqlite_cursor.execute(q)
        rows = sqlite_cursor.fetchall()
        column_names = [d[0] for d in sqlite_cursor.description]
    except Exception as e:
        print("❌ SQLite query error:", e)
        sqlite_connection.close()
        mysql_connection.close()
        return

    if not rows:
        print("No new rows.")
        sqlite_connection.close()
        mysql_connection.close()
        return

    # Step 5 — prepare insert
    placeholders = ", ".join(["%s"] * len(column_names))
    insert_sql = (
        f"INSERT IGNORE INTO Upload_Portal_log "
        f"({', '.join(column_names)}) VALUES ({placeholders})"
    )

    inserted = 0
    for row in rows:
        try:
            mysql_cursor.execute(insert_sql, row)
            inserted += 1
        except Exception as e:
            print("Insert error:", e)

    mysql_connection.commit()
    print(f"✔ Inserted {inserted} rows.")

    sqlite_connection.close()
    mysql_connection.close()
    print("=== Sync Complete ===\n")


# =====================================================
# SCHEDULER
# =====================================================

if __name__ == "__main__":
    transfer_data()  # run immediately
    print("⏱ Scheduler active — runs every 10 minutes.")
    schedule.every(10).minutes.do(transfer_data)

    while True:
        schedule.run_pending()
        time.sleep(1)
