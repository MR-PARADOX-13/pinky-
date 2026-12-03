# Pinky Intelligence Engine — architecture

Status (2026-12-03): **foundation and smart stages built** (Stage 3B: §14) — engine, guard, `raw`/`light`/`smart`
modes, the light stages, one smart stage (`backtrack`, numbers only), and
"paste original instead". See §13 for what was built and how it differs from
this design. Not built yet: the other smart stages, settings UI, LLM stage.

Requirements this answers: [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md) §TXT.
Competitor reference: Wispr Flow's Backtrack, cleanup levels, lists, dictionary,
snippets and styles ([COMPETITOR_ANALYSIS.md](COMPETITOR_ANALYSIS.md)).

## 1. Principles

1. **Never change meaning silently.** Every stage proves it kept the invariants
   (§5) or its edits are thrown away.
2. **Deterministic first.** Rules handle what rules can handle reliably. A local
   language model is an optional, last stage, used only where a benchmark shows
   it helps (§7), and its output passes the same guard.
3. **Explainable and reversible.** The engine returns the raw transcript, the
   final text, and a list of every edit with the rule that made it. "Paste the
   original instead" is always one action away.
4. **Offline and cheap.** Pure Python, no network, no model needed below the
   LLM stage. Budget: under 5 ms for 100 words (§8).
5. **Today's behaviour is the default.** The current output equals the `light`
   mode (§3); nothing new runs until the user turns it on.

## 2. Where it sits

```
mic → VAD → STT engine ──raw──► Intelligence Engine ──final──► delivery (insert / clipboard / review)
                 ▲ vocabulary bias (hotwords)        │
                 │                                   └──► Result{raw, final, edits} → history (opt-in), UI
```

Today, `FlowController._transcribe()` calls `apply_replacements`,
`fuzzy_correct` and `format_basic` in a fixed order. They become stages of the
engine and the controller calls one function: `engine.process(raw, context)`.

## 3. Modes

| Mode | What runs | Use |
|---|---|---|
| `raw` | Whitespace trim only. The engine's output is the STT output. | Debugging, users who want exact words |
| `light` (default) | Today's behaviour: replacements, vocabulary correction, repeated-word collapse, sentence capital, end punctuation. Fillers and spoken punctuation as the user sets them. | Everyday dictation |
| `smart` | `light` + self-corrections, false starts, lists, paragraphs, snippets, style. Optional LLM stage if enabled. | Wispr-like cleanup |

A **profile** picks the mode and options per focused application (§6).

## 4. Data model

```python
@dataclass(frozen=True)
class Span:            # half-open character range in the CURRENT text
    start: int
    end: int
    kind: str          # "url" | "path" | "code" | "number" | "term" | "email" | ...

@dataclass(frozen=True)
class Edit:
    stage: str         # "fillers", "backtrack", ...
    rule: str          # e.g. "backtrack.same_type_number"
    before: str
    after: str
    at: int            # offset in the text the stage received

@dataclass
class Doc:             # what flows between stages
    text: str
    protected: list[Span]
    edits: list[Edit]

@dataclass(frozen=True)
class Result:
    raw: str           # STT output, untouched
    final: str         # what is delivered
    edits: tuple[Edit, ...]
    rejected: tuple[str, ...]   # stages whose edits the guard reverted, and why
    mode: str
```

A **stage** is a pure function plus metadata:

```python
class Stage(Protocol):
    name: str
    def apply(self, doc: Doc, ctx: Context) -> Doc: ...
```

`Context` carries the settings, the active profile, the user dictionary,
snippets and the focused app id. Stages never read files or global config; the
engine is constructed from a settings object, so each stage is unit-testable
with plain strings.

## 5. The guard (meaning invariants)

After each stage the engine compares its input and output Docs:

| Invariant | Check |
|---|---|
| Protected spans untouched | every protected span's text is byte-identical in the output |
| Numbers preserved | multiset of number tokens (digits, and number words → values) is equal, **except** numbers removed by an edit whose rule is a self-correction (the replaced value) |
| Negations preserved | count of `not`, `n't`, `no`, `never`, `nothing`, `nobody`, `none`, `neither`, `nor`, `without` is equal, except inside text a self-correction removed |
| Dictionary terms preserved | every user-dictionary term in the input is still in the output |
| No invented words (deterministic stages) | every output word is an input word, a punctuation literal, or a snippet/dictionary expansion |
| Bounded change (LLM stage only) | word-level edit distance ≤ a mode-specific ratio of the input length |

A failing stage is **reverted as a whole**, the reason goes into
`Result.rejected`, and the pipeline continues with the next stage. A test
suite runs every stage against an adversarial corpus (§9) and asserts the
guard never has to fire in deterministic stages — if it does, the stage has a
bug.

## 6. Stages (in order)

| # | Stage | Mode | Deterministic rule set (summary) | Source today |
|---|---|---|---|---|
| 1 | `normalize` | all | Unicode NFC, collapse horizontal whitespace, trim | `basic.py` |
| 2 | `protect` | light+ | Mark URLs, emails, paths, file names, `--flags`, backtick code, camelCase / snake_case identifiers, **numbers, dates, times, money**, and user-dictionary terms as protected spans | `basic.py` `_FROZEN` (extended) |
| 3 | `replacements` | light+ | User replacement map, whole-word, outside protected spans | `replacements.py` |
| 4 | `vocabulary` | light+ | Fuzzy correction toward dictionary terms (existing threshold 0.75, words ≥ 4 letters) | `replacements.py:fuzzy_correct` |
| 5 | `spoken_punctuation` | opt-in | "comma", "full stop", "question mark", "new line", "new paragraph", "open quote" … Only when the word stands alone between pauses or at a clause end; "a comma-separated list" stays literal | `basic.py` (extended) |
| 6 | `commands` | smart | In-utterance editing words: "scratch that" (drop the preceding clause), "new paragraph" | new |
| 7 | `backtrack` | smart | `X <trigger> Y` → `Y` when X and Y are the **same type** (number, time, weekday, month, a word repeated with a changed neighbour). Triggers: "actually", "I mean", "no wait", "sorry", "or rather". "I actually like it" is untouched (no same-type pair). | new |
| 8 | `false_starts` | smart | Restarted phrase: a 2–6-word sequence immediately repeated with a continuation ("I think we I think we should" → "I think we should"); single repeated words already handled | new (extends `_REPEAT`) |
| 9 | `fillers` | opt-in (on in smart) | um, uh, erm, er, ah, hmm; "like"/"you know"/"I mean" **only** as fillers between commas/pauses — never as verbs | `basic.py` (extended) |
| 10 | `lists` | smart | "one … two … three …", "first … second … then …", "number one …" with ≥ 2 items → numbered or bulleted lines; the lead-in clause stays a sentence | new |
| 11 | `paragraphs` | smart | Break on spoken "new paragraph" or a long pause (VAD gap ≥ setting, needs segment timestamps from the engine) | new |
| 12 | `snippets` | smart | Utterance (or clause) matches a snippet trigger exactly, case/punctuation-insensitive → replaced by the stored text, which is then protected | new |
| 13 | `casing_and_punctuation` | light+ | Sentence capitals, end punctuation, spacing around punctuation, capital "I" | `basic.py` |
| 14 | `style` | smart | Per profile: `as-spoken`, `formal` (expand contractions only from a fixed table; no rewording), `casual` (no end period on single-sentence chat messages, lower-case start allowed) | new |
| 15 | `llm` | opt-in | Optional local model (grammar/clarity). §7 | new |

Developer mode (later milestone) adds a `code_symbols` stage between 5 and 6:
"open paren", "arrow", "snake case user id" → `user_id`, with its output
protected.

## 7. Optional local language model stage

- **Off by default and not installed by default.** Flow never needs it.
- Runs only against `localhost` (e.g. an Ollama or llama.cpp server the user
  already runs, or a bundled small model later). No other network access.
- **Input:** the deterministic `final` text, never the raw audio. **Output:**
  rejected unless it passes the guard (§5) including the bounded-change rule.
- **Timeout** (default 1.5 s): on timeout or error, deliver the deterministic
  text and say so in the result.
- **Gate before it ships:** on the evaluation corpus (§9) it must reduce the
  edit distance to the human reference by a measured margin versus `smart`
  without the LLM, with zero guard violations allowed through. If it doesn't,
  it stays experimental.
- Prompt and model name are visible in Preferences; nothing hidden.

This changes the 2026-11-28 decision in `ROADMAP.md` (Ollama rejected) to
"optional, local-only, guarded, off by default" per the 2026-12-03 brief.

## 8. Performance

- Deterministic stages: ≤ 5 ms for 100 words, ≤ 20 ms for 1,000 words on this
  laptop (Core Ultra 7 258V). Measured by a benchmark test.
- Compiled regexes built once per settings change, not per utterance.
- No model, thread or file I/O in stages 1–14.

## 9. Evaluation

- `tests/fixtures/text/*.yaml`: utterance → expected output per mode, with a
  `why` line. Seeds: every example in this document, Wispr's documented Backtrack
  example, and adversarial cases (literal "comma", "I actually like it",
  "it's not two it's three", phone numbers, version strings `v1.2.3`, URLs said
  inside sentences, code identifiers, Telugu text that must pass through).
- Metrics: exact match per mode; **guard violations = 0**; words changed per
  100 words (to watch over-editing).
- A property test feeds random text through all stages and asserts the
  invariants and idempotence (`process(process(x)) == process(x)` for the
  deterministic stages).

## 10. Storage and privacy

- `Result.raw` is kept in memory for the last dictation so the UI can offer
  "paste original instead".
- It is written to disk **only** if history is enabled (opt-in), with the
  user's retention setting; otherwise nothing changes from `PRIVACY.md`.
- Edits are never logged with their text; logs say only stage names and counts.

## 11. Code layout

```
flow/text/
  engine.py          Engine(settings).process(raw, context) -> Result; mode → stage list
  model.py           Span, Edit, Doc, Result, Context
  guard.py           invariants (§5)
  stages/            one module per stage; each exports STAGE
  basic.py           kept: format_basic() becomes a thin wrapper over the `light` pipeline
```

## 12. Build order (each a separate, reviewed phase)

1. **Engine skeleton + guard + `light` mode** reproducing today's output
   exactly (all existing formatter tests pass unchanged); `Result.raw`
   available; "paste original" in the UI.
2. Settings store and Preferences switches: mode, fillers, spoken punctuation.
3. `backtrack`, `false_starts`, `commands` with the evaluation corpus.
4. `lists`, `paragraphs` (needs segment timestamps from the STT backend).
5. `snippets` and the dictionary editor (UI) + learning suggestions from history.
6. Profiles per focused app, `style`.
7. Optional `llm` stage behind the gate.

## 13. Implementation notes (Stage 3A, 2026-12-03)

**Code:** `flow/text/engine.py` (TextEngine, modes), `flow/text/model.py`
(Edit, Context, StageResult, Result), `flow/text/stages.py` (all stages in one
module while they are small), `flow/text/guard.py` (tokens, SCOPE, validators).
`flow/text/basic.py` is unchanged and remains the reference for light-mode
compatibility tests.

**Stages built:** `trim` (raw), `replacements`, `vocabulary`, `whitespace`,
`spoken_punctuation`, `fillers`, `backtrack`, `repeats`, `casing`.
Smart = light + `fillers` + `backtrack`. Order change from §6: `fillers` runs
before `backtrack`, so "2 um actually 3" still matches.

**Each stage result** records its input, output, edits, duration, and status
(`applied`, `unchanged`, `rolled_back`, `failed`) with a reason.

**Guard, as built.** Every change must be declared as an `Edit(rule, before,
after, at)`. The guard:
1. validates each edit structurally for its rule (e.g. `replacement.user` must
   match the user's map; `repeat.collapse` must be one word repeated;
   `backtrack.number` must be `<number> <trigger> ` found at that offset in
   the stage input with a number right after it);
2. compares input and output as multisets of meaning tokens — protected
   spans, numbers (with units), negations, dictionary terms, names, words —
   and requires every removed or added token to be covered by an edit whose
   rule may touch that kind of token (`SCOPE`).

This resolves the number-preservation vs self-correction conflict: only
`backtrack.number` (and the user's own replacement map) may remove a number,
and only where the text really says "2 actually 3". A stage that changes 2 to
3 any other way is rolled back. Passing the guard means every change was
declared, allowed and well-formed — not that meaning is proven unchanged.

**Protected spans** (never handed to a stage): URLs, emails, backtick code,
paths, versions (`v1.2.3`), file names, `--flags` and `-f` flags, camelCase,
snake_case, and tokens with code symbols (`= < > | & $ ; { } [ ] \ ^ :: -> ()`).
"Terminal commands" are covered only through these pieces (flags, paths,
symbols), not recognised as whole commands.

**Light-mode compatibility.** All 18 existing formatter cases pass, and a
seeded fuzz test compares light mode with the old chain. During development
160,000 random inputs showed zero differences on ordinary words; every
difference found involved one of these intentional fixes:
1. no edits inside emails, code symbols, short flags or versions (the old
   formatter could remove "um" from `um@site.com` or rewrite a URL path);
2. text that starts with a protected span is not capitalised mid-sentence
   (`my_file.py Is ready` was a bug);
3. repeated number words and negations are kept ("one one two", "no no"),
   like repeated digits already were.

**Paste original.** The service keeps `{raw, final, how delivered, focused
field}` in memory for `ORIGINAL_TRANSCRIPT_SECONDS` (120 s), dropped when a
new dictation starts. `PasteOriginal` / `pinky-flow paste-original`:
- typed text: replaced in place only if the same accessible field still has
  focus, is not a password field, and the text just before the caret is
  exactly what was pasted; the original is inserted before the old text is
  deleted, so a failure never loses text;
- otherwise (clipboard or review delivery, focus moved, text edited, app
  without accessibility): the original is copied to the clipboard; nothing
  is typed anywhere.
The in-place path uses AT-SPI `EditableText` and is **not yet verified on a
real desktop** (unit-tested with fakes only).

**Not built:** settings store/UI (mode is `TEXT_MODE` in `config.py`),
false starts, editing commands, lists, paragraphs, snippets, styles,
profiles, LLM stage, history.

## 14. Stage 3B (2026-12-03): settings, smart stages, recovery

**Settings** (`flow/settings.py`, [CONFIGURATION.md](CONFIGURATION.md)): the
controller asks a `SettingsStore` for the current settings on every
dictation; the store re-reads `settings.json` only when its mtime/size
changes, and the engine is rebuilt only then.

**Smart pipeline** (each stage only if enabled, English-only stages skipped
for other languages and for mostly non-Latin text):
`replacements → vocabulary → whitespace → smart_punctuation → fillers →
backtrack → scratch_that → false_starts → repeats → lists → sentence_case →
casing`.

| Stage | Rule(s) | How it is validated by the guard |
|---|---|---|
| `backtrack` | `backtrack.correction` | `CORRECTION` regex (date, weekday, month, number/time, name) must match exactly that text at that offset; old and new of one kind; names only after "I mean"/"or rather" |
| `scratch_that` | `command.scratch_that` | the edit must be one the detector finds in the stage input: "scratch that" preceded by `, . ; ! ?` and followed by punctuation or the end; removes back to the previous sentence end |
| `false_starts` | `false_start.repeat` | before = the kept phrase twice (case-insensitive), ≥ 2 words; phrases with numbers/negations skipped |
| `lists` | `list.marker` | the edit must be one the detector finds; markers in order from 1 (ordinals need a comma), ≥ 2, no empty items, not inside protected spans |
| `smart_punctuation` | `punctuation.spoken`, `whitespace.collapse` | command word from `ALL_PUNCTUATION`; skipped after "the/a/this/…/long/short" and before "of/separated/-" |
| `sentence_case` | `casing.first_letter` | same letters, only case changes; not after abbreviations or inside protected spans |

Rules that need context register their validator and scope with
`guard.register()`; their validator re-runs the stage's own detector on the
stage input, so an edit is accepted only if it corresponds to an explicit
command in the text.

**Paste original, reviewed.** Findings and changes:
- *Not atomic*: AT-SPI has no transactions; any two calls can interleave with
  typing. → In-place replacement is now **off by default**
  (`paste_original_in_place`); the default is clipboard-only recovery.
- *Duplicate text*: the old check accepted the expected text anywhere before
  the caret. → It must occur **exactly once** in the field and end at the caret.
- *Race after insert*: → re-verify both the inserted text and the old text
  before deleting; if they moved, our insert is deleted again ("untouched"),
  else "partial".
- *Partial failure*: → reported as "partial", original copied too, and
  in-place is never retried for that dictation.
- *Focus change*: unchanged (same accessible object, not a password field).
- *Retention*: `keep_original` / `original_seconds` settings.

**Not built:** snippets, styles, per-app profiles, LLM stage, history.
