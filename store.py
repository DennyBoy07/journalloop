"""JournalLoop store: SQLite persistence for journals, entries, media, tags,
templates, prompts, collections, reminders, shares and settings."""
import json
import os
import sqlite3
from datetime import date, datetime, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS journals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT 'Journal',
    color TEXT NOT NULL DEFAULT '#6c5ce7',
    theme TEXT NOT NULL DEFAULT 'default',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    journal_id INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    body_encrypted INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    mood TEXT DEFAULT '',
    tags TEXT NOT NULL DEFAULT '[]',
    favorite INTEGER NOT NULL DEFAULT 0,
    latitude REAL, longitude REAL, location TEXT DEFAULT '',
    weather TEXT DEFAULT '', moon_phase TEXT DEFAULT '',
    media TEXT NOT NULL DEFAULT '[]',
    template TEXT DEFAULT '',
    FOREIGN KEY (journal_id) REFERENCES journals(id)
);
CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, body TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, journal_ids TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    time TEXT NOT NULL, text TEXT NOT NULL DEFAULT 'Write in your journal',
    enabled INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS shares (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    journal_id INTEGER NOT NULL, token TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS webhooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}',
    received_at TEXT NOT NULL
);
"""

DEFAULT_TEMPLATES = [
    ("Morning Pages", "# Morning Pages\n\n**Today I feel:** \n\n**Three things I'm grateful for:**\n1. \n2. \n3. \n\n**Today's intention:** "),
    ("Daily Review", "# Daily Review\n\n**Best moment today:** \n\n**What I learned:** \n\n**Tomorrow I will:** "),
    ("Gratitude", "# Gratitude\n\n**I'm grateful for:**\n1. \n2. \n3. "),
    ("Travel Log", "# Travel Log\n\n**Where:** \n\n**What I saw:** \n\n**What I ate:** "),
]
PROMPTS = [
    "What made today different from yesterday?",
    "Describe a small moment today you want to remember in ten years.",
    "What are you avoiding, and what would happen if you faced it?",
    "Write about someone who changed your day — for better or worse.",
    "What did you learn about yourself this week?",
    "If today had a title, what would it be and why?",
    "What are you most looking forward to right now?",
    "Describe your perfect ordinary day.",
    "What is something you believed a year ago that you no longer believe?",
    "Write a letter to yourself one year from now.",
    "What sound, smell or taste instantly takes you back somewhere?",
    "What would you do today if nobody would ever know?",
    "List five things that went right today, however small.",
    "What is the kindest thing someone did for you recently?",
]

MAX_MEDIA_PER_ENTRY = 30
MAX_VIDEO_SECONDS = 300  # original's 5-minute video limit


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class Store:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        conn = connect(path)
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM journals").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO journals (name, color, theme, created_at) VALUES (?,?,?,?)",
                ("My Journal", "#6c5ce7", "default", datetime.now().isoformat()),
            )
        if conn.execute("SELECT COUNT(*) FROM templates").fetchone()[0] == 0:
            for name, body in DEFAULT_TEMPLATES:
                conn.execute("INSERT INTO templates (name, body) VALUES (?,?)", (name, body))
        conn.commit()
        conn.close()

    # -- journals --
    def list_journals(self):
        with connect(self.path) as c:
            return [dict(r) for r in c.execute("SELECT * FROM journals ORDER BY id")]
    def create_journal(self, name, color="#6c5ce7", theme="default"):
        with connect(self.path) as c:
            cur = c.execute("INSERT INTO journals (name,color,theme,created_at) VALUES (?,?,?,?)",
                            (name, color, theme, datetime.now().isoformat()))
            c.commit(); return cur.lastrowid
    def update_journal(self, jid, **kw):
        sets = ", ".join(f"{k}=?" for k in kw)
        with connect(self.path) as c:
            c.execute(f"UPDATE journals SET {sets} WHERE id=?", (*kw.values(), jid)); c.commit()
    def delete_journal(self, jid):
        with connect(self.path) as c:
            c.execute("DELETE FROM entries WHERE journal_id=?", (jid,))
            c.execute("DELETE FROM journals WHERE id=?", (jid,)); c.commit()

    # -- entries --
    def create_entry(self, journal_id=1, title="", body="", mood="", tags=None,
                     created_at=None, latitude=None, longitude=None, location="",
                     weather="", moon_phase="", media=None, template="",
                     favorite=0, encrypted=False):
        now = created_at or datetime.now().isoformat()
        with connect(self.path) as c:
            cur = c.execute(
                """INSERT INTO entries (journal_id,title,body,body_encrypted,created_at,
                updated_at,mood,tags,favorite,latitude,longitude,location,weather,
                moon_phase,media,template) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (journal_id, title, body, 1 if encrypted else 0, now, now, mood,
                 json.dumps(tags or []), favorite, latitude, longitude, location,
                 weather, moon_phase, json.dumps(media or []), template))
            c.commit(); return cur.lastrowid

    def get_entry(self, eid):
        with connect(self.path) as c:
            r = c.execute("SELECT * FROM entries WHERE id=?", (eid,)).fetchone()
            return dict(r) if r else None

    def list_entries(self, journal_id=None, favorite=None, tag=None, query=None,
                     start=None, end=None, limit=None):
        sql = "SELECT * FROM entries WHERE 1=1"
        args = []
        if journal_id: sql += " AND journal_id=?"; args.append(journal_id)
        if favorite: sql += " AND favorite=1"
        if start: sql += " AND date(created_at)>=?"; args.append(start)
        if end: sql += " AND date(created_at)<=?"; args.append(end)
        if query:
            sql += " AND (title LIKE ? OR body LIKE ?)"; args += [f"%{query}%", f"%{query}%"]
        sql += " ORDER BY created_at DESC"
        if limit: sql += " LIMIT ?"; args.append(limit)
        with connect(self.path) as c:
            rows = [dict(r) for r in c.execute(sql, args)]
        if tag:
            rows = [r for r in rows if tag in json.loads(r["tags"])]
        return rows

    def update_entry(self, eid, **kw):
        if "tags" in kw: kw["tags"] = json.dumps(kw["tags"])
        if "media" in kw: kw["media"] = json.dumps(kw["media"])
        kw["updated_at"] = datetime.now().isoformat()
        sets = ", ".join(f"{k}=?" for k in kw)
        with connect(self.path) as c:
            c.execute(f"UPDATE entries SET {sets} WHERE id=?", (*kw.values(), eid)); c.commit()

    def delete_entry(self, eid):
        with connect(self.path) as c:
            c.execute("DELETE FROM entries WHERE id=?", (eid,)); c.commit()

    def toggle_favorite(self, eid):
        e = self.get_entry(eid)
        if not e: return None
        self.update_entry(eid, favorite=0 if e["favorite"] else 1)
        return 0 if e["favorite"] else 1

    def add_media(self, eid, item):
        """item: dict with kind/filename. Enforces the 30-media limit."""
        e = self.get_entry(eid)
        if not e: return None, "entry not found"
        media = json.loads(e["media"])
        if len(media) >= MAX_MEDIA_PER_ENTRY:
            return None, f"media limit reached ({MAX_MEDIA_PER_ENTRY} per entry)"
        media.append(item)
        self.update_entry(eid, media=media)
        return media, None

    # -- search / stats --
    def search(self, query="", tag=None, journal_id=None, favorite=None,
               start=None, end=None):
        return self.list_entries(journal_id=journal_id, favorite=favorite, tag=tag,
                                 query=query or None, start=start, end=end)

    def word_count(self):
        return sum(len((e["body"] or "").split()) for e in self.list_entries())

    def streak(self, today=None):
        """Consecutive days with >=1 entry, ending today (or yesterday if none today)."""
        days = {e["created_at"][:10] for e in self.list_entries()}
        today = today or date.today()
        cur = today
        if cur.isoformat() not in days:
            cur = today - timedelta(days=1)
            if cur.isoformat() not in days:
                return 0
        n = 0
        while cur.isoformat() in days:
            n += 1; cur -= timedelta(days=1)
        return n

    def on_this_day(self, when=None):
        """Entries from the same month/day in past years."""
        when = when or date.today()
        md = when.strftime("%m-%d")
        return [e for e in self.list_entries()
                if e["created_at"][5:10] == md and e["created_at"][:4] != str(when.year)]

    def entries_by_day(self):
        out = {}
        for e in self.list_entries():
            out.setdefault(e["created_at"][:10], []).append(e)
        return out

    # -- templates / prompts / collections / reminders / shares --
    def list_templates(self):
        with connect(self.path) as c:
            return [dict(r) for r in c.execute("SELECT * FROM templates ORDER BY id")]
    def get_template(self, tid):
        with connect(self.path) as c:
            r = c.execute("SELECT * FROM templates WHERE id=?", (tid,)).fetchone()
            return dict(r) if r else None
    def create_template(self, name, body):
        with connect(self.path) as c:
            cur = c.execute("INSERT INTO templates (name,body) VALUES (?,?)", (name, body))
            c.commit(); return cur.lastrowid
    def daily_prompt(self, when=None):
        when = when or date.today()
        return PROMPTS[when.toordinal() % len(PROMPTS)]
    def list_collections(self):
        with connect(self.path) as c:
            return [dict(r) for r in c.execute("SELECT * FROM collections ORDER BY id")]
    def create_collection(self, name, journal_ids):
        with connect(self.path) as c:
            cur = c.execute("INSERT INTO collections (name,journal_ids) VALUES (?,?)",
                            (name, json.dumps(journal_ids))); c.commit(); return cur.lastrowid
    def list_reminders(self):
        with connect(self.path) as c:
            return [dict(r) for r in c.execute("SELECT * FROM reminders ORDER BY time")]
    def create_reminder(self, time, text="Write in your journal"):
        with connect(self.path) as c:
            cur = c.execute("INSERT INTO reminders (time,text) VALUES (?,?)", (time, text))
            c.commit(); return cur.lastrowid
    def create_share(self, journal_id, token):
        with connect(self.path) as c:
            c.execute("INSERT INTO shares (journal_id,token,created_at) VALUES (?,?,?)",
                      (journal_id, token, datetime.now().isoformat())); c.commit()
    def get_share(self, token):
        with connect(self.path) as c:
            r = c.execute("SELECT * FROM shares WHERE token=?", (token,)).fetchone()
            return dict(r) if r else None
    def log_webhook(self, source, payload):
        with connect(self.path) as c:
            c.execute("INSERT INTO webhooks (source,payload,received_at) VALUES (?,?,?)",
                      (source, json.dumps(payload), datetime.now().isoformat())); c.commit()

    # -- settings --
    def get_setting(self, key, default=""):
        with connect(self.path) as c:
            r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return r["value"] if r else default
    def set_setting(self, key, value):
        with connect(self.path) as c:
            c.execute("INSERT INTO settings (key,value) VALUES (?,?) "
                      "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
            c.commit()
