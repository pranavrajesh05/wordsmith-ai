import sqlite3

conn = sqlite3.connect('wordsmith.db')
cursor = conn.cursor()

# 1. All tables
print("=== ALL TABLES IN DATABASE ===")
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
for t in tables:
    print(f"  📋 {t[0]}")

# 2. Table structures
for t in tables:
    name = t[0]
    print(f"\n=== {name.upper()} — COLUMN STRUCTURE ===")
    cursor.execute(f"PRAGMA table_info({name})")
    for col in cursor.fetchall():
        pk = " 🔑 PRIMARY KEY" if col[5] else ""
        nn = " NOT NULL" if col[3] else " nullable"
        print(f"  {col[1]:25s} {col[2]:15s}{nn}{pk}")

# 3. Row counts
print("\n=== ROW COUNTS ===")
for t in tables:
    cursor.execute(f"SELECT COUNT(*) FROM {t[0]}")
    count = cursor.fetchone()[0]
    print(f"  {t[0]:20s} → {count} rows")

# 4. Foreign key relationships
print("\n=== FOREIGN KEY RELATIONSHIPS ===")
for t in tables:
    cursor.execute(f"PRAGMA foreign_key_list({t[0]})")
    fks = cursor.fetchall()
    for fk in fks:
        print(f"  {t[0]}.{fk[3]} → {fk[2]}.{fk[4]}")

# 5. Sample data
print("\n=== SAMPLE: users ===")
cursor.execute("SELECT id, username, email, created_at FROM users")
for r in cursor.fetchall():
    print(f"  id={r[0]}  user={r[1]}  email={r[2]}  joined={r[3]}")

print("\n=== SAMPLE: player_stats ===")
cursor.execute("SELECT * FROM player_stats")
for r in cursor.fetchall():
    print(f"  user_id={r[1]}  high_score={r[2]}  games={r[3]}  accuracy={r[4]}%  correct={r[5]}  wrong={r[6]}  streak={r[7]}")

print("\n=== SAMPLE: achievements ===")
cursor.execute("SELECT * FROM achievements")
for r in cursor.fetchall():
    print(f"  user_id={r[1]}  achievement=\"{r[2]}\"  unlocked={r[3]}")

print("\n=== SAMPLE: game_history (last 15 games) ===")
cursor.execute("SELECT id, user_id, score, level_reached, best_streak, accuracy, played_at, mode, details FROM game_history ORDER BY id DESC LIMIT 15")
for r in cursor.fetchall():
    mode = r[7] or "vocabulary"
    details_preview = (r[8][:80] + "...") if r[8] and len(r[8]) > 80 else (r[8] or "—")
    print(f"  id={r[0]}  user={r[1]}  score={r[2]}  level={r[3]}  streak={r[4]}  acc={r[5]}%  mode={mode}  at={r[6]}")
    if r[8]:
        print(f"         details: {details_preview}")

# 6. Database file size
import os
size = os.path.getsize("wordsmith.db")
print(f"\n=== DATABASE FILE ===")
print(f"  File: wordsmith.db")
print(f"  Size: {size} bytes ({round(size/1024, 1)} KB)")
print(f"  Engine: SQLite 3")
print(f"  SQLite version: {sqlite3.sqlite_version}")

conn.close()
