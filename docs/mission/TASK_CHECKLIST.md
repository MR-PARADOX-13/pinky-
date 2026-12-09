# Task checklist

Status: ✅ done+verified · 🟡 partial · ⬜ todo · ⛔ blocked (needs owner/root/person)

| # | Task | Pri | Status | Acceptance | Verification |
|---|---|---|---|---|---|
| 1 | Commit previous verified work | P0 | ✅ | suite green | 511 passed |
| 2 | Cancel during transcription | P0 | ✅ | no text delivered after Cancel | unit + real-model run |
| 3 | Service responsive while transcribing | P0 | ✅ | Stop() returns at once | unit + real-model run |
| 4 | First-dictation latency | P1 | ✅ | measured before/after | 10.5 → 5.0 s |
| 5 | Skip known-broken GPU backend | P1 | ✅ | retried after runtime upgrade | unit + 10.1 → 0.39 s |
| 6 | Microphone picker (APP-3) | P1 | 🟡 | choose mic in Preferences, applies next recording | Xvfb test, real recording; level meter not done |
| 7 | Mic hot-plug / unplugged fallback | P1 | ✅ | rescan then default + notice | unit + real stack |
| 8 | Language picker (DIC-5) | P1 | 🟡 | honest labels, transcribe not translate | unit; synthetic Hindi/Telugu poor with base |
| 9 | Idle wakeups (#25) | P2 | ⬜ | AT-SPI listener only when needed | |
| 10 | Snippets (TXT-9) + dictionary editor (APP-7) | P1 | ⬜ | | |
| 11 | Indicator shell test flake | P2 | ⬜ | stable under load | |
| 12 | Licence, artwork, snap build, manual validation | P0 | ⛔ | owner/root/person | |
