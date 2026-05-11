# 🎬 Autonomous Content Factory

A fully autonomous multi-agent pipeline that turns a niche prompt into a
finished vertical Short / Reel (9:16, ≤60s) ready for manual upload — with
**viral-format-aware scripts**, **karaoke captions**, **beat-synced cuts**,
**SFX whooshes**, and a **pattern-critic feedback loop**.

> **Three ways to run it:**
> - `TIER=copilot` — uses your **GitHub Copilot subscription** (Claude Opus 4.7 + GPT-5-mini, no extra API keys)
> - `TIER=free` — Gemini + edge-tts + Pollinations.ai (truly $0)
> - `TIER=paid` — Claude Opus + GPT-5.5 + ElevenLabs + DALL·E 3

## Pipeline

```
       ┌──────────────────┐                        ┌──────────────────┐
START ─┤ topic_resolver   │  (when --topic given)  │ trend_hunter     │
       └────────┬─────────┘                        └────────┬─────────┘
                └────────────────┬───────────────────────────────┘
                        ▼
                ┌────────────────┐
                │  Script Writer │   (format-aware, plans emotional_arc + hero scenes)
                └────────┬───────┘
                         ▼
                ┌────────────────┐
                │ Pattern Critic │   (9-pt structural + 5-axis emotional judge → auto-rewrite)
                └────────┬───────┘
                         ▼
                ┌────────────────┐
                │  Hook Tester   │   (3 alt hooks → alt_hooks.txt)
                └────────┬───────┘
                         ▼
                ┌────────────────┐
                │ Visual Director│   (style bible + cinematic per-scene prompts)
                └────────┬───────┘
                         ▼
                ┌────────────────┐
                │  Fact Checker  │
                └────────┬───────┘
                                 ▼
                ┌────────────────┼────────────────┐
                ▼                ▼                ▼
       ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
       │  Voiceover   │  │   Thumbnail  │  │ SEO/Hashtag  │
       │  + karaoke   │  │   Designer   │  │              │
       │  word cues   │  │              │  │              │
       └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
              └─────────────────┼─────────────────┘
                                ▼
                       ┌─────────────────┐
                       │  Video Editor   │  (libass burn-in, beat-sync,
                       │  ffmpeg compose │   SFX cuts, hook overlay,
                       └────────┬────────┘   Ken Burns, color grade)
                                ▼
                  output/runs/<run_id>/final.mp4
```

A separate `analyze` command pulls YouTube + Instagram metrics post-upload.

## ✨ What makes the output Reels-native

| Feature | What it does |
|---|---|
| **5 viral formats** (`-F`) | `pov`, `tier_rank`, `horror`, `transformation`, `hot_take` — each has its own hook style, structure, CTA, scene density, info-density target, and visual orientation (literal vs symbolic) baked into the LLM prompt. |
| **Emotional arc planning** | Script Writer plans an explicit `emotional_arc` (e.g. *curiosity → tension → dread → realization → release*) **before** writing scenes, then assigns one `emotional_beat` per scene the script must land. |
| **Visual Director (style bible)** | Builds one `VisualIdentity` for the whole Reel — palette, lighting, weather, lens, film stock, motifs, mood, director references — then rewrites every scene's literal visual into a 40-60 word **cinematic, symbolic** prompt anchored to that bible. Every cut feels like one film. |
| **Hero-scene routing** | Hook + twist + final payoff are flagged `hero=true` and routed to a premium image provider (fal.ai Flux Pro Ultra) when `FAL_KEY` is set; everything else stays free. ~$0.12/reel typical. |
| **Pattern Critic (structural + emotional)** | 9-point structural checklist **plus** 5-axis LLM judge (curiosity / tension / cinematic / not-too-literal / emotional-weight). Auto-rewrites once if either dimension scores low. |
| **Hook Tester** | Generates 3 alt hooks per script (different patterns) saved to `alt_hooks.txt` for repost A/B testing. |
| **Karaoke captions** | 2-words-per-cue, 140pt Impact, thick outline + drop shadow, pop-in scale animation. Words wrapped in `**bold**` in the script flash **yellow** with a stronger pop. |
| **Hook overlay** | Big drawtext of the hook on the first 2.2s with fade in/out. |
| **Beat-synced cuts** | librosa detects bg-music beat times; scene boundaries snap to nearest beat (±0.30s). |
| **SFX on every cut** | Bundled whoosh + impact stings auto-mixed ~80ms before each cut. |
| **Cinematic color grade** | `eq` contrast +10%, saturation +30%, gamma 0.96, vignette. |
| **Stronger Ken Burns** | Zoom 1.0 → 1.35 with per-scene direction variation (in / out / drift). |
| **Bundled CC-BY music** | 4 cinematic tracks (Kevin MacLeod, CC-BY 4.0) auto-discovered from `assets/music/`. |
| **Project-local libass ffmpeg** | `.bin/ffmpeg` (evermeet 8.1.1-tessus) used preferentially so caption burn-in always works. |

## ⚙️ Tier-driven config

| `TIER`    | LLM (reasoning)     | LLM (fast)        | TTS         | Default Images  | Hero Images          | Cost / Short |
|-----------|---------------------|-------------------|-------------|-----------------|----------------------|--------------|
| `copilot` | Claude Opus 4.7     | gpt-5-mini (free) | edge-tts    | Pollinations    | fal.ai Flux Pro *    | **$0** (or ~$0.12 with FAL_KEY) |
| `free`    | Gemini 1.5 Pro      | Gemini 1.5 Flash  | edge-tts    | Pollinations    | (same)               | $0           |
| `paid`    | Claude Opus 4.7     | GPT-5.5           | ElevenLabs  | DALL·E 3        | fal.ai Flux Pro      | ~$0.20–0.40  |

\* Hero scenes (hook + twist + final payoff) are auto-routed to fal.ai Flux Pro
Ultra when `FAL_KEY` is set, regardless of tier. Everything else uses the
default provider. Set `HERO_IMAGE_PROVIDER` to override.

Per-subsystem overrides take precedence over `TIER`:

```bash
TIER=copilot
LLM_FAST_PROVIDER=anthropic         # use Claude for fast role too
TTS_PROVIDER=elevenlabs             # premium voice with cheap LLMs
COPILOT_FAST_MODEL=gpt-5.5          # opt into GPT-5.5 (consumes premium quota)
```

Valid values:
- `LLM_REASONING_PROVIDER` / `LLM_FAST_PROVIDER` ∈ `copilot | anthropic | openai | google`
- `TTS_PROVIDER` ∈ `elevenlabs | edge`
- `IMAGE_PROVIDER` ∈ `dalle | pollinations | fal_flux | none`
- `HERO_IMAGE_PROVIDER` ∈ same as above (defaults to `fal_flux` if `FAL_KEY` set)
- `POLLINATIONS_MODEL` ∈ `flux-realism` (default) | `flux` | `flux-anime`
- `FAL_IMAGE_MODEL` (default `fal-ai/flux-pro/v1.1-ultra`)
- `COPILOT_REASONING_MODEL` (default `claude-opus-4.7`)
- `COPILOT_FAST_MODEL` (default `gpt-5-mini` — free 0× multiplier)

## 🚀 Quickstart

### 1. Install

```bash
git clone git@github.com:darkshadow2708/Content-Factory.git
cd Content-Factory
make install                    # creates .venv, installs deps
make bootstrap                  # downloads static ffmpeg+ffprobe into .bin/ (skip if you already have ffmpeg on PATH)
cp .env.example .env            # then edit .env
```

### 2. Pick a tier and add the one key you need

**Copilot tier (recommended if you have Copilot)**
```bash
# .env
TIER=copilot
```
Make sure the `copilot` CLI is logged in (`copilot --version`).

**Free tier**
```bash
# .env
TIER=free
GEMINI_API_KEY=...   # https://aistudio.google.com/apikey (free)
```

**Paid tier**
```bash
# .env
TIER=paid
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
ELEVENLABS_API_KEY=...
ELEVENLABS_VOICE_ID=21m00Tcm4TlvDq8ikWAM
```

### 3. Run

```bash
# Auto-discover trend in a niche
content-factory run -n "AI agents"

# Pin an exact topic + format + extra context
content-factory run \
  -n "Cinematic AI Futures & Human Survival" \
  -t "The Last Generation With Normal Jobs" \
  -F hot_take \
  -c "Tone: cinematic, urgent, slightly haunting."

# Read context from a file
content-factory run -n tech -t "Claude Code in 60s" -f notes.md

# Dry-run (mocks all paid APIs, exercises the graph)
content-factory run -n "fitness" --dry-run
```

### 4. Find the output

```
output/runs/<run_id>/
├── final.mp4            # 1080×1920, H.264 + AAC ← upload this
├── final.srt            # caption sidecar (manual upload backup)
├── thumbnail.png
├── voiceover.mp3        # char-aligned timing
├── script.json          # includes emotional_arc + per-scene emotional_beat + hero + cinematic_prompt
├── script_critique.json # structural (9-pt) + emotional (5-axis) scorecard
├── style_bible.json     # Visual Director's VisualIdentity (palette/lighting/motifs/refs)
├── alt_hooks.txt        # 3 alternative hooks for A/B reposting
├── seo.json             # YT title/desc/tags + IG caption/hashtags
├── fact_check.json
├── images/              # AI images (fal.ai for hero / Pollinations / DALL·E)
├── broll/               # stock video / photo (Pexels / Pixabay)
└── metadata.json        # one-stop upload payload
```

## 🎯 Viral format selector (`-F` / `--format`)

Each format wires a different LLM prompt blueprint, hook-style guidance,
narrative arc, CTA pattern, and visual direction.

| Key | When to use it |
|---|---|
| `hot_take` *(default)* | Contrarian opinion / debate-bait niches (tech, business, finance hot takes) |
| `pov` | First-person confession / diary scroll. Lifestyle, dating, mental health. |
| `tier_rank` | Countdown #5 → #1 with a controversial #1. Products, foods, movies. |
| `horror` | "This happened to me" / urban legend, whispered open, late-game twist. |
| `transformation` | Before → process → after big reveal. DIY, build-in-public, fitness. |

## 🖼️ Caption styling

Captions are rendered to ASS via libass (`.bin/ffmpeg`). Two styles in the
script header:

- `Default` — 140pt white Impact, 10pt black outline, 5pt drop shadow, pop-in scale
- `Pop` — 150pt **yellow**, stronger 35% scale pop. Triggered when any word in
  the cue was wrapped in `**double asterisks**` in the script.

The Script Writer prompt forces 1-2 emphasized keywords per scene; the karaoke
builder propagates that flag through to the ASS dialogue line.

## 🥁 Beat-sync + SFX

`tools/audio_beats.py` uses librosa to extract beat times from the chosen bg
music, then snaps each scene boundary to the nearest beat within ±0.30s.
Narration sync is preserved (the snap window is small).

`tools/sfx.py` picks one whoosh per cut (every 4th uses an impact for variety),
delays each via `adelay` to fire ~80ms before the cut, and `amix`es it into the
ducked voiceover bus.

Both are no-ops if their assets / dependencies are missing.

## 📁 Bundled assets

```
assets/
├── music/    # 4× Kevin MacLeod CC-BY 4.0 cinematic tracks + LICENSE.txt
└── sfx/      # 5× Mixkit royalty-free whooshes / impacts
.bin/
├── ffmpeg    # 8.1.1-tessus with libass (evermeet.cx)
└── ffprobe   # matching tessus build
```

> **Music attribution required when published:**
> *"Music by Kevin MacLeod (incompetech.com) — Licensed under CC-BY 4.0"*

## 🔑 All keys, ranked by necessity

| Key                          | Tier        | Free?                 | Used by                       |
|------------------------------|-------------|-----------------------|-------------------------------|
| (none — Copilot subscription) | `copilot`  | ✅ if you have Copilot | All LLM agents                 |
| `GEMINI_API_KEY`             | `free`      | ✅ AI Studio           | All LLM agents                 |
| `ANTHROPIC_API_KEY`          | `paid`      | $5 trial               | Script + Fact Checker          |
| `OPENAI_API_KEY`             | `paid`      | $5 trial               | Trend, SEO, Thumb, DALL·E 3    |
| `ELEVENLABS_API_KEY`         | `paid`      | 10k chars/mo free      | Voiceover (premium)            |
| `FAL_KEY`                    | hero scenes | $1 free credit         | Hero scene image gen (fal.ai)  |
| `TAVILY_API_KEY`             | shared      | ✅ 1k searches/mo free | Trend hunting + fact-check     |
| `PEXELS_API_KEY`             | shared      | ✅ unlimited free      | Stock video / photo            |
| `PIXABAY_API_KEY`            | shared      | ✅ unlimited free      | Stock fallback                 |
| `YOUTUBE_API_KEY`            | analytics   | ✅ 10k units/day free  | Post-upload analytics          |
| `IG_ACCESS_TOKEN` + `IG_USER_ID` | analytics | ✅ free Graph API     | Instagram analytics            |

Edge-TTS and Pollinations.ai need **no key**. The Copilot SDK uses your
existing `~/.copilot/` OAuth — no key either.

## 🧪 Analyze a published video

```bash
content-factory analyze --youtube-id dQw4w9WgXcQ
content-factory analyze --instagram-id 17841405822304914
```

## 🧠 Detailed architecture

### Repo layout

```
content-factory/                  # local clone dir (default: Content-Factory)
├── src/content_factory/
│   ├── main.py                # Typer CLI: run / analyze
│   ├── graph.py               # LangGraph wiring (nodes + edges)
│   ├── state.py               # Pydantic FactoryState + Script/CaptionCue/SEO/...
│   ├── config.py              # Settings + tier→provider routing
│   ├── formats.py             # 5 viral FormatSpec blueprints
│   ├── llm.py                 # get_llm("reasoning"|"fast") factory
│   ├── llm_copilot.py         # Copilot SDK → LangChain sync adapter
│   ├── agents/
│   │   ├── trend_hunter.py        ── auto-discover topic from niche
│   │   ├── topic_resolver.py      ── pin user-supplied topic + context
│   │   ├── script_writer.py       ── format-aware viral script (8–14 scenes)
│   │   ├── pattern_critic.py      ── 9-pt checklist + auto-rewrite
│   │   ├── hook_tester.py         ── 3 alt hooks → alt_hooks.txt
│   │   ├── fact_checker.py        ── Tavily web search per claim
│   │   ├── voiceover.py           ── TTS + per-word karaoke cues
│   │   ├── thumbnail.py           ── DALL·E 3 / Pollinations 1080×1920
│   │   ├── seo.py                 ── YT title/desc/tags + IG caption/#
│   │   ├── video_editor.py        ── orchestrates compose pipeline
│   │   └── analytics.py           ── YT Data API + IG Graph API
│   └── tools/
│       ├── ffmpeg_compose.py      ── master ffmpeg filter graph
│       ├── audio_beats.py         ── librosa beat detection + snap
│       ├── sfx.py                 ── SFX picker (whoosh + impact)
│       ├── images.py              ── DALL·E / Pollinations dispatch
│       ├── stock.py               ── Pexels + Pixabay
│       ├── tts_edge.py / tts_elevenlabs.py
│       └── search_tavily.py
├── assets/{music,sfx}/
└── .bin/{ffmpeg,ffprobe}      # libass-enabled static binaries
```

### Models in use (per role)

| Role | `copilot` tier | `free` tier | `paid` tier |
|---|---|---|---|
| **Script writer** (reasoning) | `claude-opus-4.7` | `gemini-1.5-pro` | `claude-opus-4-20250514` |
| **Pattern critic — structural** | (no LLM, pure Python) | — | — |
| **Pattern critic — emotional judge** (fast) | `gpt-5-mini` | `gemini-1.5-flash` | `gpt-5.5` |
| **Visual Director** (reasoning) | `claude-opus-4.7` | `gemini-1.5-pro` | `claude-opus-4-20250514` |
| **Fact checker** (reasoning) | `claude-opus-4.7` | `gemini-1.5-pro` | `claude-opus-4-20250514` |
| **Trend hunter** (fast) | `gpt-5-mini` (0× quota) | `gemini-1.5-flash` | `gpt-5.5` |
| **Hook tester** (fast) | `gpt-5-mini` | `gemini-1.5-flash` | `gpt-5.5` |
| **Topic resolver** (fast) | `gpt-5-mini` | `gemini-1.5-flash` | `gpt-5.5` |
| **SEO / Hashtag** (fast) | `gpt-5-mini` | `gemini-1.5-flash` | `gpt-5.5` |
| **Thumbnail prompt** (fast) | `gpt-5-mini` | `gemini-1.5-flash` | `gpt-5.5` |
| **TTS** | `edge-tts` (neural, free) | `edge-tts` | `eleven_multilingual_v2` |
| **Image gen — default** | Pollinations `flux-realism` | Pollinations `flux-realism` | DALL·E 3 (`hd`, `1024×1792`) |
| **Image gen — hero scenes** | fal.ai `flux-pro/v1.1-ultra` (if `FAL_KEY`) | fal.ai (if key) else default | fal.ai (if key) else DALL·E 3 |
| **Web search** | Tavily | Tavily | Tavily |
| **Stock fallback** | Pexels → Pixabay | Pexels → Pixabay | Pexels → Pixabay |

Override any single role independently via `LLM_REASONING_PROVIDER`,
`LLM_FAST_PROVIDER`, `TTS_PROVIDER`, `IMAGE_PROVIDER`, or
`COPILOT_REASONING_MODEL` / `COPILOT_FAST_MODEL`.

### Per-agent contract (input → output)

| # | Agent | Reads from state | Writes to state | Persists to disk |
|---|---|---|---|---|
| 1a | `trend_hunter` | `niche` | `topic`, `trend_evidence[]` | `trend.json` |
| 1b | `topic_resolver` | `niche`, `topic`, `context` | normalized `topic` | `topic.json` |
| 2 | `script_writer` | `topic`, `format`, `context` | `script` (incl. `emotional_arc`, hero flags) | `script.json` |
| 3 | `pattern_critic` | `script` | `script_critique` (structural + emotional), mutates `script` if rewrite | `script_critique.json` |
| 4 | `hook_tester` | `script` | `alt_hooks[]` | `alt_hooks.txt` |
| 5 | `visual_director` | `script`, `format`, `topic` | `visual_identity`, mutates `script.scenes[*].cinematic_prompt` | `style_bible.json`, updated `script.json` |
| 6 | `fact_checker` | `script.claims[]` | `fact_check_report` | `fact_check.json` |
| 7 | `voiceover` | `script` | `voiceover_path`, `caption_cues[]` | `voiceover.mp3`, `final.srt` |
| 8 | `thumbnail` | `script.title`, `topic` | `thumbnail_path` | `thumbnail.png` |
| 9 | `seo` | `script`, `topic`, `niche` | `seo` (SEO obj) | `seo.json` |
| 10 | `video_editor` | everything above (uses `cinematic_prompt` + `hero` for image routing) | `final_video_path` | `final.mp4`, `metadata.json` |

### `FactoryState` (Pydantic, the bus)

```python
class FactoryState(BaseModel):
    # Inputs
    niche: str
    topic: str | None
    context: str | None
    format: str = "hot_take"          # one of formats.FORMATS
    run_id: str
    run_dir: Path

    # Phase outputs
    trend_evidence: list[dict] = []
    script: Script | None
    script_critique: dict | None
    alt_hooks: list[str] = []
    fact_check_report: FactCheck | None
    voiceover_path: Path | None
    caption_cues: list[CaptionCue] = []
    thumbnail_path: Path | None
    seo: SEO | None
    final_video_path: Path | None
```

### LangGraph wiring (`graph.py`)

```
START
  │
  ├── (topic given?) ──► topic_resolver ──┐
  │                                       ├──► script_writer
  └── (no topic)    ──► trend_hunter ─────┘
                                          │
                              pattern_critic (structural + 5-axis emotional, rewrite if low)
                                          │
                                  hook_tester
                                          │
                              visual_director (style bible + per-scene cinematic prompts)
                                          │
                                  fact_checker
                                          │
                ┌──────────── fan-out ────┴────────────┐
                ▼                  ▼                   ▼
            voiceover          thumbnail              seo
                └──────────── fan-in ─────────────────┘
                                          │
                                   video_editor
                                          │
                                         END
```

The conditional entry edge (`START → topic_resolver | trend_hunter`) is
implemented via `graph.add_conditional_edges(START, _entry_router, …)`.

### Video composition pipeline (`tools/ffmpeg_compose.py`)

Single ffmpeg invocation, all in one filter graph:

```
                                 ┌── Ken Burns zoom 1.0→1.35 (per-scene direction)
images/scene_*.png ──► [scaled] ─┤
broll/clip_*.mp4   ──► [scaled] ─┴── concat (12 segments)
                                      │
                                      ├── eq (contrast +0.10, saturation +0.30, gamma 0.96)
                                      ├── vignette
                                      ├── drawtext (hook overlay, fade 0.0–2.2s)
                                      ├── ass=final.ass (libass karaoke)
                                      └── format=yuv420p          ── final video stream

voiceover.mp3 ──── [voice]
bg_music.mp3  ──── [bg ── sidechaincompress(threshold=0.05) ── bgducked]
                            │
sfx_cuts ── adelay(t-80ms) ─┤
                            └── amix(voice + bgducked + N×sfx) ── final audio stream
```

The hook overlay uses `drawtext` with `alpha='if(lt(t,0.3),t/0.3,if(lt(t,1.9),1,if(lt(t,2.2),(2.2-t)/0.3,0)))'`.

### Pattern Critic checklist

**Structural (9 points, pure Python — instant):**

1. Hook ≤ 8 words
2. Hook does not start with a banned phrase (`hey guys`, `today i`, `let me tell you`, …)
3. Hook ends with question mark, ellipsis, or stat
4. 8–14 scenes
5. Each scene ≤ 6 spoken words (≈1.5–3s)
6. At least one twist marker in scenes 5–9
7. CTA is comment-bait (`tell me`, `agree?`, `which side`, …) — not "subscribe"
8. ≥ 3 `**emphasized**` keywords across the script
9. Total VO length ≈ 22–55s

**Emotional (5 axes × 5 points, LLM judge — fast model):**

- **curiosity** — does the hook create a knowledge gap?
- **tension** — does pacing escalate?
- **cinematic** — does the language feel like a trailer, not a blog?
- **not_literal** — are visual prompts symbolic / atmospheric vs generic?
- **emotional_weight** — does it make you feel something *specific*?

Score < 7 (structural) **or** total < 18/25 (emotional) → single LLM rewrite
pass with both critique sets fed in. Combined score must improve to accept
the rewrite. Result is persisted to `script_critique.json`.

### Visual Director (Phase 3 taste layer)

One LLM call after the script is final, before image gen:

1. Generates a **`VisualIdentity`** style bible — palette (3–5 colors),
   lighting, weather, lens, film stock, camera style, motifs, mood, director
   references — derived from the topic, format, and emotional arc.
2. For each scene, rewrites the literal `visual_prompt` into a 40–60 word
   **cinematic, symbolic** `cinematic_prompt` anchored to the bible.

Principle: *show feeling, not subject*. "AI replacing workers" becomes
"vast empty corporate office at night, single chair under flickering
fluorescent, rain on glass, Blade Runner 2049 atmosphere, anamorphic 35mm,
palette: cold cyan / deep teal / ink black".

The video editor renders `cinematic_prompt` in preference to `visual_prompt`
when present. Output persisted to `style_bible.json`.

### Hero scene routing

The script writer flags exactly 3 scenes as `hero=true` — typically the
**hook**, the **twist**, and the **final payoff/CTA**. At image-gen time,
hero scenes are routed to `hero_image_provider()` — fal.ai Flux Pro Ultra
by default if `FAL_KEY` is set. All other scenes use the configured default
provider (Pollinations on free, DALL·E 3 on paid). ~$0.12/Reel for 3 hero
images on fal.ai.

### Caption pipeline (`agents/voiceover.py` → `ffmpeg_compose.py`)

1. TTS returns char-level timing (`(char, t_start, t_end)` triples).
2. `_build_word_cues()` splits on whitespace + `.!?,;:`, groups every 2 words.
3. Each cue: `{ text, start, end, emphasis: bool }` — `emphasis=True` if any
   word is in `Script.emphasized_words` (lowercased, `**` stripped).
4. ASS dialogue lines use `Pop` style for emphasis cues, `Default` otherwise,
   with `\fad(80,80)` + `\t(0,180,\fscx135\fscy135)` pop animation.
5. `final.srt` is written alongside as a manual-upload fallback.

### Provider failover

Every external call has a tier-aware fallback:

```
LLM:    requested provider ──fail──► Copilot ──fail──► Gemini ──fail──► raise
TTS:    ElevenLabs ──fail──► edge-tts ──fail──► silent track of correct length
Image:  fal.ai (hero) ──fail──► default ──fail──► Pollinations ──fail──► placeholder
Image:  DALL·E 3 ──fail──► Pollinations ──fail──► solid color placeholder
Search: Tavily ──fail──► empty evidence (fact_check marked "unverified")
Music:  random asset/music/*.mp3 ──missing──► no bg music
SFX:    assets/sfx/* ──missing──► skip layer (still composes)
Beats:  librosa.beat_track ──fail──► keep original boundaries
```

This is why `--dry-run` and offline runs never crash.

## 🏗️ Architecture decisions

- **LangGraph** orchestrates agents. Conditional entry routes to either
  `topic_resolver` (when `--topic` given) or `trend_hunter`.
- **Script → Critic → Hook Tester** chain runs *before* fact-checking so we
  don't waste search quota on a script that fails the viral checklist.
- **Fan-out at fact-check** — voiceover / thumbnail / SEO run in parallel,
  editor fans in.
- **Provider routing** lives in `config.Settings.llm_provider() /
  tts_provider() / image_provider()`. Agents call `get_llm("reasoning"|"fast")`
  — they never know which provider answered.
- **Copilot adapter** (`llm_copilot.py`) bridges the SDK's async interface to
  LangChain's sync `invoke()` via a singleton background event loop.
- **Graceful fallback** at every external call: dry-run, missing key, network
  failure → placeholder asset, never a hard crash.
- **Project-local binaries first** — `_ffmpeg_bin()` and `_ffprobe_bin()` check
  `.bin/` before `PATH`, so libass + caption burn-in always works.

## 🛠️ Make targets

```bash
make install   # create venv, install deps
make bootstrap # download static ffmpeg+ffprobe into .bin/ (only if not on PATH)
make dry       NICHE="..."   # mocked end-to-end (no internet, no spend)
make run       NICHE="..."   # real run on configured TIER
make test      # pytest suite (smoke + Copilot live integration)
```

## 🗺️ Roadmap

**Shipped**
- ✅ V1: 8-agent pipeline, 3 tiers, fact-check, fan-out, analytics
- ✅ V1.5 engagement pass: libass captions, color grade, Ken Burns, hook overlay, music
- ✅ V2 Tier A: format selector, pattern critic, hook tester, karaoke captions, beat-sync, SFX
- ✅ **V3 Taste Layer**: emotional arc planning, hero scenes, Visual Director (style bible + cinematic per-scene prompts), 5-axis emotional critic, fal.ai Flux Pro hero routing, format-tuned scene density

**Planned (Tier B — paid unlocks)**
- ⏳ Kling 3.0 video clips via fal.ai (~$5 / video) — replace stills with real motion on hero scenes
- ⏳ ElevenLabs v3 voice with emotion tags + word-level timestamps
- ⏳ Apify IG / TikTok Creative Center scrape for real trend data
- ⏳ `--trending-audio` flag override

**Planned (Tier C — format-aware composition)**
- ⏳ Format-specific transitions (tier-rank swipe, horror jump-cut + grain, transformation split-screen)

## License
MIT
