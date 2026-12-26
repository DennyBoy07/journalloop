"""Exporters: JSON, plain text, PDF (reportlab) and print-ready book HTML.
Importers: Day One JSON export, Instagram archive JSON, .eml/text mail-in."""
import io
import json
import re
from datetime import datetime

# ---------- exports ----------
def export_json(entries):
    return json.dumps({"entries": entries, "exported_by": "JournalLoop",
                       "exported_at": datetime.now().isoformat()}, indent=2, default=str)

def export_text(entries):
    out = []
    for e in entries:
        out.append(f"# {e.get('title') or '(untitled)'} — {e['created_at'][:10]}\n")
        out.append((e.get("body") or "") + "\n\n---\n")
    return "\n".join(out)

def export_pdf(entries):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.units import cm
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    story = [Paragraph("JournalLoop — My Journal", styles["Title"]), Spacer(1, 12)]
    for e in entries:
        story.append(Paragraph(f"{e.get('title') or '(untitled)'} — {e['created_at'][:10]}", styles["Heading2"]))
        for para in (e.get("body") or "").split("\n"):
            if para.strip():
                story.append(Paragraph(re.sub(r"[#*_`]", "", para), styles["Normal"]))
        story.append(Spacer(1, 12))
    doc.build(story)
    return buf.getvalue()

def book_html(entries, journal_name="My Journal"):
    parts = [f"""<!doctype html><html><head><meta charset="utf-8"><title>{journal_name} — Printed Book</title>
<style>@page {{ size: A5; margin: 2cm; }} body {{ font-family: Georgia, serif; line-height: 1.6; }}
h1 {{ text-align:center; }} h2 {{ page-break-before: always; }} .meta {{ color:#666; }}</style></head>
<body><h1>{journal_name}</h1><p style="text-align:center">Printed from JournalLoop</p>"""]
    for e in entries:
        body = re.sub(r"[#*_`]", "", e.get("body") or "").replace("\n", "<br>")
        parts.append(f"<h2>{e.get('title') or '(untitled)'}</h2>"
                     f"<p class='meta'>{e['created_at'][:10]}"
                     f"{' · ' + e['location'] if e.get('location') else ''}"
                     f"{' · ' + e['weather'] if e.get('weather') else ''}</p><p>{body}</p>")
    parts.append("</body></html>")
    return "".join(parts)

# ---------- imports ----------
def parse_dayone_json(data):
    """Parse a Day One JSON export ({"entries": [...]}) into entry dicts."""
    entries = data.get("entries", []) if isinstance(data, dict) else data
    out = []
    for e in entries:
        text = e.get("text", "") or ""
        lines = text.split("\n", 1)
        title = lines[0].lstrip("# ").strip() if lines and lines[0].startswith("#") else ""
        body = lines[1] if len(lines) > 1 else ("" if title else text)
        created = e.get("creationDate") or e.get("createdAt") or ""
        try:
            created = datetime.fromisoformat(created.replace("Z", "+00:00")).isoformat()
        except Exception:
            created = datetime.now().isoformat()
        loc = e.get("location") or {}
        out.append({
            "title": title, "body": body, "created_at": created,
            "tags": [t.get("name", t) if isinstance(t, dict) else t for t in e.get("tags", [])],
            "favorite": 1 if e.get("starred") else 0,
            "latitude": loc.get("latitude"), "longitude": loc.get("longitude"),
            "location": loc.get("placeName", "") or loc.get("localityName", ""),
            "weather": (e.get("weather") or {}).get("conditionsDescription", "") if isinstance(e.get("weather"), dict) else "",
            "moon_phase": "", "mood": "",
        })
    return out

def parse_instagram_json(data):
    """Import from an exported Instagram archive JSON (posts/media list)."""
    items = data.get("posts", data.get("media", [])) if isinstance(data, dict) else data
    out = []
    for p in items:
        cap = p.get("caption", "") or p.get("title", "") or ""
        ts = p.get("timestamp", p.get("taken_at", 0))
        try:
            created = datetime.fromtimestamp(int(ts)).isoformat() if ts else datetime.now().isoformat()
        except Exception:
            created = datetime.now().isoformat()
        out.append({"title": "Instagram import", "body": cap, "created_at": created,
                    "tags": ["instagram"], "favorite": 0, "latitude": None, "longitude": None,
                    "location": "", "weather": "", "moon_phase": "", "mood": ""})
    return out

def parse_mailin(raw):
    """Entries by email / text message: paste a .eml or plain text; the
    subject line becomes the title, the body becomes the entry."""
    subject, body = "", raw
    m = re.search(r"^Subject:\s*(.+)$", raw, re.MULTILINE | re.IGNORECASE)
    if m:
        subject = m.group(1).strip()
        body = raw[m.end():].strip()
        body = re.sub(r"^.*?\n\n", "", body, count=1, flags=re.DOTALL) if "\n\n" in body else body
    return {"title": subject or "Mailed-in entry", "body": body,
            "created_at": datetime.now().isoformat(), "tags": ["mail-in"],
            "favorite": 0, "latitude": None, "longitude": None,
            "location": "", "weather": "", "moon_phase": "", "mood": ""}
