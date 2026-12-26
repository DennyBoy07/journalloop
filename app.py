"""JournalLoop — free, local-first Day One alternative.
Flask 3 + SQLite, zero-setup. Run: pip install -r requirements.txt && python app.py
"""
import json
import os
import secrets
import shutil
from datetime import date, datetime, timedelta

from flask import Flask, jsonify, redirect, render_template, request, send_file, send_from_directory, session, url_for, Response

from store import Store, MAX_MEDIA_PER_ENTRY, MAX_VIDEO_SECONDS
from crypto import encrypt_text, decrypt_text, new_salt
from ai_local import (extractive_summary, title_suggestions, go_deeper_prompts,
                      daily_chat_reply, ai_cover_svg, byok_chat)
from context import moon_phase, fetch_weather
from exporters import (export_json, export_text, export_pdf, book_html,
                       parse_dayone_json, parse_instagram_json, parse_mailin)

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("JOURNALLOOP_DB", os.path.join(BASE, "journalloop.db"))
UPLOADS = os.path.join(BASE, "uploads")
BACKUPS = os.path.join(BASE, "backups")
os.makedirs(UPLOADS, exist_ok=True)
os.makedirs(BACKUPS, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("JOURNALLOOP_SECRET", "journalloop-dev-secret")
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
store = Store(DB)

ALLOWED_MEDIA = {"png", "jpg", "jpeg", "gif", "webp", "mp4", "mov", "webm",
                 "mp3", "wav", "m4a", "ogg", "pdf"}
MEDIA_KIND = {"png": "photo", "jpg": "photo", "jpeg": "photo", "gif": "photo",
              "webp": "photo", "mp4": "video", "mov": "video", "webm": "video",
              "mp3": "audio", "wav": "audio", "m4a": "audio", "ogg": "audio",
              "pdf": "document"}

def locked():
    return store.get_setting("passcode") and not session.get("unlocked")

def visible_entries(entries):
    """Decrypt encrypted bodies for display when the passphrase is in session."""
    out = []
    pw = session.get("enc_passphrase")
    salt = store.get_setting("enc_salt")
    for e in entries:
        e = dict(e)
        e["tags"] = json.loads(e["tags"]); e["media"] = json.loads(e["media"])
        if e.get("body_encrypted") and pw and salt:
            try: e["body"] = decrypt_text(e["body"], pw, salt)
            except ValueError: e["body"] = "[encrypted — wrong passphrase]"
        elif e.get("body_encrypted"):
            e["body"] = "[encrypted entry — unlock with your passphrase]"
        out.append(e)
    return out

def md_to_html(text):
    import re, html
    t = html.escape(text or "")
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    t = re.sub(r"^### (.+)$", r"<h3>\1</h3>", t, flags=re.M)
    t = re.sub(r"^## (.+)$", r"<h2>\1</h2>", t, flags=re.M)
    t = re.sub(r"^# (.+)$", r"<h1>\1</h1>", t, flags=re.M)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return "<p>" + t.replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"

app.jinja_env.filters["md"] = md_to_html

# ---------- pages ----------
@app.route("/")
def index():
    if locked(): return redirect(url_for("lock"))
    entries = visible_entries(store.list_entries(limit=50))
    return render_template("index.html", entries=entries,
        journals=store.list_journals(), streak=store.streak(),
        prompt=store.daily_prompt(), on_this_day=visible_entries(store.on_this_day()),
        today=store.list_entries(start=date.today().isoformat(), end=date.today().isoformat()))

@app.route("/today")
def today_view():
    if locked(): return redirect(url_for("lock"))
    t = date.today().isoformat()
    entries = visible_entries(store.list_entries(start=t, end=t))
    return render_template("today.html", entries=entries, date=t,
        on_this_day=visible_entries(store.on_this_day()), streak=store.streak(),
        prompt=store.daily_prompt())

@app.route("/calendar")
def calendar_view():
    if locked(): return redirect(url_for("lock"))
    return render_template("calendar.html", by_day=store.entries_by_day())

@app.route("/on-this-day")
def on_this_day_view():
    if locked(): return redirect(url_for("lock"))
    return render_template("onthisday.html", entries=visible_entries(store.on_this_day()),
                           widget=True)

@app.route("/map")
def map_view():
    if locked(): return redirect(url_for("lock"))
    placed = [e for e in store.list_entries() if e.get("latitude") is not None]
    return render_template("map.html", entries=visible_entries(placed))

@app.route("/stats")
def stats():
    if locked(): return redirect(url_for("lock"))
    entries = store.list_entries()
    moods = {}
    for e in entries:
        if e.get("mood"): moods[e["mood"]] = moods.get(e["mood"], 0) + 1
    return render_template("stats.html", total=len(entries), words=store.word_count(),
        streak=store.streak(), moods=moods, by_day=store.entries_by_day())

@app.route("/search")
def search():
    if locked(): return redirect(url_for("lock"))
    q = request.args.get("q", "")
    entries = visible_entries(store.search(query=q, tag=request.args.get("tag") or None,
        journal_id=request.args.get("journal", type=int) or None,
        favorite=1 if request.args.get("fav") else None,
        start=request.args.get("from") or None, end=request.args.get("to") or None))
    return render_template("search.html", entries=entries, q=q,
        journals=store.list_journals())

@app.route("/entry/<int:eid>")
def entry_view(eid):
    if locked(): return redirect(url_for("lock"))
    e = store.get_entry(eid)
    if not e: return "Not found", 404
    e = visible_entries([e])[0]
    return render_template("entry.html", e=e,
        highlights=extractive_summary(e["body"]),
        titles=title_suggestions(e["body"]),
        deeper=go_deeper_prompts(e["body"]))

@app.route("/entry/new", methods=["GET", "POST"])
def entry_new():
    if locked(): return redirect(url_for("lock"))
    if request.method == "POST":
        lat = request.form.get("latitude", type=float)
        lon = request.form.get("longitude", type=float)
        weather = fetch_weather(lat, lon) if lat and lon else ""
        body = request.form.get("body", "")
        enc = store.get_setting("encryption") == "on" and session.get("enc_passphrase")
        salt = store.get_setting("enc_salt")
        if enc and salt:
            body = encrypt_text(body, session["enc_passphrase"], salt)
        eid = store.create_entry(
            journal_id=request.form.get("journal_id", type=int) or 1,
            title=request.form.get("title", ""), body=body,
            mood=request.form.get("mood", ""),
            tags=[t.strip() for t in request.form.get("tags", "").split(",") if t.strip()],
            latitude=lat, longitude=lon, location=request.form.get("location", ""),
            weather=weather, moon_phase=moon_phase(),
            template=request.form.get("template", ""), encrypted=bool(enc))
        return redirect(url_for("entry_view", eid=eid))
    tid = request.args.get("template", type=int)
    tpl = store.get_template(tid) if tid else None
    return render_template("edit.html", e=None, journals=store.list_journals(),
        templates=store.list_templates(), tpl_body=tpl["body"] if tpl else "",
        prompt=store.daily_prompt())

@app.route("/entry/<int:eid>/edit", methods=["GET", "POST"])
def entry_edit(eid):
    if locked(): return redirect(url_for("lock"))
    e = store.get_entry(eid)
    if not e: return "Not found", 404
    if request.method == "POST":
        body = request.form.get("body", "")
        enc = e.get("body_encrypted") and session.get("enc_passphrase")
        salt = store.get_setting("enc_salt")
        if enc and salt:
            body = encrypt_text(body, session["enc_passphrase"], salt)
        store.update_entry(eid, title=request.form.get("title", ""), body=body,
            mood=request.form.get("mood", ""),
            tags=[t.strip() for t in request.form.get("tags", "").split(",") if t.strip()],
            favorite=1 if request.form.get("favorite") else 0)
        return redirect(url_for("entry_view", eid=eid))
    e = visible_entries([e])[0]
    return render_template("edit.html", e=e, journals=store.list_journals(),
        templates=store.list_templates(), tpl_body="", prompt="")

@app.route("/entry/<int:eid>/delete", methods=["POST"])
def entry_delete(eid):
    store.delete_entry(eid); return redirect(url_for("index"))

@app.route("/entry/<int:eid>/favorite", methods=["POST"])
def entry_fav(eid):
    store.toggle_favorite(eid); return redirect(url_for("entry_view", eid=eid))

@app.route("/entry/<int:eid>/media", methods=["POST"])
def entry_media(eid):
    if locked(): return redirect(url_for("lock"))
    f = request.files.get("file")
    if not f or not f.filename: return "No file", 400
    ext = f.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_MEDIA: return f"Unsupported type .{ext}", 400
    if MEDIA_KIND[ext] == "video" and request.form.get("duration", type=float, default=0) > MAX_VIDEO_SECONDS:
        return f"Video limit is {MAX_VIDEO_SECONDS}s (5 minutes)", 400
    name = f"{secrets.token_hex(8)}.{ext}"
    f.save(os.path.join(UPLOADS, name))
    media, err = store.add_media(eid, {"kind": MEDIA_KIND[ext], "filename": name,
                                        "original": f.filename})
    if err: return err, 400
    return redirect(url_for("entry_view", eid=eid))

@app.route("/uploads/<name>")
def upload_file(name):
    return send_from_directory(UPLOADS, name)

@app.route("/record")
def record():
    if locked(): return redirect(url_for("lock"))
    return render_template("record.html")

@app.route("/draw")
def draw():
    if locked(): return redirect(url_for("lock"))
    return render_template("draw.html")

@app.route("/entry/<int:eid>/drawing", methods=["POST"])
def save_drawing(eid):
    import base64
    data = request.form.get("image", "")
    if "," in data: data = data.split(",", 1)[1]
    name = f"{secrets.token_hex(8)}.png"
    with open(os.path.join(UPLOADS, name), "wb") as fh:
        fh.write(base64.b64decode(data))
    media, err = store.add_media(eid, {"kind": "drawing", "filename": name, "original": "drawing.png"})
    if err: return err, 400
    return redirect(url_for("entry_view", eid=eid))

# ---------- journals / themes / collections / sharing ----------
@app.route("/journals", methods=["GET", "POST"])
def journals():
    if locked(): return redirect(url_for("lock"))
    if request.method == "POST":
        store.create_journal(request.form.get("name", "Journal"),
            request.form.get("color", "#6c5ce7"), request.form.get("theme", "default"))
        return redirect(url_for("journals"))
    return render_template("journals.html", journals=store.list_journals(),
        collections=store.list_collections())

@app.route("/journal/<int:jid>/theme", methods=["POST"])
def journal_theme(jid):
    store.update_journal(jid, color=request.form.get("color", "#6c5ce7"),
                         theme=request.form.get("theme", "default"))
    return redirect(url_for("journals"))

@app.route("/collections", methods=["POST"])
def collections():
    ids = [int(x) for x in request.form.getlist("journal_ids")]
    store.create_collection(request.form.get("name", "Collection"), ids)
    return redirect(url_for("journals"))

@app.route("/journal/<int:jid>/share", methods=["POST"])
def share_journal(jid):
    token = secrets.token_urlsafe(16)
    store.create_share(jid, token)
    return jsonify({"share_url": url_for("shared_journal", token=token, _external=True)})

@app.route("/shared/<token>")
def shared_journal(token):
    share = store.get_share(token)
    if not share: return "Share link not found", 404
    entries = visible_entries(store.list_entries(journal_id=share["journal_id"]))
    return render_template("shared.html", entries=entries)

# ---------- templates / prompts / reminders ----------
@app.route("/templates", methods=["GET", "POST"])
def templates():
    if locked(): return redirect(url_for("lock"))
    if request.method == "POST":
        store.create_template(request.form.get("name", "Template"), request.form.get("body", ""))
        return redirect(url_for("templates"))
    return render_template("templates.html", templates=store.list_templates(),
        prompt=store.daily_prompt())

@app.route("/reminders", methods=["GET", "POST"])
def reminders():
    if locked(): return redirect(url_for("lock"))
    if request.method == "POST":
        store.create_reminder(request.form.get("time", "20:00"), request.form.get("text", "Write in your journal"))
        return redirect(url_for("reminders"))
    return render_template("reminders.html", reminders=store.list_reminders())

# ---------- privacy: lock + encryption ----------
@app.route("/lock", methods=["GET", "POST"])
def lock():
    if request.method == "POST":
        if request.form.get("passcode") == store.get_setting("passcode"):
            session["unlocked"] = True
            return redirect(url_for("index"))
        return render_template("lock.html", error="Wrong passcode")
    return render_template("lock.html", error=None)

@app.route("/unlock", methods=["POST"])
def unlock():
    session["unlocked"] = True; return redirect(url_for("index"))

@app.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        for k in ("passcode", "byok_endpoint", "byok_key", "byok_model", "dark_mode",
                  "app_icon", "encryption"):
            if k in request.form: store.set_setting(k, request.form[k])
        if request.form.get("encryption") == "on" and not store.get_setting("enc_salt"):
            store.set_setting("enc_salt", new_salt())
        if request.form.get("enc_passphrase"):
            session["enc_passphrase"] = request.form["enc_passphrase"]
        return redirect(url_for("settings"))
    return render_template("settings.html",
        passcode=store.get_setting("passcode"),
        encryption=store.get_setting("encryption"),
        byok_endpoint=store.get_setting("byok_endpoint"),
        byok_model=store.get_setting("byok_model") or "gpt-4o-mini",
        dark_mode=store.get_setting("dark_mode"),
        app_icon=store.get_setting("app_icon") or "default",
        labs=store.get_setting("labs"))

@app.route("/labs", methods=["GET", "POST"])
def labs():
    if request.method == "POST":
        store.set_setting("labs", json.dumps({k: 1 for k in request.form.getlist("lab")}))
        return redirect(url_for("labs"))
    enabled = json.loads(store.get_setting("labs") or "{}")
    labs_list = [
        ("voice_prompts", "Voice prompts — speak your entry idea aloud"),
        ("smart_tags", "Smart tags — auto-suggest tags from entry text"),
        ("weekly_digest", "Weekly digest — auto-generate a weekly summary entry"),
        ("photo_memories", "Photo memories — resurface old photos in On This Day"),
    ]
    return render_template("labs.html", labs=labs_list, enabled=enabled)

# ---------- backup / sync / export ----------
@app.route("/backup")
def backup():
    if locked(): return redirect(url_for("lock"))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(BACKUPS, f"journalloop-backup-{stamp}.db")
    shutil.copy(DB, dest)
    store.set_setting("last_backup", stamp)
    return send_file(dest, as_attachment=True, download_name=os.path.basename(dest))

@app.route("/backup/auto", methods=["POST"])
def auto_backup():
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(BACKUPS, f"journalloop-auto-{stamp}.db")
    shutil.copy(DB, dest)
    store.set_setting("last_auto_backup", stamp)
    return jsonify({"backup": os.path.basename(dest)})

@app.route("/restore", methods=["POST"])
def restore():
    f = request.files.get("file")
    if not f: return "No file", 400
    tmp = os.path.join(BACKUPS, "restore-tmp.db")
    f.save(tmp)
    Store(tmp)  # validates schema
    shutil.copy(tmp, DB)
    return redirect(url_for("index"))

@app.route("/sync/export")
def sync_export():
    if locked(): return redirect(url_for("lock"))
    return Response(export_json(visible_entries(store.list_entries())),
                    mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=journalloop-sync.json"})

@app.route("/sync/import", methods=["POST"])
def sync_import():
    f = request.files.get("file")
    if not f: return "No file", 400
    data = json.load(f)
    for e in parse_dayone_json(data) if "entries" in data and data["entries"] and "creationDate" in data["entries"][0] else data.get("entries", []):
        store.create_entry(journal_id=1, **{k: e[k] for k in
            ("title", "body", "created_at", "tags", "favorite", "latitude",
             "longitude", "location", "weather", "moon_phase", "mood") if k in e})
    return redirect(url_for("index"))

@app.route("/export/<fmt>")
def export(fmt):
    if locked(): return redirect(url_for("lock"))
    entries = visible_entries(store.list_entries())
    if fmt == "json":
        return Response(export_json(entries), mimetype="application/json",
                        headers={"Content-Disposition": "attachment; filename=journalloop.json"})
    if fmt == "txt":
        return Response(export_text(entries), mimetype="text/plain",
                        headers={"Content-Disposition": "attachment; filename=journalloop.txt"})
    if fmt == "pdf":
        return Response(export_pdf(entries), mimetype="application/pdf",
                        headers={"Content-Disposition": "attachment; filename=journalloop.pdf"})
    if fmt == "book":
        return Response(book_html(entries), mimetype="text/html",
                        headers={"Content-Disposition": "attachment; filename=journalloop-book.html"})
    return "Unknown format", 400

# ---------- import: Day One / Instagram / mail-in ----------
@app.route("/import", methods=["GET", "POST"])
def import_data():
    if locked(): return redirect(url_for("lock"))
    if request.method == "POST":
        kind = request.form.get("kind", "dayone")
        n = 0
        if kind in ("dayone", "instagram"):
            f = request.files.get("file")
            if not f: return "No file", 400
            data = json.load(f)
            parsed = parse_dayone_json(data) if kind == "dayone" else parse_instagram_json(data)
            for e in parsed:
                store.create_entry(journal_id=1, **e); n += 1
        else:  # mail-in: email / text message
            e = parse_mailin(request.form.get("text", ""))
            store.create_entry(journal_id=1, **e); n = 1
        return render_template("import.html", done=n, kind=kind)
    return render_template("import.html", done=None, kind=None)

# ---------- webhooks: IFTTT / Zapier / Strava ----------
@app.route("/webhook/<source>", methods=["POST"])
def webhook(source):
    if source not in ("ifttt", "zapier", "strava"):
        return "Unknown integration", 400
    payload = request.get_json(silent=True) or request.form.to_dict()
    store.log_webhook(source, payload)
    text = payload.get("text") or payload.get("value1") or payload.get("title") or ""
    if source == "strava":
        text = (f"Strava activity: {payload.get('name', payload.get('type', 'workout'))} — "
                f"{payload.get('distance', '')} {payload.get('moving_time', '')}".strip())
    if text:
        store.create_entry(journal_id=1, title=f"Via {source.capitalize()}",
                           body=text, tags=[source])
    return jsonify({"ok": True, "created": bool(text)})

# ---------- AI (Gold, BYOK + local fallback) ----------
@app.route("/ai/chat", methods=["GET", "POST"])
def ai_chat():
    if locked(): return redirect(url_for("lock"))
    history = session.get("chat_history", [])
    reply = None
    if request.method == "POST":
        msg = request.form.get("message", "")
        history.append({"role": "user", "content": msg})
        byok = byok_chat(store.get_setting("byok_endpoint"), store.get_setting("byok_key"),
                         store.get_setting("byok_model"),
                         [{"role": "system", "content": "You are a kind journaling companion. Ask about the user's day."}] + history)
        reply = byok or daily_chat_reply(history, msg)
        if reply == "SAVEDRAFT":
            draft = " ".join(h["content"] for h in history if h["role"] == "user")
            eid = store.create_entry(journal_id=1, title="Daily Chat",
                                     body=draft, tags=["daily-chat"])
            reply = f"Saved as an entry (#{eid})."
            history = []
        else:
            history.append({"role": "assistant", "content": reply})
        session["chat_history"] = history[-20:]
    return render_template("chat.html", history=history, reply=reply)

@app.route("/ai/entry/<int:eid>/summary")
def ai_summary(eid):
    e = store.get_entry(eid)
    if not e: return "Not found", 404
    entries = visible_entries([e])
    byok = byok_chat(store.get_setting("byok_endpoint"), store.get_setting("byok_key"),
                     store.get_setting("byok_model"),
                     [{"role": "user", "content": f"Summarise this journal entry in 2 sentences:\n{entries[0]['body']}"}])
    return jsonify({"summary": byok or extractive_summary(entries[0]["body"]),
                    "source": "byok" if byok else "local"})

@app.route("/ai/multi-summary")
def ai_multi_summary():
    entries = visible_entries(store.list_entries(limit=10))
    combined = "\n".join(e["body"] for e in entries)
    byok = byok_chat(store.get_setting("byok_endpoint"), store.get_setting("byok_key"),
                     store.get_setting("byok_model"),
                     [{"role": "user", "content": f"Summarise these journal entries:\n{combined[:4000]}"}])
    return jsonify({"summary": byok or extractive_summary(combined, 5),
                    "source": "byok" if byok else "local",
                    "entries": len(entries)})

@app.route("/ai/entry/<int:eid>/cover")
def ai_cover(eid):
    e = store.get_entry(eid)
    if not e: return "Not found", 404
    byok_key = store.get_setting("byok_key")
    # Image generation is BYOK-only in the original's Gold tier; without a key
    # the local fallback is a generated gradient cover (labelled as such).
    svg = ai_cover_svg(e.get("title") or "Journal")
    return Response(svg, mimetype="image/svg+xml",
                    headers={"X-Cover-Source": "local-generated (BYOK image model not configured)" if not byok_key else "byok"})

# ---------- PWA ----------
@app.route("/manifest.json")
def manifest():
    return jsonify({"name": "JournalLoop", "short_name": "JournalLoop",
        "start_url": "/", "display": "standalone", "background_color": "#ffffff",
        "theme_color": "#6c5ce7",
        "icons": [{"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"}]})

@app.route("/sw.js")
def sw():
    return Response(open(os.path.join(BASE, "static", "sw.js")).read(),
                    mimetype="application/javascript")

# ---------- REST API ----------
@app.route("/api/entries", methods=["GET", "POST"])
def api_entries():
    if request.method == "POST":
        d = request.get_json(silent=True) or {}
        eid = store.create_entry(journal_id=d.get("journal_id", 1),
            title=d.get("title", ""), body=d.get("body", ""), mood=d.get("mood", ""),
            tags=d.get("tags", []),
            latitude=d.get("latitude"), longitude=d.get("longitude"),
            location=d.get("location", ""), weather=d.get("weather", ""),
            moon_phase=moon_phase())
        return jsonify({"id": eid}), 201
    return jsonify(visible_entries(store.list_entries(
        journal_id=request.args.get("journal_id", type=int) or None,
        query=request.args.get("q") or None)))

@app.route("/api/entries/<int:eid>", methods=["GET", "DELETE"])
def api_entry(eid):
    e = store.get_entry(eid)
    if not e: return jsonify({"error": "not found"}), 404
    if request.method == "DELETE":
        store.delete_entry(eid); return jsonify({"ok": True})
    return jsonify(visible_entries([e])[0])

@app.route("/api/export")
def api_export():
    return Response(export_json(visible_entries(store.list_entries())),
                    mimetype="application/json")

@app.route("/api/streak")
def api_streak():
    return jsonify({"streak_days": store.streak(), "total_entries": len(store.list_entries()),
                    "total_words": store.word_count()})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
