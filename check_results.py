import sqlite3

c = sqlite3.connect(r'C:\c2\c2_dev.db')

print("Last 5 acked commands:")
rows = c.execute(
    "select id, command_id, status, result_status, length(result_blob) "
    "from command_queue where status = ? order by id desc limit 5",
    ("acked",),
).fetchall()
for r in rows:
    print("  ", r)

print()
print("First 200 chars of the newest acked result_blob:")
row = c.execute(
    "select id, result_blob from command_queue "
    "where status = ? order by id desc limit 1",
    ("acked",),
).fetchone()
if row is None:
    print("   (no acked rows found)")
else:
    print("   id =", row[0])
    blob = row[1]
    if blob is None:
        print("   result_blob is NULL")
    else:
        print("   length =", len(blob))
        print("   value  =", blob[:200])