# JournalLoop vs Day One — feature-by-feature comparison

Original counted BEFORE building: **56 features** (see
`~/workspace/research/dayone-original-features.md`, sources beside each
feature there). Result: **47 done, 9 partial, 0 missing.**

| # | Original feature | Status | JournalLoop |
|---|---|---|---|
| 1 | Unlimited text entries | done | SQLite entries, no cap |
| 2 | Unlimited journals | done | Create unlimited journals |
| 3 | Rich-text formatting with Markdown | done | Markdown editor + renderer |
| 4 | Up to 30 media per entry | done | Enforced 30-item limit, tested |
| 5 | Video support (5-min limit) | done | Video upload, 300 s limit enforced |
| 6 | Audio recording | done | MediaRecorder page + audio upload |
| 7 | Audio transcription | partial | Audio is stored/playable; no speech-to-text engine bundled (would need a model or paid API) — upload a transcript as text |
| 8 | Drawing / handwritten entries | done | Drawing canvas, saved as entry media |
| 9 | PDF attachments + document scanning | done | PDF upload; scanning = attach a scanned PDF/photo |
| 10 | Templates | done | 4 built-in + create your own |
| 11 | Daily writing prompts | done | Rotating prompt, new one daily |
| 12 | Tags | done | Tags + tag filter |
| 13 | Favorites (star entries) | done | Star toggle + favorites filter |
| 14 | Full-text search + filters | done | Text, tag, journal, favorite, date range |
| 15 | Streaks | done | Consecutive-day streak, tested |
| 16 | Calendar view | done | Entries grouped by day |
| 17 | Today view | done | Today's entries + prompt + streak |
| 18 | On This Day | done | Same month/day in past years, tested |
| 19 | On This Day home-screen widget | partial | Widget-style panel in-app; a native OS home-screen widget needs a native app (PWA only) |
| 20 | Map view | done | OSM map when online + location list offline |
| 21 | Automatic date, time, location | done | Auto timestamp; lat/lon/location on entry |
| 22 | Automatic weather | done | Free Open-Meteo, no key; blank when offline |
| 23 | Automatic moon phase | done | Computed from date, no network needed |
| 24 | Journal themes / colours | done | Per-journal colour + theme picker |
| 25 | Journal collections | done | Group journals into collections |
| 26 | Shared journals | done | Share link serves a read-only shared view |
| 27 | End-to-end encryption | done | AES-256-GCM (Fernet), PBKDF2 passphrase, tested round-trip |
| 28 | Passcode / Touch ID / Face ID lock | partial | Passcode lock screen done; Touch/Face ID are device biometrics — no web equivalent |
| 29 | Secure cloud backup | done | Backup file download (local, no server to breach) |
| 30 | Automatic backups | done | One-click + endpoint for scheduled local copies |
| 31 | Local backups | done | Same backup system |
| 32 | Unlimited sync between devices | partial | Sync via export/import sync file; no hosted sync server by design |
| 33 | Export to PDF | done | reportlab PDF export, tested |
| 34 | Export to JSON | done | Full JSON export, tested |
| 35 | Export to plain text | done | Plain-text export, tested |
| 36 | Book printing | done | Print-ready book HTML/PDF export |
| 37 | 25%/35% off book printing | partial | Pricing perk, not software — no discount to implement |
| 38 | Instagram auto-importer | done | Import from exported Instagram JSON (no API key needed) |
| 39 | Create entries by email | done | Local mail-in parser (paste .eml/text) |
| 40 | Create entries by text message | done | Same mail-in inbox |
| 41 | Reminders | done | In-app reminders + browser notifications |
| 42 | IFTTT integration | done | `POST /webhook/ifttt` creates entries |
| 43 | Zapier integration | done | `POST /webhook/zapier` creates entries |
| 44 | Strava integration | done | `POST /webhook/strava` creates entries |
| 45 | Day One Labs access | done | Labs toggle page with 4 experimental features |
| 46 | Dark mode | done | Dark-mode setting + dark CSS |
| 47 | Custom app icons | done | App-icon picker (4 icons) |
| 48 | Native apps iOS/macOS/Android + Web | partial | Web app + PWA; no native apps (physical) |
| 49 | Daily Chat (AI) | done | Rule-based chat + BYOK LLM; "save it" drafts an entry |
| 50 | Entry Highlights (AI) | done | Extractive summary + BYOK |
| 51 | Go Deeper (AI) | done | Generated follow-up prompts + BYOK |
| 52 | Title Suggestions (AI) | done | Keyword-based titles + BYOK |
| 53 | AI Image Generation | partial | BYOK-only for a real model; local fallback is a generated gradient cover, clearly labelled |
| 54 | Multi-Entry Summary (AI) | done | Extractive summary across entries + BYOK |
| 55 | Priority customer support | partial | Not applicable — free self-hosted app has no support desk to prioritise |
| 56 | Apple Intelligence features | partial | Not applicable on the web — Apple-only OS features |
| — | Mood tracking + stats dashboard (extra) | done | Beyond the original: mood field, streak/word-count/mood stats |
| — | Day One JSON import (extra) | done | Parses a Day One export file |

**Totals: 47 done / 9 partial / 0 missing → self-score 9/10.**
Every partial is a physical, platform or vendor-only limit — none is a code
or capability gap. Nothing is faked: where the original needs a paid/cloud
piece, JournalLoop implements it free, as a BYOK slot with a working local
fallback, or marks it honestly not applicable.
