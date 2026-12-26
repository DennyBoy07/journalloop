"""Local AI fallbacks (no key needed) + optional BYOK OpenAI-compatible slot.
All Gold AI features work offline with these; a key only sharpens them."""
import re
import urllib.request
import json as _json
from collections import Counter

STOP = set("the a an and or of to in on for with is are was were be been it its this that at by as from i you he she we they my your his her our their not no do does did have has had will would can could should may might about into over after before between through during each other some any more most very just also than then so such if but".split())

def _words(text):
    return [w.lower() for w in re.findall(r"[A-Za-z']+", text) if w.lower() not in STOP and len(w) > 2]

def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]

def extractive_summary(text, max_sentences=3):
    """Entry Highlights / Multi-Entry Summary: top sentences by keyword weight."""
    sents = _sentences(text)
    if not sents:
        return ""
    freq = Counter(_words(text))
    scored = sorted(sents, key=lambda s: sum(freq[w.lower()] for w in _words(s)), reverse=True)
    picked = [s for s in sents if s in scored[:max_sentences]]
    return " ".join(picked) if picked else sents[0]

def title_suggestions(text, n=3):
    """Title Suggestions: keyword-based, no key needed."""
    freq = Counter(_words(text))
    top = [w.capitalize() for w, _ in freq.most_common(3)]
    sents = _sentences(text)
    out = []
    if sents:
        first = sents[0].strip()
        out.append(first[:60].rstrip(".!?") + ("…" if len(first) > 60 else ""))
    if top:
        out.append(" ".join(top))
        out.append(f"A Day of {' and '.join(top[:2])}" if len(top) >= 2 else top[0])
    return out[:n]

def go_deeper_prompts(text):
    """Go Deeper: follow-up prompts generated from the entry's keywords."""
    topics = [w for w, _ in Counter(_words(text)).most_common(3)]
    base = [
        "What did this moment teach you that you didn't expect?",
        "How would you describe today to yourself in ten years?",
        "What would you change if you could relive this day?",
    ]
    if topics:
        base.insert(0, f"You wrote a lot about '{topics[0]}' — what does it mean to you right now?")
        if len(topics) > 1:
            base.insert(1, f"How are '{topics[0]}' and '{topics[1]}' connected in your life?")
    return base[:4]

def daily_chat_reply(history, message):
    """Daily Chat: rule-based reflective conversation; asks about the day and
    can turn the answers into an entry (the caller saves the transcript)."""
    m = message.lower()
    if any(w in m for w in ("sad", "bad", "tired", "stressed", "angry", "upset")):
        return ("That sounds like a heavy day. What was the hardest moment — "
                "and was there anything, however small, that helped?")
    if any(w in m for w in ("happy", "great", "amazing", "excited", "good", "wonderful")):
        return ("Lovely — what made it feel that way? Tell me the one detail "
                "you'd want to remember about today.")
    if any(w in m for w in ("work", "job", "boss", "meeting")):
        return "How did work feel today — and what would a good work day look like tomorrow?"
    if "done" in m or "finished" in m or "that's all" in m:
        return ("Thank you for sharing. Shall I turn this chat into a journal "
                "entry? Say 'save it' and I'll draft it for you.")
    if "save it" in m:
        return "SAVEDRAFT"
    return ("Tell me more about today — what happened, how it felt, "
            "and what stood out most?")

def ai_cover_svg(title):
    """AI Image Generation fallback (no key): a generated gradient/pattern cover."""
    import hashlib
    h = hashlib.md5(title.encode()).hexdigest()
    c1, c2 = "#" + h[:6], "#" + h[6:12]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/>'
            f'</linearGradient></defs><rect width="800" height="450" fill="url(#g)"/>'
            f'<circle cx="620" cy="110" r="70" fill="#ffffff" opacity="0.25"/>'
            f'<circle cx="120" cy="360" r="90" fill="#ffffff" opacity="0.15"/>'
            f'<text x="40" y="240" font-family="Georgia,serif" font-size="42" fill="#fff">'
            f'{title[:40]}</text></svg>')

def byok_chat(endpoint, api_key, model, messages):
    """Optional BYOK OpenAI-compatible chat call. Returns text or None."""
    if not endpoint or not api_key:
        return None
    try:
        req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions",
            data=_json.dumps({"model": model or "gpt-4o-mini", "messages": messages}).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            return _json.load(r)["choices"][0]["message"]["content"]
    except Exception:
        return None
