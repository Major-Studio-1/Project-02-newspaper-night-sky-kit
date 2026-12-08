"""Newspaper Night Sky MCP server (phase 1): data slices and figures for people's AI tools.

A local MCP server over stdio (JSON-RPC 2.0, one message a line), written on the standard library and Pillow, with no
MCP package to install. It reads a Night Sky data pack and never changes it; it writes deliveries only under its
deliveries folder (NIGHTSKY_DELIVERIES, else deliveries/ in the kit's folder).

    python server.py [--pack FOLDER]

Connect it to Claude Code with a config file such as claude-config.example.json (claude --mcp-config ...), or add the
same entry to Claude Desktop's configuration."""
import base64, io, json, os, sys, traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nightsky import DEFAULT_PACK, HOME, __version__   # noqa: E402

PROTOCOLS = ['2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05']
PACK_DIR = Path(sys.argv[sys.argv.index('--pack') + 1]) if '--pack' in sys.argv else Path(os.environ.get('NIGHTSKY_PACK') or DEFAULT_PACK)

INSTRUCTIONS = """Newspaper Night Sky: American newspapers 1770-1810 (newspapers.icare.love), as data slices and figures.
Rules every answer keeps:
- Two tiers of evidence, always named apart: "AI-reviewed against the page scans" and "matched by algorithm, not reviewed".
- Observed facts only: newspaper X printed this on date Y. Never say who copied whom.
- Give coverage beside every count: how many newspapers and pages survive. 1784-1786 are thin years: a gap in the archive, not silence.
- A topic's share of the text is not the public's attention; it is measured on unreviewed machine transcriptions.
- Every delivery carries the credit line and a CREDIT.txt; pass them on to the user, and tell them to credit when they publish.
- While the credit shows [CREDIT NAME] or [LICENCE], the project has not chosen them yet: say so plainly and never invent them.
Start with find_stories, list_threads or list_topics; then get_slice (data only) or make_figure (SVG/PNG). The night sky itself: make_sky_image
(a PNG, transparent by default) or make_sky_bundle (the live sky for a web page, two lines of HTML). Use theme "light" for white
pages and print, "dark" for the site's night-sky look; background "transparent" by default."""


def tool_list():
    years = {'type': 'string', 'description': 'A year or a range, such as "1776" or "1790-1800". Default: all years (1770-1810).'}
    size_props = {
        'size': {'type': 'string', 'enum': ['web', 'slide', 'square', 'column', 'page', 'poster'],
                 'description': 'A named size: web (960 px wide, PNG at 2x), slide (1920x1080), square (1080x1080 post, drawn for a phone), column '
                                '(3.5 in at 300 dpi, one column of a paper), page (7 in at 300 dpi), poster (24 in at 150 dpi). Ignored when width is given.'},
        'width': {'type': 'number', 'description': 'Width in the unit (custom size). Type, marks and lines are scaled to the canvas.'},
        'height': {'type': 'number', 'description': 'Height in the unit. Leave it out to let the figure take the height its content needs.'},
        'unit': {'type': 'string', 'enum': ['px', 'in', 'cm', 'mm'], 'description': 'Unit of width and height (default px).'},
        'dpi': {'type': 'number', 'description': 'For in, cm or mm: PNG resolution (default 300).'},
        'scale': {'type': 'number', 'description': 'For px: PNG pixels per CSS pixel (default 1; 2 for sharp on high-density screens).'},
    }
    sky_props = {
        'view': {'type': 'string', 'enum': ['place', 'topic', 'orbit'], 'description': 'place (default): a map, each star near the town that first printed it; '
                 'topic: a ring of topics; orbit: a ring of the year, each star at its day of the year.'},
        'years': {'type': 'string', 'description': 'A year or a range, "1776" or "1771-1780", or "all" (default).'},
        'theme': {'type': 'string', 'enum': ['dark', 'light'], 'description': 'dark (default): the site\'s night sky; light: dark stars for a white page.'},
        'evidence': {'type': 'string', 'enum': ['all', 'reviewed'], 'description': 'all (default): both tiers; reviewed: only stories AI-reviewed against the page scans.'},
        'colour': {'type': 'string', 'enum': ['tier', 'region'], 'description': 'tier (default): warm AI-reviewed, grey matched; region: where first printed.'},
        'min_newspapers': {'type': 'integer', 'minimum': 1, 'description': 'Only stories printed by at least this many sources (default: display.min in the pack; else 3 for a collection over 20,000 stories, as the site shows this archive, and 1 below that).'},
        'angle': {'type': 'string', 'enum': ['front', 'side'], 'description': 'front (default) or side: the time tunnel seen a little from the side.'}}
    ro = {'readOnlyHint': True, 'openWorldHint': False}
    wr = {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False}
    return [
        {'name': 'about_archive', 'title': 'About the archive',
         'description': 'What the archive is, its two tiers of evidence, how much survives, its rules, the figure and slice kinds, and how to credit it. Read it first.',
         'inputSchema': {'type': 'object', 'properties': {}}, 'annotations': ro},
        {'name': 'find_stories', 'title': 'Find stories',
         'description': 'Search the stories (each a star of the site\'s sky) by the site\'s rule: commas separate alternatives, the words of one alternative must '
                        'all appear, each at the start of a word, and "quotes" keep a phrase. Searches titles and opening words. Returns story ids for '
                        'get_slice and make_figure, widest first.',
         'inputSchema': {'type': 'object', 'required': ['query'], 'properties': {
             'query': {'type': 'string', 'description': 'Words to find, e.g. "declaration of independence" or "yellow fever, malignant fever".'},
             'years': years,
             'tier': {'type': 'string', 'enum': ['reviewed', 'matched', 'any'], 'description': 'reviewed = AI-reviewed against the page scans; matched = matched by algorithm, not reviewed.'},
             'min_newspapers': {'type': 'integer', 'minimum': 2, 'description': 'Only stories printed by at least this many newspapers (default 2).'},
             'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'description': 'How many to list (default 15).'},
             'save': {'type': 'boolean', 'description': 'Also write the list as a data slice (CSV, JSON, README, CREDIT).'}}}, 'annotations': ro},
        {'name': 'list_threads', 'title': 'List threads',
         'description': 'The threads: each follows one affair through several AI-reviewed stories in the order the papers printed them.',
         'inputSchema': {'type': 'object', 'properties': {}}, 'annotations': ro},
        {'name': 'list_topics', 'title': 'List topics',
         'description': 'The topics of the frozen 24-topic model, by the site\'s names (23 shown; one is shown inside another).',
         'inputSchema': {'type': 'object', 'properties': {}}, 'annotations': ro},
        {'name': 'get_slice', 'title': 'Get a data slice',
         'description': 'A data slice without a figure: rows as CSV and JSON, with a README (what it shows, the tier, the coverage, the sources) and '
                        'CREDIT.txt. Kinds: story (every printing of a story: newspaper, town, date, page, scan links), topic_share (a topic\'s share of '
                        'the words each year in three weightings, with coverage), coverage (newspapers, issues and pages surviving each year, stories by '
                        'tier), thread (a thread\'s stories in order). The result shows the first rows; the files hold all.',
         'inputSchema': {'type': 'object', 'required': ['kind'], 'properties': {
             'kind': {'type': 'string', 'enum': ['story', 'topic_share', 'coverage', 'thread']},
             'subject': {'type': 'string', 'description': 'story: a story id from find_stories; topic_share: a topic id or name; thread: a thread id. Not used for coverage.'},
             'years': years}}, 'annotations': wr},
        {'name': 'make_figure', 'title': 'Make a figure',
         'description': 'Draw one of the site\'s charts as SVG and/or PNG, with its data slice, a caption, an embed.html for a web page, README and CREDIT.txt. The figure itself names the tier, the '
                        'coverage, the sources and the credit. Kinds: story_spread (a story\'s printings by town and week, with each town\'s surviving '
                        'issues), topic_share (a topic\'s share of the words each year in three weightings, with newspapers surviving under it), '
                        'thread_timeline (a thread\'s stories by first printing and number of newspapers, among the other stories of those months).',
         'inputSchema': {'type': 'object', 'required': ['kind', 'subject'], 'properties': {
             'kind': {'type': 'string', 'enum': ['story_spread', 'topic_share', 'thread_timeline']},
             'subject': {'type': 'string', 'description': 'story_spread: a story id; topic_share: a topic id or name; thread_timeline: a thread id.'},
             'theme': {'type': 'string', 'enum': ['light', 'dark'], 'description': 'light: for white pages and print (default); dark: the site\'s night sky.'},
             'background': {'type': 'string', 'description': 'transparent (default), white, dark (#050711), black, or #rrggbb.'},
             'formats': {'type': 'array', 'items': {'type': 'string', 'enum': ['svg', 'png']}, 'description': 'Default both.'},
             'years': years, **size_props,
             'words': {'type': 'string', 'enum': ['full', 'short'], 'description': 'full (default): every note in the figure; short: the title, the legend, one line '
                       'of coverage and the credit (for slides and posts). The README and the caption always carry everything.'},
             'preview': {'type': 'boolean', 'description': 'Show a small picture of the figure in the result (default true).'}}}, 'annotations': wr},
        {'name': 'make_sky_image', 'title': 'Picture the night sky',
         'description': 'A picture (PNG, transparent by default) of the night sky the site\'s Telescope draws: every story a star, depth is time (the further away, '
                        'the earlier), arranged by place, topic or time of year. Drawn by the sky engine in a headless browser (Node.js and Edge or Chrome on this '
                        'computer; about 15 seconds). The picture carries the tiers\' key and the credit at its foot; README, caption, embed.html and CREDIT.txt come with it.',
         'inputSchema': {'type': 'object', 'properties': {**sky_props,
             'background': {'type': 'string', 'enum': ['transparent', 'solid'], 'description': 'transparent (default) or solid (the theme\'s own colour).'},
             'labels': {'type': 'boolean', 'description': 'Frames, years, towns, topic names and months (default true). The key and the credit are always drawn.'},
             **size_props, 'preview': {'type': 'boolean', 'description': 'Show a small picture in the result (default true).'}}}, 'annotations': wr},
        {'name': 'make_sky_video', 'title': 'Film the night sky',
         'description': "A short film (MP4, for slides that cannot run a live page): time passes over the given years, as in the site's Drift; stories arrive "
                        'at the front as they are first printed and recede into the past. Its last frame comes as a PNG too. About a minute for 4 seconds of film, three for 12.',
         'inputSchema': {'type': 'object', 'properties': {**sky_props,
             'lookback': {'type': 'number', 'description': 'How many years the sky looks back from each moment (default 1).'},
             'seconds': {'type': 'number', 'description': 'Length of the film, 2 to 60 seconds (default 12), at 30 frames a second.'}, **size_props}}, 'annotations': wr},
        {'name': 'make_sky_bundle', 'title': 'The live night sky for a web page',
         'description': 'A folder with the sky engine, the archive\'s sky data and a sample page, ready to upload to any website: then two lines of HTML put the '
                        'live, turnable sky on a page (<night-sky src="sky.json" view="orbit">). About 9 MB. Its README covers the attributes, an iframe, and slides.',
         'inputSchema': {'type': 'object', 'properties': {**sky_props,
             'background': {'type': 'string', 'enum': ['solid', 'transparent'], 'description': 'solid (default) or transparent, to let the page show through.'}}}, 'annotations': wr},
        {'name': 'get_guide', 'title': 'Guide: prepare your own data',
         'description': 'The guide for an AI helping a person turn their own collection (articles, posts, broadcasts, newspapers...) into a Night Sky data pack, '
                        'so that the same night sky, figures and slices can be made from it: the tables, the questions to ask the person, a worked example, '
                        'and the steps (build_pack, use_pack, make_sky_bundle). Read it before building a pack.',
         'inputSchema': {'type': 'object', 'properties': {}}, 'annotations': ro},
        {'name': 'build_pack', 'title': 'Build a pack from your tables',
         'description': 'Build a Night Sky data pack from a folder of CSV tables and a nightsky.json (see get_guide). Fills every column that can be worked out, '
                        'checks every rule of the format, and writes the pack under the deliveries folder; the folder given is only read. The result lists, in '
                        'plain words with file and row, anything to fix.',
         'inputSchema': {'type': 'object', 'required': ['folder'], 'properties': {
             'folder': {'type': 'string', 'description': 'The folder holding nightsky.json and the CSV tables (or a data/ folder of them).'},
             'coverage_from_items': {'type': 'boolean', 'description': 'Only when there is no record of what was collected: make the coverage from the items '
                                     'themselves (then a date with no item cannot be told from a date not collected, and every delivery says so).'}}}, 'annotations': wr},
        {'name': 'check_pack', 'title': 'Check a pack',
         'description': 'Check a built Night Sky data pack against every rule of the format: tables, columns, keys, coverage of every item, tiers, credit.',
         'inputSchema': {'type': 'object', 'required': ['folder'], 'properties': {'folder': {'type': 'string', 'description': 'The pack folder (with datapack.json).'}}},
         'annotations': ro},
        {'name': 'use_pack', 'title': 'Use a pack',
         'description': 'Make every other tool work on another pack: a pack the person built (build_pack gives its folder), or "default" for the Newspaper Night '
                        'Sky archive. Checks it first.',
         'inputSchema': {'type': 'object', 'required': ['folder'], 'properties': {'folder': {'type': 'string', 'description': 'A built pack folder, or "default".'}}},
         'annotations': ro},
    ]


# ---- the tools ----
_pack = None


def pack():
    global _pack
    if _pack is None:
        from nightsky.pack import open_pack
        _pack = open_pack(PACK_DIR)
    return _pack


def years_arg(v):
    if not v: return None
    v = str(v).replace('–', '-').strip()
    a, _, b = v.partition('-')
    return (int(a), int(b or a))


def text(s):
    return {'type': 'text', 'text': s}


def t_about(_):
    from nightsky import deliver, measures as M
    from nightsky.style import PRESETS
    p = pack(); ctx = deliver.context(p); c = p.ns['counts']
    cov = M.coverage_years(p)
    dec = {}
    for row in cov: dec.setdefault(row['year'] // 10 * 10, []).append(row)
    lines = [f'# {p.meta["title"]}', '', p.meta['description'], '',
             f'Pack `{p.meta["name"]}` {p.meta["version"]}, from data release v{ctx["release"]}. {c["sources"]} newspapers, {c["issues"]:,} issues, {c["pages"]:,} pages '
             f'({c["usable_pages"]:,} usable). {c["stories"]:,} stories, each drawn once: {c["stories_reviewed"]:,} AI-reviewed, {c["stories_matched"]:,} matched.', '',
             '## Two tiers of evidence (always name them apart)', '']
    for t in ctx['tiers'].values(): lines.append(f'- **{t["label"]}** (`{t["tier_id"]}`): {t["description"]}')
    lines += ['', '## How much survives', '', '| Decade | Newspapers a year | Pages |', '|---|---|---|']
    for d, rows in sorted(dec.items()):
        lines.append(f'| {d}s | {min(r["sources"] for r in rows)}-{max(r["sources"] for r in rows)} | {sum(r["pages"] for r in rows):,} |')
    lines += ['', f'Thin years: {", ".join(map(str, sorted(p.ns.get("thin_years", []))))}: a gap in the archive, not silence.', '',
              '## Rules', '', '- Observed facts only: who printed what, when and where; never who copied whom.',
              '- Coverage beside every count. A topic\'s share of the text is not attention; give its three weightings side by side.',
              '- Quote a matched story only after reading its scan: about one passage in five has a misreading that changes a fact.', '',
              '## What you can ask for', '', '- Figures (make_figure): story_spread, topic_share, thread_timeline; themes light and dark; transparent or solid background; '
              'SVG and PNG; sizes ' + ', '.join(PRESETS) + ' or any width and height in px, in, cm or mm.',
              '- Data slices (get_slice): story, topic_share, coverage, thread.',
              "- The night sky (make_sky_image, make_sky_bundle): the Telescope's sky as a picture, or live in someone's web page; place, topic or orbit; dark or light.",
              f'- Deliveries are written under {deliver.root()}.', '',
              '## Credit', '', ctx['credit']['line'], ctx['credit'].get('data_line', ''), '', ctx['credit'].get('terms', ''), '', 'To cite: ' + deliver.cite(ctx, 'figure or data slice')]
    if '[' in ctx['credit']['line']:
        lines += ['', 'Words in square brackets ([CREDIT NAME], [LICENCE]) are not chosen yet by the project. Tell the user so; do not fill them in.']
    return [text('\n'.join(lines))]


def t_find(a):
    from nightsky import deliver
    p = pack(); tiers = p.tiers()
    tier = None if a.get('tier') in (None, '', 'any') else a['tier']
    limit = max(1, min(100, int(a.get('limit') or 15)))
    hits, n = p.search(a['query'], years_arg(a.get('years')), tier, int(a.get('min_newspapers') or 2), limit)
    if not n: return [text(f'No story matches “{a["query"]}”. The rule: commas separate alternatives; every word of an alternative must appear, at the start of a word; "quotes" keep a phrase. Try fewer or other words.')]
    rows = ['| story_id | tier | title | first printed | newspapers | printings |', '|---|---|---|---|---|---|']
    for h in hits:
        rows.append(f'| `{h["story_id"]}` | {tiers[h["tier"]]["label"]} | {h["title"][:90]} | {h["first_date"]} | {h["sources"]} | {h["items"]} |')
    out = [f'{n} stories match “{a["query"]}”' + (f' in {a["years"]}' if a.get('years') else '') + f'; the {len(hits)} printed by the most newspapers:', '', *rows, '',
           'Each story is one star of the sky; its link: ' + (p.story_link(hits[0]['story_id']) or '') + ' (first row).',
           'Counts depend on how much survives: give coverage beside them (get_slice kind coverage).']
    if a.get('save'):
        m = deliver.make_slice(p, 'search', a['query'], rows_override=(hits, n))
        out += ['', 'Saved: ' + ', '.join(m['files'])]
    return [text('\n'.join(out))]


def t_threads(_):
    p = pack()
    if not (p.has('threads') and p.has('thread_stories')): return [text('This pack has no threads.')]
    rows = p.q('SELECT t.*, COUNT(ts.story_id) n FROM threads t JOIN thread_stories ts USING (thread_id) GROUP BY t.thread_id ORDER BY t.window_from')
    return [text('\n'.join([f'- `{r["thread_id"]}` · **{r["title"]}** ({r["years"]}, {r["n"]} AI-reviewed stories): {r["one"]}' for r in rows]
                           + ['', 'Use a thread id with make_figure kind thread_timeline, or get_slice kind thread.']))]


def t_topics(_):
    p = pack()
    if not p.has('topics'): return [text('This pack has no topics: it has no ring of topics and no topic shares.')]
    rows = p.q('SELECT * FROM topics ORDER BY family, topic_id')
    out = ['| topic_id | name | family | strongest words | note |', '|---|---|---|---|---|']
    for r in rows:
        note = f'shown inside {r["shown_in"]}' if r['shown_in'] else ('provisional: unstable across model restarts' if r['provisional'] else '')
        out.append(f'| {r["topic_id"]} | {r["name"]} | {r["family"]} | {r["terms"]} | {note} |')
    out += ['', 'Use a topic id or name with make_figure kind topic_share, or get_slice kind topic_share. A topic\'s share of the text is measured on '
            'unreviewed machine transcriptions with a frozen model, and is not the public\'s attention.']
    return [text('\n'.join(out))]


def summary(m, what):
    lines = [f'**{m["title"]}**', '', m['about'], '', f'Evidence: {m["evidence"]}', f'Coverage: {m["coverage"]}', '',
             f'Credit (put it beside the {what} when it is published): {m["credit"]}', f'To cite: {m["cite"]}']
    if m.get('links'): lines += [''] + [f'{k}: {v}' for k, v in m['links'].items() if v]
    lines += ['', f'Files ({m["folder"]}):'] + [f'- {f}' for f in m['files']]
    return lines


def t_slice(a):
    from nightsky import deliver
    kind = a['kind']
    if kind != 'coverage' and not a.get('subject'): raise ValueError(f'get_slice kind {kind} needs a subject')
    m = deliver.make_slice(pack(), kind, a.get('subject'), years_arg(a.get('years')))
    lines = summary(m, 'data') + ['', f'First rows of {m["rows"]} (CSV; the full rows, with the passages\' texts where there are any, are in the files):', '', '```csv', m['preview_csv'].rstrip(), '```']
    return [text('\n'.join(lines))]


def t_figure(a):
    from nightsky import deliver
    from PIL import Image
    kw = {k: a[k] for k in ('size', 'width', 'height', 'unit', 'dpi', 'scale') if a.get(k) not in (None, '')}
    m = deliver.make_figure(pack(), a['kind'], a['subject'], theme=a.get('theme') or 'light', background=a.get('background') or 'transparent',
                            formats=tuple(a.get('formats') or ('svg', 'png')), years=years_arg(a.get('years')), words=a.get('words') or 'full', **kw)
    extra = ([f'Key numbers: {m["key_numbers"]}'] if m.get('key_numbers') else []) + ['', f'A caption the user can use: {m["caption"]}']
    out = [text('\n'.join(summary(m, 'figure') + extra + ['', f'Size: {m["size"]}. ' +('The PNG has a transparent background: lay it on a page of the theme\'s kind '
                                                                                 '(light theme on white or pale pages, dark theme on dark ones).' if (a.get('background') or 'transparent') == 'transparent' else '')]))]
    if m.get('png') and a.get('preview', True):
        im = Image.open(m['png']).convert('RGBA')
        page = Image.new('RGBA', im.size, '#050711' if (a.get('theme') == 'dark') else '#ffffff'); page.alpha_composite(im)
        page.thumbnail((1000, 1000))
        buf = io.BytesIO(); page.convert('RGB').save(buf, 'PNG', optimize=True)
        out.append({'type': 'image', 'data': base64.b64encode(buf.getvalue()).decode('ascii'), 'mimeType': 'image/png'})
    return out


def _sky_args(a):
    return dict(view=a.get('view') or 'place', years=a.get('years') or 'all', theme=a.get('theme') or 'dark', evidence=a.get('evidence') or 'all',
                colour=a.get('colour') or 'tier', min_sources=a.get('min_newspapers'), angle=a.get('angle') or 'front')


def t_sky_image(a):
    from nightsky import sky
    from PIL import Image
    kw = {k: a[k] for k in ('size', 'width', 'height', 'unit', 'dpi', 'scale') if a.get(k) not in (None, '')}
    m = sky.make_sky_image(pack(), background=a.get('background') or 'transparent', labels=a.get('labels', True), **_sky_args(a), **kw)
    out = [text('\n'.join(summary(m, 'picture') + ['', f'A caption the user can use: {m["caption"]}', '', f'Size: {m["size"]}.'
                                                     + (' The PNG is transparent: lay a dark-theme sky on a dark page, a light-theme sky on a light one.'
                                                        if (a.get('background') or 'transparent') == 'transparent' else '')]))]
    if a.get('preview', True):
        im = Image.open(m['png']).convert('RGBA')
        page = Image.new('RGBA', im.size, '#ffffff' if a.get('theme') == 'light' else '#050711'); page.alpha_composite(im); page.thumbnail((1000, 1000))
        buf = io.BytesIO(); page.convert('RGB').save(buf, 'PNG', optimize=True)
        out.append({'type': 'image', 'data': base64.b64encode(buf.getvalue()).decode('ascii'), 'mimeType': 'image/png'})
    return out


def t_sky_bundle(a):
    from nightsky import sky
    m = sky.make_sky_bundle(pack(), background=a.get('background') or 'solid', **_sky_args(a))
    return [text('\n'.join(summary(m, 'sky') + ['', f'Folder size: {m["size"]}. To put the live sky on a page, upload the folder and add:', '', '```html', m['snippet'], '```',
                                               '', 'README.md in the folder says the rest (attributes, an iframe, slides).']))]


def t_sky_video(a):
    from nightsky import sky
    kw = {k: a[k] for k in ('size', 'width', 'height', 'unit', 'dpi', 'scale') if a.get(k) not in (None, '')}
    args = _sky_args(a)
    m = sky.make_sky_video(pack(), lookback=a.get('lookback') or 1, seconds=a.get('seconds') or 12, **args, **kw)
    return [text('\n'.join(summary(m, 'film') + ['', f'A caption the user can use: {m["caption"]}', '', f'Size: {m["size"]}; {m["mb"]} MB.']))]


def t_guide(_):
    return [text((HOME / 'GUIDE-FOR-AI.md').read_text(encoding='utf8'))]


def t_build(a):
    from nightsky import deliver
    from nightsky.build import build
    src = Path(a['folder'])
    if not src.is_dir(): raise ValueError(f'{src} is not a folder')
    settings = src / 'nightsky.json'
    name = json.loads(settings.read_text(encoding='utf-8-sig')).get('name', src.name) if settings.exists() else src.name
    out = deliver.root() / 'packs' / deliver.slug(name, 60)
    report, built = build(src, out, bool(a.get('coverage_from_items')))
    tail = ([f'Built at {built}. Next: use_pack with that folder, then make_sky_bundle, make_sky_image or any other tool.'] if built else [])
    return [text(report.text() + ('\n\n' + tail[0] if tail else ''))]


def t_check(a):
    from nightsky.build import check
    return [text(check(a['folder']).text())]


def t_use(a):
    global _pack, PACK_DIR
    from nightsky.build import check
    folder = DEFAULT_PACK if str(a['folder']).strip().lower() in ('default', 'newspapers-1770-1810') else Path(a['folder'])
    report = check(folder)
    if not report.ok: return [text('Not switched. ' + report.text())]
    PACK_DIR, _pack = Path(folder), None
    p = pack(); c = p.ns.get('counts') or {}
    return [text(f'Now using {p.meta.get("title")} ({p.dir}): {c.get("stories", 0):,} stories, {c.get("items", 0):,} items, {c.get("sources", 0)} sources. '
                 + (report.text() if report.warnings else 'It passed every check.'))]


TOOLS = {'about_archive': t_about, 'find_stories': t_find, 'list_threads': t_threads, 'list_topics': t_topics, 'get_slice': t_slice, 'make_figure': t_figure,
         'make_sky_image': t_sky_image, 'make_sky_bundle': t_sky_bundle, 'make_sky_video': t_sky_video,
         'get_guide': t_guide, 'build_pack': t_build, 'check_pack': t_check, 'use_pack': t_use}


def resources():
    return [{'uri': 'nightsky://format', 'name': 'The Night Sky data pack format', 'mimeType': 'text/markdown', 'description': 'The open format the archive is published in (FORMAT.md).'},
            {'uri': 'nightsky://credit', 'name': 'Credit', 'mimeType': 'application/json', 'description': 'The credit every delivery carries, and the upstream sources.'}]


def read_resource(uri):
    if uri == 'nightsky://format': return {'uri': uri, 'mimeType': 'text/markdown', 'text': (HOME / 'FORMAT.md').read_text(encoding='utf8')}
    if uri == 'nightsky://credit': return {'uri': uri, 'mimeType': 'application/json', 'text': (HOME / 'credit.json').read_text(encoding='utf8')}
    raise KeyError(uri)


# ---- JSON-RPC over stdio ----
def handle(msg):
    method, mid, params = msg.get('method'), msg.get('id'), msg.get('params') or {}
    if mid is None: return None   # a notification
    try:
        if method == 'initialize':
            v = params.get('protocolVersion')
            result = {'protocolVersion': v if v in PROTOCOLS else PROTOCOLS[1],
                      'capabilities': {'tools': {'listChanged': False}, 'resources': {'listChanged': False}},
                      'serverInfo': {'name': 'newspaper-night-sky', 'title': 'Newspaper Night Sky', 'version': __version__}, 'instructions': INSTRUCTIONS}
        elif method == 'ping': result = {}
        elif method == 'tools/list': result = {'tools': tool_list()}
        elif method == 'tools/call':
            name, args = params.get('name'), params.get('arguments') or {}
            if name not in TOOLS: return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32602, 'message': f'unknown tool {name}'}}
            try:
                result = {'content': TOOLS[name](args), 'isError': False}
            except (KeyError, ValueError, LookupError) as e:
                result = {'content': [text(f'Could not do that: {e.args[0] if e.args else e}')], 'isError': True}
        elif method == 'resources/list': result = {'resources': resources()}
        elif method == 'resources/templates/list': result = {'resourceTemplates': []}
        elif method == 'resources/read': result = {'contents': [read_resource(params.get('uri'))]}
        elif method == 'prompts/list': result = {'prompts': []}
        else: return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': f'method not found: {method}'}}
        return {'jsonrpc': '2.0', 'id': mid, 'result': result}
    except Exception as e:   # never let one request end the server
        traceback.print_exc(file=sys.stderr)
        return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32603, 'message': f'{type(e).__name__}: {e}'}}


def main():
    out = sys.stdout.buffer
    sys.stdout = sys.stderr      # anything printed by a library goes to the log, never into the protocol
    for raw in sys.stdin.buffer:
        line = raw.decode('utf8').strip()
        if not line: continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            reply = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'parse error'}}
        else:
            reply = [r for r in map(handle, msg) if r] if isinstance(msg, list) else handle(msg)
        if reply:
            out.write(json.dumps(reply, ensure_ascii=False).encode('utf8') + b'\n'); out.flush()


if __name__ == '__main__':
    main()
