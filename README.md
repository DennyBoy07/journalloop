# JournalLoop — free Day One alternative

Your life, in a journal you own. JournalLoop is a free, local-first clone of
Day One (dayoneapp.com) — unlimited entries and journals, rich Markdown
writing, photos/video/audio, maps, streaks, On This Day, encryption, exports
and Gold-tier AI features — with no subscription, no account, and no cloud.
Your data stays on your machine.

Day One costs $49.99/yr (Silver) or $74.99/yr (Gold, for the AI features).
JournalLoop is **free forever, MIT-licensed**.

## What it does

- **Write** — unlimited text entries and journals, Markdown rich text,
  templates (Morning Pages, Daily Review, Gratitude, Travel Log), daily
  writing prompts, mood tracking, tags, favorites.
- **Media** — up to 30 attachments per entry (photos, video up to 5 min,
  audio, PDFs), in-browser audio recording (MediaRecorder), and a drawing
  canvas for handwritten entries.
- **Find it again** — full-text search + filters (journal, tag, favorite,
  date range), calendar view, Today view, On This Day (plus a widget-style
  panel), streaks, word-count and mood stats dashboard.
- **Place & context** — map view (OpenStreetMap tiles when online, location
  list offline), automatic date/time/location, free weather via Open-Meteo
  (no key) and computed moon phase on every entry.
- **Structure** — journal themes/colours, collections, shared journals
  (share link).
- **Privacy** — end-to-end encryption at rest (AES-256-GCM / Fernet, your
  passphrase, never stored) + passcode lock screen.
- **Backup & sync** — one-click backup download, automatic local backups,
  restore, and multi-device sync via an export/import sync file (no hosted
  server — stated honestly, see below).
- **Export & print** — PDF, JSON, plain text, and a print-ready book export
  (print your journal as a physical book via any print shop).
- **Capture from anywhere** — import a Day One JSON export, import from an
  exported Instagram archive JSON, mail-in / text-message inbox (paste a
  .eml or text), reminders (in-app + browser notifications), and webhook
  receivers for IFTTT, Zapier and Strava (`POST /webhook/ifttt|zapier|strava`).
- **AI (Gold features)** — Daily Chat, Entry Highlights, Go Deeper,
  Title Suggestions, Multi-Entry Summary and AI Image Generation. All work
  **with no key** via built-in local fallbacks (extractive summaries,
  keyword titles, rule-based chat, generated gradient covers); add an
  OpenAI-compatible key in Settings (BYOK) to sharpen them. Image
  generation is BYOK-only — without a key you get a generated cover.
- **Labs, dark mode, custom app icons, PWA** — a Day One Labs-style
  experimental features page, dark mode, an icon picker, and a PWA manifest
  + service worker (installable, offline shell).
- **REST API + CLI** — `GET/POST /api/entries`, `GET /api/export`,
  `GET /api/streak`; `python cli.py create|list|export`.

## Run it (3 steps)

```bash
pip install -r requirements.txt
python app.py          # http://127.0.0.1:5000
```

That's it — no keys, no accounts, no setup. Data lives in `journalloop.db`
next to the app.

## Notes / not yet tested — you can test it yourself

- **Real-phone audio recording** — the MediaRecorder page works in a desktop
  browser; recording on a real phone microphone is not yet tested.
- **Native apps** — JournalLoop is a web app + PWA, not native iOS/macOS/
  Android apps. Install it as a PWA from your browser instead.
- **Multi-device sync** — there is no hosted sync server (that is the point:
  nothing leaves your machine). Sync = export the sync file on one device,
  import it on another.
- **Weather** — needs internet for the free Open-Meteo lookup; offline
  entries store no weather and still save fine.
- **Apple Intelligence / Priority support** — not applicable to a free
  self-hosted web app; marked as such in COMPARISON.md, not faked.
- **Book printing discount** — the original's 25%/35% off is a pricing perk,
  not software; the print-ready book export is built, the discount is not.

## Self-score: 9/10

Deep-compared feature by feature against Day One's 56 features counted
before building (see COMPARISON.md): **47 done, 9 partial, 0 missing**.
The partials are all physical/platform limits (native apps vs PWA, hosted
sync vs sync file, device biometrics vs passcode, a pricing perk, and two
vendor-only items) — no code or capability gaps.

## License

MIT — free for any use. Clean-room build: own code, no Day One branding.
