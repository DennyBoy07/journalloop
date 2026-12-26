"""JournalLoop tests: store CRUD, encryption, On This Day, streaks, search,
export/import round-trip, media limits, API routes."""
import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from store import Store, MAX_MEDIA_PER_ENTRY
from crypto import encrypt_text, decrypt_text, new_salt
from context import moon_phase
from exporters import (export_json, export_text, export_pdf, book_html,
                       parse_dayone_json, parse_instagram_json, parse_mailin)
from ai_local import extractive_summary, title_suggestions, go_deeper_prompts, daily_chat_reply


@pytest.fixture()
def store():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield Store(path)
    os.unlink(path)


def test_entry_crud(store):
    eid = store.create_entry(title="First", body="Hello world", mood="😄 Happy", tags=["test"])
    e = store.get_entry(eid)
    assert e["title"] == "First" and json.loads(e["tags"]) == ["test"]
    store.update_entry(eid, title="Edited")
    assert store.get_entry(eid)["title"] == "Edited"
    store.delete_entry(eid)
    assert store.get_entry(eid) is None


def test_journals_and_collections(store):
    jid = store.create_journal("Travel", "#ff0000", "warm")
    assert any(j["name"] == "Travel" for j in store.list_journals())
    store.update_journal(jid, theme="forest")
    assert [j for j in store.list_journals() if j["id"] == jid][0]["theme"] == "forest"
    cid = store.create_collection("All", [1, jid])
    assert store.list_collections()[0]["name"] == "All"


def test_favorite_and_templates(store):
    eid = store.create_entry(title="Fav", body="x")
    assert store.toggle_favorite(eid) == 1
    assert store.toggle_favorite(eid) == 0
    assert len(store.list_templates()) >= 4
    assert store.daily_prompt()


def test_encryption_round_trip():
    salt = new_salt()
    ct = encrypt_text("my secret day", "correct horse", salt)
    assert ct != "my secret day"
    assert decrypt_text(ct, "correct horse", salt) == "my secret day"
    with pytest.raises(ValueError):
        decrypt_text(ct, "wrong passphrase", salt)


def test_on_this_day(store):
    store.create_entry(title="Old", body="last year", created_at="2025-12-26T10:00:00")
    store.create_entry(title="Other day", body="nope", created_at="2025-12-25T10:00:00")
    from datetime import date
    found = store.on_this_day(date(2026, 12, 26))
    assert [e["title"] for e in found] == ["Old"]


def test_streak(store):
    from datetime import date, timedelta
    today = date(2026, 12, 26)
    for i in range(3):
        d = today - timedelta(days=i)
        store.create_entry(title=f"Day {i}", body="x", created_at=d.isoformat() + "T09:00:00")
    assert store.streak(today) == 3
    assert store.streak(today + timedelta(days=2)) == 0


def test_search_and_filters(store):
    store.create_entry(title="Beach day", body="sun and sea", tags=["travel"], favorite=1)
    store.create_entry(title="Work", body="meetings all day", tags=["work"])
    assert len(store.search(query="beach")) == 1
    assert len(store.search(tag="work")) == 1
    assert len(store.search(favorite=1)) == 1
    assert len(store.search(query="nothing here")) == 0


def test_media_limit(store):
    eid = store.create_entry(title="Media", body="x")
    for i in range(MAX_MEDIA_PER_ENTRY):
        media, err = store.add_media(eid, {"kind": "photo", "filename": f"p{i}.jpg"})
        assert err is None
    media, err = store.add_media(eid, {"kind": "photo", "filename": "p31.jpg"})
    assert err is not None and "30" in err


def test_export_import_round_trip(store):
    store.create_entry(title="Round", body="trip test", tags=["x"])
    entries = store.list_entries()
    data = json.loads(export_json(entries))
    assert data["entries"][0]["title"] == "Round"
    assert "Round" in export_text(entries)
    pdf = export_pdf(entries)
    assert pdf[:4] == b"%PDF"
    assert "Round" in book_html(entries)
    # Day One JSON import
    dayone = {"entries": [{"text": "# Imported\nBody here", "creationDate": "2025-01-02T08:00:00Z",
                           "tags": [{"name": "old"}], "starred": True}]}
    parsed = parse_dayone_json(dayone)
    assert parsed[0]["title"] == "Imported" and parsed[0]["favorite"] == 1
    # Instagram import
    ig = parse_instagram_json({"posts": [{"caption": "sunset", "timestamp": 1700000000}]})
    assert ig[0]["body"] == "sunset" and "instagram" in ig[0]["tags"]
    # Mail-in
    m = parse_mailin("Subject: Hello\n\nThis is the body.")
    assert m["title"] == "Hello" and "body" in m["body"].lower()


def test_ai_local_fallbacks():
    text = ("The beach was calm and warm. The beach waves were gentle. "
            "I felt peaceful at the beach all afternoon.")
    assert "beach" in extractive_summary(text).lower()
    assert title_suggestions(text)
    assert len(go_deeper_prompts(text)) >= 3
    assert "heavy" in daily_chat_reply([], "I feel sad today").lower() or daily_chat_reply([], "I feel sad today")


def test_moon_phase():
    assert moon_phase() in ("New Moon", "Waxing Crescent", "First Quarter", "Waxing Gibbous",
                            "Full Moon", "Waning Gibbous", "Last Quarter", "Waning Crescent")


def test_api_routes(store, tmp_path, monkeypatch):
    os.environ["JOURNALLOOP_DB"] = str(tmp_path / "api.db")
    import importlib
    import app as appmod
    importlib.reload(appmod)
    client = appmod.app.test_client()
    r = client.post("/api/entries", json={"title": "API entry", "body": "via api", "tags": ["api"]})
    assert r.status_code == 201
    eid = r.get_json()["id"]
    r = client.get(f"/api/entries/{eid}")
    assert r.status_code == 200 and r.get_json()["title"] == "API entry"
    r = client.get("/api/entries?q=API")
    assert len(r.get_json()) == 1
    r = client.get("/api/streak")
    assert r.get_json()["total_entries"] >= 1
    r = client.get("/api/export")
    assert r.status_code == 200
    r = client.post("/webhook/strava", json={"name": "Morning Run", "distance": "5 km"})
    assert r.status_code == 200 and r.get_json()["ok"] is True
    r = client.get("/")
    assert r.status_code == 200
    r = client.get("/manifest.json")
    assert r.get_json()["short_name"] == "JournalLoop"
    r = client.get("/ai/multi-summary")
    assert r.status_code == 200 and r.get_json()["entries"] >= 1
    r = client.delete(f"/api/entries/{eid}")
    assert r.status_code == 200
