import sqlite3
c = sqlite3.connect(r'C:\c2\c2_dev.db')
rows = c.execute(
    "select id, device_id, command, length(result_blob) "
    "from command_queue where status='acked' "
    "order by id desc limit 10"
).fetchall()
for r in rows:
    print("id=", r[0], "device=", r[1], "len=", r[3], "cmd=", r[2])

print()
print("Full result_blob of the newest acked row:")
row = c.execute(
    "select id, result_blob from command_queue "
    "where status='acked' order by id desc limit 1"
).fetchone()
print("id =", row[0])
print(row[1])
