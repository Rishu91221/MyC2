import sqlite3
c = sqlite3.connect(r'C:\c2\c2_dev.db')

print("command_queue count:",
      c.execute("select count(*) from command_queue").fetchone()[0])
print("last 5 commands:")
for r in c.execute("select id, device_id, status, command from command_queue order by id desc limit 5"):
    print("  ", r)

print()
print("loot count:",
      c.execute("select count(*) from loot").fetchone()[0])
print("loot columns:")
cols = [row[1] for row in c.execute("pragma table_info(loot)")]
print("  ", cols)
print("last 5 loot rows:")
for r in c.execute("select * from loot order by id desc limit 5"):
    print("  ", r)