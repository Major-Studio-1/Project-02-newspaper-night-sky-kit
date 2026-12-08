"""Deliveries: a figure (SVG and/or PNG) or a data slice (CSV and JSON), each in its own folder with a README that says
what it shows, the tier of its evidence, the coverage beside its counts, its sources, and how to credit it; a CREDIT.txt;
and the same facts inside the files (SVG metadata, PNG text chunks, the JSON's own fields).

Files are written only under the deliveries folder (NIGHTSKY_DELIVERIES, else deliveries/ in the kit's folder). Nothing else is written."""
import csv, datetime, html, io, json, os, re
from pathlib import Path

from . import HOME, __version__
from . import figures as F
from . import measures as M
from .draw import save_png
from .style import SURFACES, UNITS, size_spec

KINDS = ('story_spread', 'topic_share', 'thread_timeline')


def root():
    return Path(os.environ.get('NIGHTSKY_DELIVERIES') or HOME / 'deliveries').resolve()


def slug(text, n=48):
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower().replace('group:', '')).strip('-')[:n].strip('-') or 'x'


def credit_for(pack):
    """The pack's credit; for this project's own pack, credit.json wins, so the owner sets the name and licence in one place."""
    c = dict(pack.ns.get('credit') or {})
    f = HOME / 'credit.json'
    if f.exists():
        own = json.loads(f.read_text(encoding='utf8'))
        if own.get('project') == c.get('project'): c.update({k: v for k, v in own.items() if not k.startswith('_')})
    c.setdefault('line', c.get('project', ''))
    c.setdefault('data_line', '')
    return c


def context(pack):
    from .schema import DEFAULT_NOUNS
    credit = credit_for(pack)
    return {'credit': credit, 'tiers': pack.tiers(), 'release': pack.ns.get('provenance', {}).get('release', pack.meta.get('version')),
            'date': datetime.date.today(), 'pack': pack.meta['name'], 'pack_version': pack.meta.get('version'),
            'nouns': {**DEFAULT_NOUNS, **(pack.ns.get('nouns') or {})}, 'ours': credit.get('project') == 'Newspaper Night Sky',
            'tool_line': None if credit.get('project') == 'Newspaper Night Sky' else 'Made with the Newspaper Night Sky kit and engine · Haolong · newspapers.icare.love (MIT License)'}


def cite(ctx, what):
    c = ctx['credit']
    return c.get('cite', c['line']).replace('{figure_or_slice}', what).replace('{date}', ctx['date'].isoformat()).replace('{release}', str(ctx['release']))


def _sources(ctx):
    return [{k: u.get(k) for k in ('title', 'publisher', 'path', 'doi', 'license', 'rights') if u.get(k)} for u in ctx['credit'].get('upstream', [])]


def folder(name):
    d = root() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_csv(path, rows, columns):
    with open(path, 'w', encoding='utf8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow([c for c, _ in columns])
        for r in rows: w.writerow(['' if r.get(c) is None else (f'{r[c]:.6g}' if isinstance(r.get(c), float) else r[c]) for c, _ in columns])


def credit_txt(ctx, what):
    c = ctx['credit']
    lines = [f'How to credit this {what}', '', c['line'], c.get('data_line', ''), *([ctx['tool_line']] if ctx.get('tool_line') else []), '',
             c.get('terms', ''), '', 'To cite:', cite(ctx, what), '', 'Sources:']
    for u in ctx['credit'].get('upstream', []):
        lines.append(f'- {u["title"]}, {u.get("publisher", "")}. {u.get("path", "")}' + (f' (doi:{u["doi"]})' if u.get('doi') else '') + (f'. Licence: {u["license"]}.' if u.get('license') else ''))
        if u.get('rights'): lines.append(f'  {u["rights"]}')
    lines += ['', f'Licence of this {what}: {c.get("licence_short", "")}', '']
    return '\n'.join(lines)


def readme(title, about, sections, ctx, what, columns=None, links=()):
    out = [f'# {title}', '', about, '']
    for head, body in sections:
        out += [f'## {head}', '', body, '']
    if columns:
        out += ['## Columns', '', '| Column | Meaning |', '|---|---|'] + [f'| `{c}` | {m} |' for c, m in columns] + ['']
    if links:
        out += ['## Links', ''] + [f'- {t}: {u}' for t, u in links] + ['']
    out += ['## Sources', ''] + [f'- {u["title"]}, {u.get("publisher", "")}: {u.get("path", "")}' + (f' (doi:{u["doi"]}, licence {u["license"]})' if u.get('doi') else '')
                                 for u in ctx['credit'].get('upstream', [])]
    out += ['', '## Credit', '', ctx['credit']['line'], *(['', ctx['tool_line']] if ctx.get('tool_line') else []), '', ctx['credit'].get('terms', ''), '', 'To cite:', '', '> ' + cite(ctx, what), '',
            f'Made {ctx["date"].isoformat()} by the Night Sky kit {__version__} from the pack `{ctx["pack"]}` {ctx["pack_version"]} (data release v{ctx["release"]}).', '']
    return '\n'.join(out)


# ---- data for each kind: rows, columns, the facts the words state ----
STORY_COLUMNS = [
    ('date', 'Publication date as printed'), ('weekday', 'Day of the week'), ('days_after_first', 'Days after the first printing in this archive'),
    ('source_name', "Newspaper (the site's short name)"), ('source_title', 'Its catalogue title'), ('source_id', 'Its Library of Congress control number'),
    ('town', 'Town'), ('state', 'State'),
    ('km', 'Distance from the town of the first printing, as the crow flies (km)'), ('page', 'Page'), ('tier', 'Tier of evidence'),
    ('check', 'AI-reviewed: the scan grade of the machine transcription (faithful, minor_errors, major_problem); matched: whether the passage is also in the page\'s other transcription'),
    ('page_url', 'The page scan at the Library of Congress'), ('issue_url', 'The issue at the Library of Congress'), ('crop_url', 'AI-reviewed: a crop of the scan'),
    ('item_id', 'Printing id in the pack'), ('excerpt', 'The machine transcription\'s opening words (uncorrected)')]
TOPIC_COLUMNS = [
    ('year', 'Year'), ('collection_weighted', 'Share of all words on the year\'s usable pages (0 to 1)'), ('equal_newspaper', 'Each newspaper\'s share, averaged (0 to 1)'),
    ('matched_newspapers', 'Newspapers well covered in this year and the next'), ('matched_this_year', 'Their mean share this year'),
    ('matched_next_year', 'Their mean share the next year'), ('matched_change_points', 'The change, in percentage points'),
    ('sources_surviving', 'Newspapers with a surviving issue'), ('pages_surviving', 'Pages surviving'), ('sources_with_text', 'Newspapers with usable text'),
    ('pages_with_text', 'Usable pages'), ('words', 'Words on them'), ('thin', 'A thin year: few newspapers survive')]
COVERAGE_COLUMNS = [('year', 'Year'), ('sources', 'Newspapers with a surviving issue'), ('issues', 'Issues and editions surviving'), ('pages', 'Pages surviving'),
                    ('usable_pages', 'Pages usable for analysis'), ('stories_reviewed', 'AI-reviewed stories first printed that year'),
                    ('stories_matched', 'Matched stories (not reviewed) first printed that year, each drawn once'), ('thin', 'A thin year: few newspapers survive')]
THREAD_COLUMNS = [('order', 'Order of first printing in the thread'), ('story_id', 'Story id'), ('title', 'Title'), ('first_date', 'First printed'),
                  ('last_date', 'Last printed'), ('sources', 'Newspapers'), ('items', 'Printings'), ('tier', 'Tier'), ('site_url', 'The story in the sky')]
SEARCH_COLUMNS = [('story_id', 'Story id'), ('tier', 'Tier'), ('title', 'Title'), ('first_date', 'First printed in this archive'), ('last_date', 'Last printed'),
                  ('sources', 'Newspapers'), ('items', 'Printings'), ('topic_id', 'Topic'), ('site_url', 'The story in the sky')]


def facts(pack, kind, subject, years=None):
    """(data for the figure, rows, columns, title, about, sections, links, evidence, coverage) for a kind and its subject."""
    tiers = pack.tiers()
    site = pack.ns.get('site', {})
    if kind in ('story_spread', 'story'):
        d = M.story_spread(pack, subject)
        s, cov = d['story'], d['coverage']
        tier = tiers[s['tier']]
        rows = [{**it, 'tier': tier['label']} for it in d['items']]
        title = s['title']
        N = {**__import__('nightsky.schema', fromlist=['DEFAULT_NOUNS']).DEFAULT_NOUNS, **(pack.ns.get('nouns') or {})}
        where = d['first']['town'] + (', ' + d['first']['state'].rstrip('.') if d['first'].get('state') else '')
        about = (f'The {N["items"]} of “{s["title"]}”: {len(rows)} {N["items"]} by {cov["sources_printing"]} {N["sources"]} in {len(d["towns"])} {N["places"]}, '
                 f'{F.span(rows[0]["date"], rows[-1]["date"])}, first in {where}.')
        evidence = f'{tier["label"]}. {tier["description"]}'
        coverage = (f'{cov["sources_alive"]} {N["sources"]} in {cov["towns_alive"]} {N["places"]} have surviving issues between {F.dmy(d["window"][0])} and {F.dmy(d["window"][1])} '
                    f'({cov["issues_alive"]} issues); {cov["sources_printing"]} of them {N["verb"]} it. {("An " if N["source"][:1].lower() in "aeiou" else "A ") + N["source"]} with no {N["item"]} {N["verb"]} nothing that was found in its '
                    f'surviving issues; a week with no surviving issue is a gap in the {"archive" if (pack.ns.get("credit") or {}).get("project") == "Newspaper Night Sky" else "collection"}, not silence.')
        twin = pack.one('SELECT * FROM same_story WHERE reviewed_story_id = ?', s['story_id']) if pack.has('same_story') else None
        if twin:
            evidence += (f' The algorithm found it too, as matched story {twin["matched_story_id"]} ({twin["matched_items"]} printings): the same story found twice, '
                         'counted and drawn once, as AI-reviewed.')
        printed = {(it['source_id'], it['date']) for it in d['items']}
        first = d['first']
        d['issue_rows'] = [{**r, 'km': round(M.km((first['lat'], first['lon']), (r['lat'], r['lon']))), 'printed_it': 'yes' if (r['source_id'], r['date']) in printed else 'no'}
                           for r in pack.q('SELECT i.date, i.source_id, src.name AS source_name, p.name AS town, p.state, p.lat, p.lon, i.issues, i.pages, i.usable_pages '
                                           'FROM issues i JOIN sources src USING (source_id) JOIN places p ON p.place_id = src.place_id WHERE i.date BETWEEN ? AND ? '
                                           'ORDER BY i.date, i.source_id', *d['window'])]
        sections = [('What it shows', about + f' Observed facts only: when and where each {N["source"]} {N["verb"]} it, not who copied whom.'),
                    ('The evidence', evidence), ('Coverage', coverage + ' Every surviving issue of those weeks is listed, with whether it printed the story, '
                                                 'in the surviving-issues table.')]
        links = [('The story in the sky', pack.story_link(s['story_id']))]
        return d, rows, STORY_COLUMNS, title, about, sections, links, evidence, coverage
    if kind in ('topic_share',):
        y0, y1 = years or (None, None)
        d = M.topic_share(pack, subject, y0, y1)
        rows, t = d['years'], d['topic']
        thin = [q['year'] for q in rows if q['thin']]
        title = f'{t["name"]}: share of the newspapers\' words, {rows[0]["year"]}–{rows[-1]["year"]}'
        about = (f'The share of all words on the surviving pages that a frozen 24-topic model gives to “{t["name"]}” (topic {", ".join(d["topic_ids"])}: '
                 f'{t["terms"]}), each year, counted three ways side by side.')
        evidence = ('Neither tier of stories: measured on the machine transcriptions of every usable page with the topic model; not reviewed against the '
                    'scans. A topic\'s share of the text is not the public\'s attention.')
        surv = [q['sources_surviving'] for q in rows]
        coverage = (f'{min(surv)} to {max(surv)} newspapers survive a year ({sum(q["pages_surviving"] for q in rows):,} pages in these years).'
                    + (f' {", ".join(map(str, thin))}: only {min(q["sources_surviving"] for q in rows if q["thin"])} to {max(q["sources_surviving"] for q in rows if q["thin"])} '
                       'newspapers survive; a thin year is a gap in the archive, not silence.' if thin else ''))
        judged = [q for q in rows if not q['thin'] and q['collection_weighted'] is not None]
        if judged:
            hi = max(judged, key=lambda q: q['collection_weighted']); lo = min(judged, key=lambda q: q['collection_weighted'])
            hi2 = max(judged, key=lambda q: q['equal_newspaper']); lo2 = min(judged, key=lambda q: q['equal_newspaper'])
            d['key_numbers'] = (f'Collection-weighted: highest {100 * hi["collection_weighted"]:.1f}% in {hi["year"]}, lowest {100 * lo["collection_weighted"]:.1f}% in {lo["year"]}. '
                                f'Equal-newspaper: highest {100 * hi2["equal_newspaper"]:.1f}% in {hi2["year"]}, lowest {100 * lo2["equal_newspaper"]:.1f}% in {lo2["year"]}. '
                                f'(Thin years left out of these; every year is in the table.)')
            about += ' ' + d['key_numbers']
        sections = [('What it shows', about), ('Three ways of counting',
                     'Collection-weighted: every surviving page pooled, so years and newspapers with more pages count for more. Equal-newspaper: each newspaper\'s '
                     'own share, averaged, so each counts once. Matched-newspaper: the same newspapers in two consecutive years, only those with '
                     f'{d["rule"]["min_issues"]} or more issues in {d["rule"]["min_months"]} or more months in both years, so the change is not made by which '
                     'newspapers survive (blank where fewer than two qualify).'), ('The evidence', evidence), ('Coverage', coverage)]
        links = [('The topic\'s stories in the sky (Topic view)', site.get('base', '') + 'telescope.html?view=topic&years=all')]
        return d, rows, TOPIC_COLUMNS, title, about, sections, links, evidence, coverage
    if kind in ('thread_timeline', 'thread'):
        d = M.thread(pack, subject)
        t = d['thread']
        rows = [{**s, 'site_url': pack.story_link(s['story_id']), 'tier': tiers[s['tier']]['label']} for s in d['stories']]
        n_rev = sum(1 for b in d['background'] if b['tier'] == 'reviewed')
        title = t['title']
        about = (f'{t["one"]} The thread follows {len(rows)} AI-reviewed stories, in the order they were first printed; around them, the '
                 f'{len(d["background"])} other stories first printed in {d["min_sources"]} or more newspapers in those months '
                 f'({n_rev} AI-reviewed, {len(d["background"]) - n_rev} matched by algorithm, not reviewed).')
        evidence = (f'The thread\'s stories: {tiers["reviewed"]["label"]}; every printing reviewed against its page scan. The other stories drawn faintly are '
                    f'of both tiers, kept apart by colour: {tiers["reviewed"]["label"]}, and {tiers["matched"]["label"]}.')
        coverage = 'The archive holds ' + '; '.join(f'{c["sources"]} newspapers ({c["pages"]:,} pages) for {c["year"]}' for c in d['coverage']) + '.'
        sections = [('What it shows', about + ' The order is the order of first printing, not of cause.'), ('The evidence', evidence), ('Coverage', coverage)]
        links = [('The thread on the site', t['site_url'])]
        return d, rows, THREAD_COLUMNS, title, about, sections, links, evidence, coverage
    if kind == 'coverage':
        y0, y1 = years or (None, None)
        rows = M.coverage_years(pack, y0, y1)
        title = f'What survives: newspapers, issues and pages, {rows[0]["year"]}–{rows[-1]["year"]}'
        about = ('How much of the archive survives each year, and how many stories of each tier were first printed in it. Every count in this '
                 'archive should be read beside these: a thin year is a gap in the archive, not silence.')
        evidence = f'Counts of the archive itself; the story counts keep the tiers apart: {tiers["reviewed"]["label"]}, and {tiers["matched"]["label"]}.'
        thin = [q for q in rows if q['thin']]
        coverage = (f'{min(q["sources"] for q in rows)} to {max(q["sources"] for q in rows)} newspapers survive a year; {sum(q["pages"] for q in rows):,} pages, '
                    f'{sum(q["usable_pages"] for q in rows):,} of them usable.'
                    + (f' Thin years: {", ".join(str(q["year"]) for q in thin)} ({min(q["sources"] for q in thin)} to {max(q["sources"] for q in thin)} newspapers).' if thin else ''))
        return rows, rows, COVERAGE_COLUMNS, title, about, [('What it shows', about), ('The evidence', evidence), ('Coverage', coverage)], [], evidence, coverage
    raise ValueError(f'unknown kind {kind!r}')


def delivery_meta(ctx, kind, title, about, evidence, coverage, links, extra):
    c = ctx['credit']
    return {'project': c.get('project'), 'kind': kind, 'title': title, 'made': ctx['date'].isoformat(), 'release': ctx['release'],
            'pack': f'{ctx["pack"]} {ctx["pack_version"]}', 'evidence': evidence, 'coverage': coverage,
            'tiers': {k: v['label'] for k, v in ctx['tiers'].items()}, 'credit': c['line'], 'made_with': ctx.get('tool_line'), 'licence': c.get('licence_short'),
            'terms': c.get('terms'), 'cite': cite(ctx, kind.replace('_', ' ')), 'sources': _sources(ctx), 'links': dict(links), **extra}


ISSUE_COLUMNS = [('date', 'Publication date'), ('source_name', 'Newspaper'), ('source_id', 'Its Library of Congress control number'), ('town', 'Town'),
                 ('state', 'State'), ('km', 'Distance from the town of the first printing (km)'), ('issues', 'Issues and editions surviving for that date'),
                 ('pages', 'Pages surviving'), ('printed_it', 'yes if this newspaper printed the story on that date')]


def caption(kind, d, ctx, title, about, coverage):
    """A caption a paper or a report can use as it is: what the figure shows, how to read it, the tier, the coverage, the credit."""
    c = ctx['credit']; tiers = ctx['tiers']
    if kind == 'story_spread':
        s = d['story']
        read = (f'Each row is a town, nearest to {d["first"]["town"]} first; across, the weeks from the first printing. Dots are printings; thin ticks are the '
                'surviving issues of each town\'s newspapers, so a stretch without ticks is a gap in the archive, not silence.')
        tier = f'Evidence: {tiers[s["tier"]]["label"]}.'
    elif kind == 'topic_share':
        read = ('Lines: the share counted collection-weighted (all pages pooled) and equal-newspaper (each newspaper once); segments: matched-newspaper (the same '
                'well-covered newspapers in two consecutive years). Bars: newspapers surviving each year; the shaded years are thin.')
        tier = 'Neither tier of stories: measured on unreviewed machine transcriptions with a topic model; a share of the text, not of attention.'
    else:
        read = ('Numbered dots: the thread\'s stories by the day each was first printed and by the number of newspapers that printed it, joined in that order '
                '(order only, not cause); faint dots: the other stories of those months, by tier.')
        tier = f'Evidence: the thread\'s stories are {tiers["reviewed"]["label"]}; faint dots of both tiers.'
    return f'{title}. {read} {tier} Coverage: {coverage} Source: {c["line"]}. {c.get("data_line", "")}.' + (f' {ctx["tool_line"]}.' if ctx.get('tool_line') else '')


def embed_html(src, alt, cap, link, w, h):
    """A fragment to paste into a web page or an HTML deck: the figure with its text alternative, and its caption with the credit."""
    e = html.escape
    more = f' <a href="{e(link)}">See it on the site.</a>' if link else ''
    return ('<!-- A Newspaper Night Sky figure. Keep the image file beside the page (or change src), and keep the caption\'s credit when you publish. -->\n'
            f'<figure class="nightsky-figure" style="margin:1em 0;max-width:{w}px">\n'
            f'  <img src="{e(src)}" alt="{e(alt)}" width="{w}" height="{h}" loading="lazy" style="display:block;width:100%;height:auto">\n'
            f'  <figcaption style="font-size:.85em;line-height:1.4">{e(cap)}{more}</figcaption>\n</figure>\n')


def make_figure(pack, kind, subject, theme='light', background='transparent', formats=('svg', 'png'), size=None, width=None, height=None,
                unit=None, dpi=None, scale=None, years=None, name=None, words='full'):
    if kind not in KINDS: raise ValueError(f'kind must be one of {", ".join(KINDS)}')
    if theme not in ('light', 'dark'): raise ValueError('theme must be light (for white pages and print) or dark (the site\'s night sky)')
    spec = size_spec(size, width, height, unit, dpi, scale)
    ctx = context(pack)
    d, rows, columns, title, about, sections, links, evidence, coverage = facts(pack, kind, subject, years)
    if words not in ('full', 'short'): raise ValueError('words is full (every note in the figure) or short (the title, the legend, one line of coverage, the credit)')
    cv, r = F.KINDS[kind](d, ctx, theme, spec, words)
    bg = None if background in (None, '', 'transparent', 'none') else (SURFACES.get(background) or background)
    if bg and not re.fullmatch(r'#[0-9a-fA-F]{6}', bg): raise ValueError('background is transparent, white, dark, black or #rrggbb')
    out = folder(name or f'{ctx["date"].isoformat()}_{kind}_{slug(subject)}_{theme}' + ('' if not bg else f'_on-{slug(background)}'))
    base = f'{kind.replace("_", "-")}_{slug(subject, 32)}_{theme}'
    size_words = (f'{spec["width"]} x {round(cv.h / UNITS[spec["unit"]], 2) if spec["unit"] != "px" else round(cv.h)} {spec["unit"]}'
                  + (f' at {round(spec["dpi"])} dpi' if spec['unit'] != 'px' else (f' (PNG at {spec["scale"]:g}x)' if spec['scale'] != 1 else '')))
    meta_d = delivery_meta(ctx, kind, title, about, evidence, coverage, links,
                           {'subject': subject, 'theme': theme, 'background': background or 'transparent', 'size': size_words,
                            'png_pixels': [round(cv.w * spec['scale']), round(cv.h * spec['scale'])], 'unit_r_css_px': round(r, 2)})
    alt = f'{about} {evidence} Coverage: {coverage}'
    meta = {'title': title, 'description': alt, 'delivery': meta_d,
            'dc': {'title': title, 'description': alt, 'creator': ctx['credit'].get('credit_name'), 'publisher': ctx['credit'].get('project'),
                   'rights': f'{ctx["credit"]["line"]}. {ctx["credit"].get("terms", "")}', 'source': '; '.join(f'{u["title"]} ({u.get("path")})' for u in _sources(ctx)),
                   'date': ctx['date'].isoformat(), 'identifier': next(iter(dict(links).values()), '') or '', 'type': 'Image'},
            'png': {'Title': title, 'Author': ctx['credit'].get('credit_name'), 'Description': alt, 'Copyright': ctx['credit']['line'],
                    'Source': '; '.join(u['title'] for u in _sources(ctx)), 'Creation Time': ctx['date'].isoformat(), 'Software': ctx.get('tool_line') or f'Night Sky kit {__version__}',
                    'Disclaimer': ctx['credit'].get('terms')}}
    files = []
    if 'svg' in formats:
        wa = ha = None
        if spec['unit'] != 'px':
            k = UNITS[spec['unit']]; wa = f'{cv.w / k:.3f}{spec["unit"]}'; ha = f'{cv.h / k:.3f}{spec["unit"]}'
        p = out / f'{base}.svg'; p.write_text(cv.to_svg(meta, bg, wa, ha), encoding='utf8'); files.append(p)
    if 'png' in formats:
        p = out / f'{base}.png'; save_png(cv.to_png(bg), p, meta, spec['dpi']); files.append(p)
    p = out / f'{base}_data.csv'; write_csv(p, rows, columns); files.append(p)
    p = out / f'{base}_data.json'
    p.write_text(json.dumps({**meta_d, 'columns': dict(columns), 'rows': [{c: r_.get(c) for c, _ in columns} for r_ in rows]}, ensure_ascii=False, indent=1, default=str), encoding='utf8')
    files.append(p)
    if d.get('issue_rows') is not None:
        p = out / f'{base}_surviving_issues.csv'; write_csv(p, d['issue_rows'], ISSUE_COLUMNS); files.append(p)
    cap = caption(kind, d, ctx, title, about, coverage)
    how = {'story_spread': 'Each row is a town, nearest to the town of the first printing first; across, the weeks from the first printing. A dot is a printing; '
                           'a thin tick is a surviving issue of that town\'s newspapers, so a stretch without ticks is a gap in the archive.',
           'topic_share': 'Top: the topic\'s share of the words each year, counted three ways (lines and year-to-year segments). Bottom: newspapers surviving each year. '
                          'The shaded band marks the thin years.',
           'thread_timeline': 'Numbered dots: the thread\'s stories, by the day each was first printed and how many newspapers printed it, joined in that order (order '
                              'only, not cause). Faint dots: the other stories of those months, by tier.'}[kind]
    emb = out / 'embed.html'
    emb.write_text(embed_html(f'{base}.svg' if 'svg' in formats else f'{base}.png', alt, cap, next((u for u in dict(links).values() if u), None),
                              round(cv.w), round(cv.h)), encoding='utf8')
    files.append(emb)
    files.append(out / 'README.md')
    (out / 'README.md').write_text(readme(title, about, [('How to read the figure', how)] + sections[1:] + [('A caption you can use', cap), ('Files', '\n'.join(f'- `{f.name}`' for f in files[:-1] + [out / 'CREDIT.txt']))],
                                          ctx, 'figure', columns, links), encoding='utf8')
    (out / 'CREDIT.txt').write_text(credit_txt(ctx, 'figure'), encoding='utf8'); files.append(out / 'CREDIT.txt')
    return {'folder': str(out), 'files': [str(f) for f in files], 'title': title, 'about': about, 'evidence': evidence, 'coverage': coverage,
            'credit': ctx['credit']['line'], 'cite': cite(ctx, 'figure'), 'links': dict(links), 'size': size_words, 'rows': len(rows), 'caption': cap,
            'key_numbers': d.get('key_numbers'), 'png': str(out / f'{base}.png') if 'png' in formats else None}


def make_slice(pack, kind, subject=None, years=None, name=None, rows_override=None):
    ctx = context(pack)
    if kind == 'search':
        hits, n = rows_override
        rows = [{**h, 'site_url': pack.story_link(h['story_id'])} for h in hits]
        columns, title = SEARCH_COLUMNS, f'Stories found for “{subject}”'
        about = f'{n} stories match “{subject}” by the Telescope\'s search rule (title and opening words); the {len(rows)} printed in the most newspapers are listed.'
        evidence = f'Both tiers, kept apart in the tier column: {ctx["tiers"]["reviewed"]["label"]}, and {ctx["tiers"]["matched"]["label"]}.'
        coverage = 'Counts of stories depend on how much survives each year: see a coverage slice beside them.'
        sections, links = [('What it is', about), ('The evidence', evidence), ('Coverage', coverage)], []
    else:
        d, rows, columns, title, about, sections, links, evidence, coverage = facts(pack, kind, subject, years)
    what = subject or ((str(years[0]) if years[0] == years[1] else f'{years[0]}-{years[1]}') if years else 'all')
    out = folder(name or f'{ctx["date"].isoformat()}_slice_{kind}_{slug(what)}')
    base = f'{kind.replace("_", "-")}_{slug(what, 32)}'
    extra = []
    if kind == 'story' and d.get('issue_rows') is not None:
        write_csv(out / f'{base}_surviving_issues.csv', d['issue_rows'], ISSUE_COLUMNS); extra.append(out / f'{base}_surviving_issues.csv')
    meta_d = delivery_meta(ctx, f'{kind} slice', title, about, evidence, coverage, links, {'subject': subject})
    write_csv(out / f'{base}.csv', rows, columns)
    (out / f'{base}.json').write_text(json.dumps({**meta_d, 'columns': dict(columns), 'rows': [{c: r_.get(c) for c, _ in columns} for r_ in rows]},
                                                 ensure_ascii=False, indent=1, default=str), encoding='utf8')
    (out / 'README.md').write_text(readme(title, about, sections[1:] + [('Files', f'- `{base}.csv`\n- `{base}.json` (the same rows, with this README\'s facts)\n'
                                                                        + ''.join(f'- `{e.name}`: every surviving issue of those weeks; columns: ' + ', '.join(c for c, _ in ISSUE_COLUMNS) + '\n' for e in extra)
                                                                        + '- `CREDIT.txt`')],
                                          ctx, 'data slice', columns, links), encoding='utf8')
    (out / 'CREDIT.txt').write_text(credit_txt(ctx, 'data slice'), encoding='utf8')
    preview = io.StringIO(); w = csv.writer(preview, lineterminator='\n')
    w.writerow([c for c, _ in columns if c != 'excerpt'])
    for r_ in rows[:60]: w.writerow(['' if r_.get(c) is None else (f'{r_[c]:.4g}' if isinstance(r_.get(c), float) else r_[c]) for c, _ in columns if c != 'excerpt'])
    return {'folder': str(out), 'files': [str(out / f'{base}.csv'), *map(str, extra), str(out / f'{base}.json'), str(out / 'README.md'), str(out / 'CREDIT.txt')],
            'title': title, 'about': about, 'evidence': evidence, 'coverage': coverage, 'credit': ctx['credit']['line'], 'cite': cite(ctx, 'data slice'),
            'links': dict(links), 'rows': len(rows), 'preview_csv': preview.getvalue()}
