import sqlite3
for p in [r'C:\c2\c2_dev.db', r'C:\c2\c2_test.db']:
    print("===", p, "===")
    try:
        conn = sqlite3.connect(p)
        rows = conn.execute("select name from sqlite_master where type='table'").fetchall()
        for r in rows:
            print("  ", r[0])
        conn.close()
    except Exception as e:
        print("  error:", e)