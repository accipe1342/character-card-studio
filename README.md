# Character Card Studio

[![CI](https://github.com/accipe1342/character-card-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/accipe1342/character-card-studio/actions/workflows/ci.yml)
![version](https://img.shields.io/badge/version-2.9.4-informational)
![license](https://img.shields.io/badge/license-MIT-green)

A Signal UI–themed app for making SillyTavern character cards and lorebooks with AI: from Fandom wiki pages, from fan fiction and other long text, or from your own roleplay chats.

![Character Card Studio: the CHARACTER studio with SCRIBE-01 docked at the bottom](preview.png)

| LORE studio | Menus | Dark mode, SCRIBE-01 floating |
|---|---|---|
| ![LORE studio](docs/screenshots/lore.png) | ![Export menu](docs/screenshots/menus.png) | ![Dark mode with the SCRIBE-01 window](docs/screenshots/dark-scribe.png) |

---

## Quick Start

Two ways in: the portable build, which needs nothing installed, or from source.

### Portable - Windows, nothing to install

Download `CharacterCardStudio-<version>-portable-win64.zip` from the
[latest release](https://github.com/accipe1342/character-card-studio/releases/latest), unzip it anywhere, and
double-click **Start Character Card Studio.bat**. The app opens in your browser.

No Python, no Node, no installer, no admin rights. Everything stays inside the folder - the database in `data\`
and your keys in `.env` beside the launcher - so moving the folder moves everything and deleting it leaves
nothing behind. Read `READ ME FIRST.txt` in the zip first if you plan to run it on a work or shared computer.

Then carry on from [Connect a model](#3-connect-a-model).

### From source

**You need:** [Python 3.10+](https://www.python.org/downloads/) and [Node.js 18+](https://nodejs.org/) (the LTS
version), plus one way to run a model: a [NanoGPT](https://nano-gpt.com) or [OpenRouter](https://openrouter.ai) API
key, or a local server such as LM Studio, Ollama or KoboldCPP (no key needed). SillyTavern is optional.

> **Windows:** when you install Python, tick **"Add Python to PATH"** on the first screen.

### 1. Get the code

```bash
git clone https://github.com/accipe1342/character-card-studio.git
cd character-card-studio
```

No git? Click the green **Code** button on GitHub, choose **Download ZIP**, and unzip it anywhere.

### 2. Run the setup (first time only)

| Windows | Mac / Linux |
|---|---|
| Double-click `setup.bat` | `chmod +x setup.sh start.sh` then `./setup.sh` |

The setup checks Python and Node.js, creates a virtual environment in `.venv`, installs everything, and creates your
`.env` file. If Python or Node.js is missing it prints the download link and stops: install it and run the setup again.

### 3. Connect a model

Pick one:

- **In the app (easiest):** skip this step, start the app, and enter your key in **CONFIG → API Keys**.
- **In `.env`:** open it in any text editor and fill in one provider:

```env
NANOGPT_API_KEY=your_key_here                      # NanoGPT
OPENROUTER_API_KEY=your_key_here                   # or OpenRouter
LOCAL_OPENAI_BASE_URL=http://localhost:1234/v1     # or a local server (LM Studio's default address)
```

To send cards straight to SillyTavern, set its address in **CONFIG → SillyTavern** (or `ST_URL` in `.env`).

### 4. Start the app

| Windows | Mac / Linux |
|---|---|
| Double-click `start.bat` | `./start.sh` |

The app opens in its own window as soon as the backend is ready — no tabs, no address bar, and its own taskbar
icon you can pin. It uses Edge or Chrome if either is installed, and a normal browser tab otherwise. To always use a
tab, set `OPEN_AS=tab` in `.env`.

The black command window that `start.bat` / `start.sh` opened is the app itself: keep it open while you work, and
close it to stop the app. Closing the app window alone leaves it running. If nothing opens by itself, go to
`http://localhost:5173`.

### 5. Make your first card

1. In **CHARACTER**, paste a Fandom wiki page URL and press **Scrape**, then **Generate Card**. To start from nothing, use **NEW ▾ → New Card**; to bring in a card you already have, use
   **NEW ▾ → Import card** (PNG, JSON or CHARX).
2. Edit the fields in the Natural or Structured view and press **Save**.
3. Press **EXPORT AS .CARD.PNG** for a file SillyTavern can import, or **SEND TO SILLYTAVERN** to add it directly.

Stuck? Press **Ctrl+/** to open SCRIBE-01 and ask in plain words.

### Updating

Run `git pull` in the project folder, or download the new ZIP and copy your `data` folder and `.env` file into it.
Then start the app as usual: `start.bat` / `start.sh` installs any new requirements by itself. Your cards, lorebooks
and stories live in `data/` and are kept.

### Troubleshooting

| Problem | Fix |
|---|---|
| `start.bat` does nothing, or the window flashes and closes | Delete the `.venv` folder and run `setup.bat` again - usually a virtual environment built under an older folder name |
| "Python not found" on Windows | Reinstall Python with **Add Python to PATH** ticked, then run `setup.bat` again |
| "Permission denied" on Mac / Linux | Run `chmod +x setup.sh start.sh` |
| The browser didn't open | Go to `http://localhost:5173` yourself |
| Generation fails straight away | Check the key or local server address in **CONFIG → API Keys** |

---

## Features

### Character Studio
- Scrape any Fandom wiki page and generate a full SillyTavern V2 character card
- **NEW ▾** — a blank card to fill in yourself, or **Import card**: a card PNG, JSON (V1 / V2 / V3) or CHARX from any app, with its portrait and lorebook
- **Batch Generate** — paste up to 10 URLs and generate all cards in one job
- Natural & Structured views — edit description, personality, scenario, first message, and 22 structured profile fields
- Structured profile includes: age, sex, gender, ethnicity, race, pronouns, sexual attraction, appearance, clothing, accessories, backstory, speech patterns, personality traits, likes, dislikes, loves, hates, kinks, relationship status, height, weight
- Field regeneration with custom prompt support and live timer
- Alternate greetings with per-entry AI regeneration
- Generation options: story point, who {{user}} is, size, prose or PList style, first message point of view / tense / length, in-depth mode; static AUDIT; per-field undo
- Generated text is cleaned up before saving (quotes, ellipses, stray HTML, spacing, a "Name:" in front of a greeting)
- PNG export with embedded V2 (`chara`) and V3 (`ccv3`) metadata; V2 and V3 JSON; CHARX (V3 zip with the portrait); attach a LORE project as the card's lorebook
- Portraits are saved with the card and come back when you reopen it; the Library shows thumbnails
- Send to SillyTavern: the card (with its portrait and lorebook) goes straight into a running SillyTavern; sending again replaces it
- Interview: ask the character questions to hear how it plays, then check the answers against its notes
- "With strangers / with people close to them" profile layers; AUDIT also checks wording habits and stock phrases
- Cheatsheet bar — click to insert SillyTavern variables into any field
- Library with save, load, search, rename, duplicate, and delete

### Lore Studio
- Single page or batch multi-URL lorebook generation (up to 20 URLs)
- Valid/reason validation — bad pages are skipped with a logged reason instead of generating garbage entries
- Named projects to organise separate lorebooks
- Every SillyTavern World Info setting per entry: scan depth, order, position/depth/role, sticky, cooldown, delay, probability, secondary keys and logic, inclusion groups, character filter, vectorized, constant
- Test Activation (which entries fire for a chat and why, with the token budget), Links (recursion map), budget meter
- Trash with restore, keyboard review (J/K/X/U, Ctrl+S), Clean Keywords, move entries between projects
- Manual entry creation and AI generation from custom text
- SillyTavern World Info JSON export and DeepLore (.zip) export, or send the lorebook straight to SillyTavern
- Size hints, stock-phrase hints and ✂ Trim (shorter version shown next to the original before anything changes)
- Story bible (Markdown / printable page), Data Bank pack, and a SillyTavern Quick Reply set

### Text Studio (fan fiction → lorebook)
- Load a fic by paste, file (.txt .md .html .epub), URL (AO3 full works, chapter-by-chapter "follow next", wiki pages) or a SillyTavern chat (.jsonl); + ADD TEXT appends new chapters later
- Deep extraction in parallel: characters, places, factions, items, abilities, concepts and plot events, with tiers (main / supporting / one-off), fic-only flags, relationships and age flags
- Review with autosave, keyboard shortcuts, duplicate/junk detection, merge, trash and undo
- Story So Far with a starting point ("roleplay starts after chapter N"), an AI archive recap and a timeline; place it before the card or at depth 4
- Lore as of the starting point: entries and cards only know what the story says up to there (BY CHAPTER shows it per chapter)
- MENTIONS (every line naming an entry), INTERVIEW for characters, a relationship map, pictures for characters
- Secrets: facts only some characters know, sent as entries SillyTavern only shows to those characters
- Send to LORE (re-sending updates the same project and keeps your LORE edits; a preview shows every change first), with an always-on Cast Roster and Relationships entry, and "Often here" lines on places
- Make a card for one character, for the whole main cast (plus a group card), or a World Narrator card
- Critic: brutally honest critique, chapter sweep, score history and passage rewrites, plus an instant prose scan (stock phrases, overused words, filler, adverbs, dialogue tags, and habits such as "not X, but Y", narrating what doesn't happen, echoed lines and em-dash overuse)
- Story bible, Data Bank pack and Quick Reply set, as in LORE

### Helper (SCRIBE-01)
- A console along the bottom of CHARACTER, LORE and TEXT: press Ctrl+/ or click the SCRIBE-01 bar. Resize it from its top edge, HIDE it, or FLOAT it as a window you can drag
- Ask in plain words: it writes or edits cards, builds lorebooks and their entries, reads your TEXT stories, and explains SillyTavern settings
- Knows what is open: "tighten this description" or "make a lorebook for this card's world" works on the open card or entry
- Every change is saved at once and listed on the right with OPEN, KEEP and UNDO (plus KEEP ALL / UNDO ALL); UNDO refuses if you edited the item since, so your work is never overwritten
- Unsaved edits in the studio are saved before the helper reads, and the studio reloads what it changed
- Keyword glossary like a lorebook: `backend/config/helper_glossary.json` (edit freely)
- Chats are kept; pick earlier ones from the panel
- A personality of her own (a patient instructor over a composed, self-aware support unit) that you can simply chat with; edit it in `backend/config/helper_persona.txt`
- **⇩ CARD** downloads SCRIBE-01 as a SillyTavern card, with her glossary as its lorebook
- She can run on her own model: set it in **CONFIG → Model presets → SCRIBE-01**, and leave it blank to use whatever the studio you are in is using. Fill in the provider too, or she takes the studio's
- **For a more detailed card, raise Rounds Per Message — not Reply Length Limit.** She builds a card over several rounds, each with its own room, and she tells you when she runs out ("step limit reached"). Reply Length Limit is the room for one reply: raising it gives her space to write the card into the chat instead of saving it, and then nothing lands in the changes list at all

### Config
- Model presets per task (CHARACTER, LORE, TEXT, Critic and SCRIBE-01 can each use a different model), database backups and restore, model usage, project bundles (.zip export / import, with pictures)
- SillyTavern connection for the Send buttons: address, optional basic-auth login, Test connection
- **Generation Parameters** — Temperature (0.0–1.0, creativity vs precision), Max Tokens, Deep Extraction Max Tokens for TEXT studio entity passes, and **Requests at Once**: how many model calls the whole app may have in flight, counted across every job rather than per job. A call over the limit waits its turn instead of failing
- **SCRIBE-01** — Rounds Per Message (how many tool-calling rounds she gets for one message; this is the dial for a more thorough card), Seconds Per Attempt, and Reply Length Limit (room for *one* of her replies — see the note under Helper below)
- Settings save themselves a moment after you change them; the panel shows SAVED
- **Model usage** lists calls and tokens per model with a **What for** column, so SCRIBE-01's rounds can be told apart from the studios' even when they share a model
- Custom system prompt templates per generation type
- API key management in-app for all three providers
- Model picker with live fetch from NanoGPT or OpenRouter (shows context window and price per token)

### Scraper
- Supports 50+ section heading aliases across action games, JRPGs, fighting games, and general wikis
- URL fragment stripping (`Character_Name#Variant` → `Character_Name`)
- Fandom tab panel extraction (Personality, Appearance tabs on character pages)
- JSON-LD image fallback for wikis without standard infobox images
- Date-pattern section routing (`Harbor City (1998)` → history)
- Birth year → age calculation (`c. 1974` → `~52 (b. c. 1974)`)
- Wiki hedging cleanup (`"Unknown or Chinese"` → `"Chinese"`)

### UI
- Design system written up in [docs/DESIGN.md](docs/DESIGN.md) (tokens, type, components, a drop-in stylesheet) for reuse in other projects
- Signal UI design: staff-line borders, large thin studio titles, panels with dark header strips, menus for less-used actions (NEW / TOOLS / EXPORT, GENERATE in LORE), a key-hint footer; light and dark mode
- Import cards: NEW ▾ > Import card in CHARACTER takes a card PNG, JSON (V1/V2/V3) or CHARX, with its lorebook
- EN / 日本語 / 中文 interface
- Ctrl+K search across everything
- Live elapsed timer on all jobs and field regeneration
- Animated progress bar, typing effect, glitch label, save flash

---

## Configuration

Copy `_env.example` to `.env` and add your API keys:

```env
# NanoGPT
NANOGPT_API_KEY=your_key_here
NANOGPT_MODEL=deepseek/deepseek-v4.1-flash

# OpenRouter
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openai/gpt-4o-mini

# Local / OpenAI-compatible (LM Studio, Ollama, KoboldCPP, etc.)
LOCAL_OPENAI_BASE_URL=http://localhost:1234/v1
LOCAL_MODEL=local-model
LOCAL_API_KEY=local
```

Or manage everything in **Config → API Keys** inside the app.

Your data lives in `data/fandom_chars.db`; automatic backups go to `data/backups/` (Config → Backups).

---

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest backend/tests -q          # backend, with a throwaway database
python tests/e2e/run_all.py                # browser tests (see tests/e2e/README.md)
```

---

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3 · Flask · SQLite |
| Frontend | React 19 · Vite |
| AI | NanoGPT · OpenRouter · Local OpenAI-compatible |
| Scraping | BeautifulSoup4 · requests |

---

## Requirements

Running from source:

- Python 3.10+
- Node.js 18+

The portable build needs neither - it carries its own Python and a prebuilt frontend. Building the portable zip
yourself needs both, plus PowerShell: `powershell -ExecutionPolicy Bypass -File tools\build_portable.ps1`.

---

## Supported Providers

| Provider | Notes |
|---|---|
| [NanoGPT](https://nano-gpt.com) | Default — GLM, Qwen, and many others |
| [OpenRouter](https://openrouter.ai) | Claude, GPT-4o, Llama, Mistral, and more |
| Local | Any OpenAI-compatible server — LM Studio, Ollama, KoboldCPP |

---

## Uninstalling

Delete the project folder. Nothing is written to your system, registry, or AppData outside the folder itself. Python and Node.js can be uninstalled separately from your system's app manager if no longer needed.

---

## What's new

The **2.9.x** line has been about making the app honest about what it is doing:

- **Lorebook import** - a SillyTavern World Info `.json` becomes a LORE project with keys, order, position, depth and constant preserved
- **Portable Windows build** - a zip you unzip and run; no Python, no Node, no installer
- **Crawls follow the lore, not the trophy lists** - link scoring reads the page title, wiki redirects are followed, and accented titles scrape correctly
- **The model chip shows the model that will actually be used**, and follows the card you open
- **SCRIBE-01 says what she is doing** - which round she is on, when a request is being retried, and when an answer was cut off
- **Model usage says what each call was for**, so the helper's rounds can be told apart from the studios' on the same model
- **CONFIG settings save themselves**, and the request limit holds across the whole app rather than per job

See [docs/CHANGELOG.md](docs/CHANGELOG.md) for every change, and the overviews for
[v2.6](docs/UPDATE-v2.6.md) (SCRIBE-01, the new layout, card import),
[v2.5](docs/UPDATE-v2.5.md) and [v2.4](docs/UPDATE-v2.4.md).

---

## License

MIT — see [LICENSE](LICENSE).
