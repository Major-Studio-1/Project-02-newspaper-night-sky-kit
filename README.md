# Newspaper Night Sky: MCP server, figure kit and sky engine

Give your AI tool the Newspaper Night Sky archive (American newspapers 1770–1810, https://newspapers.icare.love/), so that it can hand you:

- **figures** the site draws, as SVG and PNG (transparent or on a page colour), sized for where they will go: a journal column, a page, a slide, a post, a poster;
- **data slices** without a figure, as CSV and JSON;
- **the night sky itself**, the site's Telescope: as a picture (PNG, transparent if asked), as a short film for slides, or live in their own web page with two lines of HTML;
- **the same, from their own data**: a guide lets their AI turn a collection (articles, posts, broadcasts, newspapers) into a Night Sky data pack, and the kit builds, checks and uses it ([GUIDE-FOR-AI.md](GUIDE-FOR-AI.md), [INSTALL.md](INSTALL.md));
- with each of them, a README that says what it shows, which tier of evidence it is, how much of the archive survives beside its counts, and its sources, plus a CREDIT.txt with the credit line and a citation.

It is for artists, data analysts, people writing papers and people making reports, so that nobody has to take screenshots and edit them.

Phases 1 (figures, slices, the format), 2 (the sky engine, [sky/README.md](sky/README.md)) and 3 (people's own data: [GUIDE-FOR-AI.md](GUIDE-FOR-AI.md), [INSTALL.md](INSTALL.md)). [FORMAT.md](FORMAT.md) describes the open data format.

## Pictures

- [A figure for one column of a journal](docs/pictures/story-spread-column.png): the Declaration of Independence, town by town and week by week, with every surviving issue.
- [A slide](docs/pictures/topic-share-slide.png): a topic's share of the words in three weightings, with the newspapers that survive under it.
- [The night sky in four arrangements](docs/pictures/sky-views.png), [two skies set in other people's pages](docs/pictures/sky-embedded.png), and [a sky made from someone's own spreadsheets](docs/pictures/sky-own-data.png).

## What it needs

- Python 3.10 or later, with **Pillow** and **numpy** (numpy only for transparent PNGs). No MCP package: the server speaks the protocol itself.
- A Night Sky data pack (format: [FORMAT.md](FORMAT.md)). Newspaper Night Sky's own pack (about 135 MB, 26 MB zipped) comes as the zip `newspapers-1770-1810-pack-v0.1.0.zip`, attached to [release v0.1.0](https://github.com/Major-Studio-1/Project-02-newspaper-night-sky-kit/releases/tag/v0.1.0): unzip it into `packs/` in the kit's folder. `tools/export_pack.py` shows how it was made from the project's data release; it runs only in the project's own repository.
- For the night sky: **Node.js 22** or later and **Edge or Chrome** (drawn headless, nothing installed); for films, **ffmpeg** too. Set `NIGHTSKY_NODE`, `NIGHTSKY_BROWSER` or `NIGHTSKY_FFMPEG` when they are not found.
- A TrueType font for PNGs: Segoe UI on Windows, the system font on a Mac, DejaVu Sans on Linux; or set `NIGHTSKY_FONT` (and `NIGHTSKY_FONT_BOLD`) to a `.ttf` file.

The first time a pack is opened, the kit indexes it into `.cache/` in the kit's folder (about 30 seconds and 190 MB for this archive); after that it opens at once.

## Connect it

**Claude Code**, for one session: `claude --mcp-config claude-config.example.json` (edit the paths first). To keep it: `claude mcp add nightsky -- python /path/to/the/kit/server.py`.

**Claude Desktop**: add the entry of [claude-config.example.json](claude-config.example.json) under `mcpServers` in `claude_desktop_config.json`, then restart Claude Desktop.

Environment variables: `NIGHTSKY_PACK` (another pack folder; or `--pack FOLDER`), `NIGHTSKY_DELIVERIES` (where deliveries are written; default `deliveries/` in the kit's folder).

## What it can do

| Tool | What it gives |
|---|---|
| `about_archive` | What the archive is, its two tiers, how much survives decade by decade, its rules, and the credit |
| `find_stories` | Stories by the site's search rule (commas separate alternatives; "quotes" keep a phrase), widest first, with their ids |
| `list_threads`, `list_topics` | The threads (an affair followed through several AI-reviewed stories) and the topics |
| `get_slice` | Data only: `story` (every printing: newspaper, town, date, page, scan links), `topic_share`, `coverage`, `thread` |
| `make_figure` | `story_spread`, `topic_share` or `thread_timeline`, as SVG and/or PNG |
| `make_sky_image` | The night sky as a PNG (transparent by default): place, topic or orbit; dark or light; any years |
| `make_sky_video` | A short MP4 of the sky with time passing, for slides that cannot run a page |
| `make_sky_bundle` | The live sky for a web page: a folder to upload, then `<night-sky src="sky.json">` |
| `get_guide` | The guide for an AI turning someone's own collection into a pack |
| `build_pack`, `check_pack` | Build a pack from a folder of tables (every derived column filled, every rule checked, in plain words with file and row); check a built pack |
| `use_pack` | Make every tool work on another pack (theirs), or `default` for this archive |

Ask in plain words, for example:

- "Make a figure of how the Declaration of Independence's printings spread by town and week, for one column of a journal, on a white page."
- "A 1920x1080 dark slide of the share of 'Battles and armies' across 1770–1810."
- "Just the data: every printing of the Declaration in 1776, and how many newspapers survive for those weeks."
- "A transparent picture of the night sky of 1776 by time of year, for my dark slides."
- "I want the sky of 1801 to 1810 on my own website."

## The figures

- **story_spread**: a story's printings, one row per town (nearest to the town of the first printing first), across the weeks from the first printing. Thin ticks mark every surviving issue of the town's newspapers, so a gap in the archive is never read as silence; a column gives how many of the town's surviving newspapers printed it. Towns whose newspapers survive in those weeks but printed nothing found are listed under a rule.
- **topic_share**: a topic's share of all words each year, counted three ways side by side: collection-weighted, equal-newspaper, and matched-newspaper (the same well-covered newspapers in two consecutive years). Under it, the newspapers that survive each year; the thin years are shaded.
- **thread_timeline**: a thread's AI-reviewed stories, numbered in the order they were first printed, by date and by the number of newspapers that printed each; faint behind them, every other story of those months in three or more newspapers, by tier; a numbered list below.

Each figure names its tier, its coverage, its sources and the credit in its own words, and carries the same facts in its metadata (SVG `<metadata>`, PNG text chunks).

**Themes.** `light` for white pages and print; `dark` for the site's night sky on `#050711`. A transparent PNG keeps the theme's ink: lay a light one on a light page and a dark one on a dark page. The colours of both themes were checked with the dataviz validator (see the notes).

**Sizes.** Named: `web` (960 CSS px, PNG at 2x), `slide` (1920x1080), `square` (1080x1080, drawn for a phone's width), `column` (3.5 in at 300 dpi), `page` (7 in at 300 dpi), `poster` (24 in at 150 dpi). Or any `width` and `height` in `px`, `in`, `cm` or `mm`, with `dpi` or `scale`. Leave out the height and the figure takes the height its content needs. Type, dots, lines and gaps follow one unit, `r = clamp(10, min(5 + 0.009 w, 6 + 0.016 h), 28)` CSS pixels, the way the site's own type follows the window; on a fixed canvas with room to spare the type grows, and on a crowded one it shrinks until the words fit.

## Deliveries

Each delivery is a folder under the deliveries folder, for example `2026-12-07_story_spread_declaration-of-independence_light/`:

```
story-spread_declaration-of-independence_light.svg
story-spread_declaration-of-independence_light.png
story-spread_declaration-of-independence_light_data.csv    the rows the figure draws
story-spread_declaration-of-independence_light_data.json   the same rows with the README's facts
story-spread_declaration-of-independence_light_surviving_issues.csv   every surviving issue of those weeks, and whether it printed the story
embed.html                                                 a <figure> to paste into a web page or an HTML deck: the image, its text alternative, the caption with the credit
README.md                                                  what it shows, how to read it, evidence, coverage, columns, sources, a caption, credit
CREDIT.txt                                                 the credit line, the terms, a citation, the sources
```

The server reads the pack and never changes it, and it writes nothing outside the deliveries folder. It runs on your computer and needs no network.

## Your own data

A collection of publications becomes a pack: a folder with `nightsky.json` (its name, credit and words) and a few CSV tables (sources, places, the issues that survive, stories, items, and the two tiers). `GUIDE-FOR-AI.md` is written for the AI that helps a person do it: what to ask them, the tables, a small example, the rules. Then `build_pack` (or `python -m nightsky build FOLDER`) fills every column that can be worked out, checks everything and writes the pack; `use_pack` switches the tools to it. The sky, its pictures, films and web bundle, the story figure and the slices all work on it, in the pack's own words (outlets and articles, stations and broadcasts). The Topic view and the topic and thread charts need topics and threads, which most collections do not have. A sky or figure drawn from someone's data carries their credit and says it was made with the Newspaper Night Sky engine or kit. `INSTALL.md` says how to install the kit and put the sky on a website.

## Colours

One meaning per colour, in both themes. Dark is the site's own palette on `#050711`. Light is for white pages and print, and was checked with a dataviz colour validator on `#ffffff` (7 December 2026), all pairs:

| Marks | Dark | Light | Light-theme check |
|---|---|---|---|
| AI-reviewed, matched | `#ffe9c2`, `#aab6cf` | `#b06a12`, `#6b7894` | colour-blind ΔE 16.1, normal 17.2, contrast 3:1 or more; the grey is grey on purpose |
| Three weightings of a topic's share | `#3987e5`, `#d95926`, `#199e70` | `#2f6fd0`, `#c4501f`, `#13845c` | every check passes (worst colour-blind ΔE 8.9) |
| Three regions on the sky | `#9085e9`, `#199e70`, `#d95926` | `#6a5fd6`, `#13845c`, `#c4501f` | every check passes (worst colour-blind ΔE 8.9) |

Words are drawn only in the inks, never in a data colour.

## What was tested

On one Windows 11 laptop, in December 2026, with Python 3.12, Node.js 24 and headless Microsoft Edge:

- **The MCP server**, through a small stdio client (`tools/mcp_client.py`): every one of the 13 tools, in single calls and in one session. The real Claude Code command line connected to it and listed its tools; a whole conversation there was not run.
- **AI users**: Claude (Sonnet) subagents, given only the tools, asked for a figure as a paper writer, a slide as a report maker and data alone as an analyst; each found the right tools and passed on the tier, the coverage and the credit. Another, given only `GUIDE-FOR-AI.md`, turned a researcher's own spreadsheets into a pack at the first try and made its sky and web bundle.
- **The sky**: the sky file made from this archive's pack equals the site's own star data, all 16 columns of all 48,406 stars, and a picture of a view matches the site's Telescope. Two skies were embedded in one page, a bundle's page was opened as uploaded, pictures came out transparent, and a 4-second film was made.
- **Every delivery** was read by a script: each file names its tier, the coverage, the sources and the credit.

Not tested: Claude Desktop; macOS and Linux; phones, touch, Safari and Firefox; screen readers; a real person's own data and questions; printing; opening the SVGs in Illustrator, Inkscape or Word; films longer than a few seconds; packs larger than this archive's.

## Credit

Every delivery carries the credit by default: in the figure, in its metadata, in README.md and in CREDIT.txt. The words are in [credit.json](credit.json):

> Newspaper Night Sky · newspapers.icare.love · Haolong · CC BY 4.0

The data, slices and figures are under CC BY 4.0 ([LICENSE-DATA.md](LICENSE-DATA.md)): free to use for anything, with credit when you publish. The code is under the MIT License ([LICENSE](LICENSE)).

The archive is built on the Library of Congress's *Chronicling America* and the Smithsonian's Revolution Crossroads dataset on Hugging Face (`RevolutionCrossroads/loc_chronicling_america_1770-1810`, CC0-1.0, doi:10.57967/hf/6526); both are named on every delivery.

## The rules it keeps

- Two tiers of evidence, named apart everywhere: **AI-reviewed against the page scans** and **matched by algorithm, not reviewed**.
- Observed facts only: who printed what, when and where; never who copied whom.
- Coverage beside every count; 1784–1786 are thin years, a gap in the archive, not silence.
- A topic's share of the text is not the public's attention, and it is measured on machine transcriptions nobody reviewed.

## Files

```
server.py                 the MCP server (stdio)
sky/                      the sky engine: nightsky-sky.js, lib/three.module.js, render.html, render.mjs (sky/README.md)
nightsky/skyfile.py       a pack's sky file, for the engine
nightsky/sky.py           the sky as a picture, a film or a bundle for a web page
nightsky/schema.py        the format as code: tables, columns, what must hold
nightsky/build.py         build a pack from someone's tables, check any pack
nightsky/__main__.py      the command line: python -m nightsky build|check|sky|image|video|skyfile
GUIDE-FOR-AI.md           for an AI preparing someone's own data
INSTALL.md                installing the kit on one's own computer
nightsky/pack.py          opens a pack, indexes it, searches it
nightsky/measures.py      coverage, a story's spread, a topic's share, a thread
nightsky/figures.py       the three figures
nightsky/draw.py          one drawing, written as SVG or painted as PNG
nightsky/style.py         themes, sizes, fonts
nightsky/deliver.py       deliveries: files, README, CREDIT, metadata
tools/export_pack.py      makes this archive's pack
FORMAT.md                 the open data format
credit.json               the credit every delivery carries
```
