"""Export the Newspaper Night Sky archive as a Night Sky data pack (format 0.1, FORMAT.md).

This script runs inside the project's own repository (Major-Studio-1/Project-02-newspaper-night-sky), where the data release and
the site build live; it is published with the kit to show exactly how the pack was made. Everyone else uses the pack itself.

Run from the project root with the Codex Python 3.12:
    python mcp/tools/export_pack.py [OUT_DIR]
OUT_DIR defaults to mcp/packs/newspapers-1770-1810. The script only reads: the current data release (through
work/archive_data/consumer.py, which checks every file's hash against the release manifest), the site build's published
data (outputs/newspaper_pulses_space: the sky's stars, the year files, the AI-reviewed year files) and the threads'
ledger (work/stories.json). It writes nothing outside OUT_DIR.

What comes from where:
  release (tables, derived, research.sqlite)   issues and pages that survive, page links, the topic census (text mass)
  site build (telescope.json, years/, reviewed/) the stories as the sky draws them (one star each), their printings,
                                                  places, topics, the twins rule's result
  work/stories.json                               the threads: which AI-reviewed stories each follows
Every count is checked against the release manifest or the build's receipt before anything is written."""
import collections, csv, datetime, hashlib, importlib.util, io, json, re, sqlite3, sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/python_packages'))
import pyarrow.parquet as pq   # noqa: E402

spec = importlib.util.spec_from_file_location('consumer', ROOT / 'work/archive_data/consumer.py')
consumer = importlib.util.module_from_spec(spec); spec.loader.exec_module(consumer)

SITE = ROOT / 'outputs/newspaper_pulses_space'
SITE_URL = 'https://newspapers.icare.love/'
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'mcp/packs/newspapers-1770-1810'
FORMAT_VERSION = '0.1'
PACK_VERSION = '0.1.0'
EPOCH = datetime.date(1770, 1, 1)
TIER = {1: 'reviewed', 0: 'matched'}
# The site's grouping of states (work/build_pulse_explorer.py REGIONS, copied): region name, states.
REGIONS = [('New England', {'Me.', 'N.H.', 'Mass.', 'R.I.', 'Conn.', 'Vt.'}),
           ('Middle States', {'N.Y.', 'N.J.', 'Pa.', 'Del.'}),
           ('South and West', {'D.C.', 'Va.', 'W. Va.', 'Ky.', 'S.C.'})]
FOLD = {'T24': 'T10'}   # the site shows topic T24 (insolvent estates) in T10's wedge (estates and debts)


def load(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
    return h.hexdigest()


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower().replace('.', '')).strip('-')


def day(n):
    return (EPOCH + datetime.timedelta(days=n)).isoformat()


def write_csv(name, fields, rows):
    path = OUT / 'data' / f'{name}.csv'
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow([fd[0] for fd in fields])
        n = 0
        for r in rows:
            w.writerow(['' if v is None else v for v in r]); n += 1
    print(f'  {name}.csv: {n:,} rows, {path.stat().st_size / 1e6:.1f} MB')
    return {'name': name, 'path': f'data/{name}.csv', 'profile': 'tabular-data-resource', 'format': 'csv', 'mediatype': 'text/csv',
            'encoding': 'utf-8', 'bytes': path.stat().st_size, 'hash': 'sha256:' + sha256(path), 'rows': n,
            'schema': {'fields': [{'name': fd[0], 'type': fd[1], 'description': fd[2], **(fd[3] if len(fd) > 3 else {})} for fd in fields]}}


def main():
    release = consumer.release_path()
    manifest = load(release / 'manifest.json')
    receipt = load(SITE / 'build_validation.json')
    assert receipt['passed'] and receipt['release_version'] == manifest['version'], 'the site build must be of the current release'
    print(f'release v{manifest["version"]}, site build of {datetime.datetime.fromtimestamp((SITE / "build_validation.json").stat().st_mtime):%Y-%m-%d %H:%M}')

    # ---- sources and places (the 110 newspapers, as the site names and places them) ----
    index = load(SITE / 'years/index.json')
    papers = {p['lccn']: p for p in index['papers']}
    assert len(papers) == manifest['counts']['newspapers'] == 110
    places = {}
    for p in papers.values():
        state = p['place'].split(', ', 1)[1]
        region = [name for name, states in REGIONS if state in states]
        assert len(region) == 1, p['place']
        places.setdefault(slug(p['place']), (p['place'].split(', ')[0], state, p['place'], p['lat'], p['lon'], region[0]))

    # ---- what survives: every issue (one row per newspaper and date), from the release ----
    db = sqlite3.connect(consumer.verified_file('research.sqlite', release).as_uri() + '?mode=ro', uri=True)
    issues = [(nid.split(':', 1)[1], d, n_iss, n_pages, n_ok) for nid, d, n_iss, n_pages, n_ok in
              db.execute('SELECT newspaper_id, publication_date, observed_issues_editions, observed_pages, eligible_pages '
                         'FROM newspaper_date_coverage ORDER BY newspaper_id, publication_date')]
    assert sum(r[2] for r in issues) == manifest['counts']['issues'] and sum(r[3] for r in issues) == manifest['counts']['pages']
    assert sum(r[4] for r in issues) == manifest['counts']['eligible_pages']
    by_paper = collections.defaultdict(list)
    for r in issues: by_paper[r[0]].append(r)
    issue_url = {}
    with open(consumer.verified_file('tables/pages.jsonl', release), encoding='utf8') as f:
        page_links = {}
        for line in f:
            p = json.loads(line)
            page_links[p['id']] = p['original_scan_url']
            issue_url.setdefault(p['issue_id'], p['issue_url'])

    # ---- the stories as the sky draws them (each one star) ----
    tele = load(SITE / 'telescope.json')
    n = tele['count']
    stars = [{k: tele[k][i] for k in ('id', 'year', 'kind', 'cat', 'first', 'last', 'papers', 'prints', 'lat', 'long', 'title', 'topic', 'topic2', 'tconf', 'flat', 'flon', 'reg')} for i in range(n)]
    star_ids = {s['id'] for s in stars}
    topics = tele['topics']; families = tele['families']
    reviewed_years = {}
    for y in range(1770, 1811):
        f = SITE / f'reviewed/{y}.json'
        if f.exists(): reviewed_years[y] = load(f)
    categories = {c['id']: c['label'] for r in reviewed_years.values() for c in r['categories']}
    category_of = {st['id']: categories[st['category']] for r in reviewed_years.values() for st in r['stories']}

    # ---- printings: AI-reviewed ones from the reviewed year files, matched ones from the year files ----
    items = []          # (item_id, story_id, tier, source_id, date, filed_date, edition, page, page_id, issue_id, page_url, issue_url, check, crop_url, excerpt)
    rev_story_of = {}
    reviewed_pages = {}
    for y, r in sorted(reviewed_years.items()):
        obs = {o['id']: o for o in r['observations']}
        for st in r['stories']:
            assert st['id'] in star_ids, st['id']
            for m in st['members']:
                o = obs[m]
                _, lccn, filed, ed, page = o['page_id'].split(':')
                items.append((o['legacy_id'], st['id'], 'reviewed', o['node'], o['date'], filed if filed != o['date'] else None, int(ed), int(page),
                              o['page_id'], o['issue_id'], page_links.get(o['page_id']), issue_url.get(o['issue_id']),
                              o.get('check'), (SITE_URL + o['scans'][0]) if o.get('scans') else None, o['excerpt'].strip()))
                rev_story_of.setdefault(o['legacy_id'], set()).add(st['id'])
                reviewed_pages.setdefault(st['id'], []).append((o['node'], o['date'], int(page)))
    matched_groups, matched_obs = {}, {}
    for y in range(1770, 1811):
        yf = load(SITE / f'years/{y}.json')
        for g in yf['groups']:
            matched_groups[g['id'].split(':', 1)[1]] = g
        for o in yf['observations']:
            matched_obs[o['id']] = o
    page_owner = collections.defaultdict(set)
    for fid, g in matched_groups.items():
        for m in g['members']:
            o = matched_obs[m]
            page_owner[(o['node'], o['date'], int(o['page']))].add(fid)
    # The twins rule of the build (a reviewed story's matched twin holds at least half of its printings), reproduced so that
    # the pack can say which matched story is the same story found twice.
    twins = {}
    for sid, pages in reviewed_pages.items():
        c = collections.Counter(fid for k in pages for fid in page_owner.get(k, ()))
        if c:
            fid, k = min(c.items(), key=lambda x: (-x[1], x[0]))
            if k * 2 >= len(pages): twins.setdefault(fid, []).append(sid)
    drawn_matched = {s['id'] for s in stars if s['kind'] == 0}
    assert set(matched_groups) - drawn_matched == set(twins), 'the twins found here are the matched stories the sky does not draw'
    for fid in sorted(drawn_matched):
        g = matched_groups[fid]
        for m in g['members']:
            o = matched_obs[m]
            seq = m.rsplit(':', 1)[1]
            filed = o.get('fd')
            pid = f"page:{o['node']}:{filed or o['date']}:{o['ed']}:{o['page']}"
            iid = f"issue:{o['node']}:{filed or o['date']}:{o['ed']}"
            items.append((f'{fid}:{seq}', fid, 'matched', o['node'], o['date'], filed, int(o['ed']), int(o['page']), pid, iid,
                          page_links.get(pid), issue_url.get(iid), {'c': 'confirmed', 'p': 'partly', 'm': 'missing_in_other', 'u': 'other_unreadable',
                                                                     'n': 'no_second_transcription'}.get(o.get('ck')), None, o['excerpt'].strip()))
    n_rev = sum(1 for it in items if it[2] == 'reviewed')
    assert len({it[0] for it in items if it[2] == 'reviewed'}) == 6676, 'the AI-reviewed printings'
    assert all(it[10] for it in items), 'every printing has its page on the Library of Congress site'
    first_item = {}
    for it in sorted(items, key=lambda it: (it[4], it[0])):
        first_item.setdefault(it[1], it)
    for s in stars:
        it = first_item[s['id']]
        assert it[4] == day(s['first']), s['id']
        assert (papers[it[3]]['lat'], papers[it[3]]['lon']) == (s['flat'], s['flon']), s['id']

    # ---- the topic census: text mass per newspaper and year (for a topic's share in three weightings) ----
    census = pq.read_table(consumer.verified_file('derived/page_topic_census.parquet', release),
                           columns=['lccn', 'year', 'month', 'issue', 'words'] + [f'T{i:02}' for i in range(1, 25)]).to_pylist()
    assert len(census) == manifest['counts']['eligible_pages']
    mass = collections.defaultdict(lambda: collections.Counter())
    text = collections.defaultdict(lambda: [0, set(), set(), 0])
    for r in census:
        k = (r['lccn'], r['year'])
        t = text[k]; t[0] += 1; t[1].add(r['issue']); t[2].add(r['month']); t[3] += r['words']
        for i in range(1, 25):
            v = r[f'T{i:02}']
            if v: mass[k][f'T{i:02}'] += v

    # ---- threads (the ledger's storylines): which AI-reviewed stories each one follows ----
    ledger = load(ROOT / 'work/stories.json')
    first_of = {s['id']: s['first'] for s in stars}
    threads, thread_stories = [], []
    for t in ledger['storylines']:
        tops = list(dict.fromkeys(t['parents'] + (t.get('stories') or [])))
        assert all(x in star_ids for x in tops), t['id']
        order = sorted(tops, key=lambda x: (first_of[x], x))
        ch = t.get('chart', {}); mark = ch.get('mark') or {}
        threads.append((t['id'], t['short'], t['one'], ' '.join(map(str, t.get('years') or [t['year']])), ch.get('from'), ch.get('to'),
                        mark.get('date'), mark.get('label'), f'{SITE_URL}stories.html#{t["id"]}'))
        thread_stories += [(t['id'], k + 1, x) for k, x in enumerate(order)]

    # ---- write ----
    OUT.mkdir(parents=True, exist_ok=True)
    print('writing', OUT)
    res = []
    res.append(write_csv('tiers', [
        ('tier_id', 'string', 'Key used in stories.csv and items.csv'),
        ('label', 'string', 'The words every figure and slice uses for the tier'),
        ('short', 'string', 'Short name'),
        ('description', 'string', 'What the tier is and how far it can be trusted')], [
        ('reviewed', 'AI-reviewed against the page scans', 'AI-reviewed',
         'Read, grouped and reviewed printing by printing against the page scans by AI agents and AI-written scripts, under rules and a scan protocol the project set. '
         'Each printing carries its scan grade (faithful, minor errors, fact-changing) and, where cut, a crop of the scan.'),
        ('matched', 'matched by algorithm, not reviewed', 'matched',
         'Found by a fixed rule over shared runs of words in the machine transcriptions; not reviewed against the scans. An audit of 200 random matched stories '
         'found about one located passage in five (19% to 34%) with a misreading that changes a fact: read the scan before quoting.')]))
    res.append(write_csv('places', [
        ('place_id', 'string', 'Key'), ('name', 'string', 'Town'), ('state', 'string', 'State, as the catalogue abbreviates it'),
        ('label', 'string', 'Town and state'), ('lat', 'number', 'Latitude (WGS84)'), ('lon', 'number', 'Longitude (WGS84)'),
        ('region', 'string', 'The early republic\'s grouping of states used on the site')],
        [(k, *v) for k, v in sorted(places.items())]))
    res.append(write_csv('sources', [
        ('source_id', 'string', 'Library of Congress control number (LCCN) of the newspaper series'), ('name', 'string', 'Short name, as on the site'),
        ('title', 'string', 'Catalogue title'), ('place_id', 'string', 'Where it was printed', {'constraints': {'required': True}}),
        ('first_issue', 'date', 'Earliest surviving issue in this archive'), ('last_issue', 'date', 'Latest surviving issue in this archive'),
        ('issues', 'integer', 'Surviving issues and editions'), ('pages', 'integer', 'Surviving pages'),
        ('usable_pages', 'integer', 'Pages usable for analysis (not a second scan or an unreadable page)'),
        ('catalogue_url', 'string', 'The series at the Library of Congress')],
        [(l, p['name'], p['title'], slug(p['place']), by_paper[l][0][1], by_paper[l][-1][1], sum(r[2] for r in by_paper[l]), sum(r[3] for r in by_paper[l]),
          sum(r[4] for r in by_paper[l]), f'https://www.loc.gov/item/{l}/') for l, p in sorted(papers.items())]))
    res.append(write_csv('issues', [
        ('source_id', 'string', 'Newspaper'), ('date', 'date', 'Publication date (as printed, where a correction release dated it)'),
        ('issues', 'integer', 'Issues and editions surviving for this date'), ('pages', 'integer', 'Pages surviving'),
        ('usable_pages', 'integer', 'Pages usable for analysis')], issues))
    res.append(write_csv('topics', [
        ('topic_id', 'string', 'Topic of the frozen 24-topic model'), ('name', 'string', 'The site\'s name for it'),
        ('family', 'string', 'The family the site groups it in'), ('shown_in', 'string', 'The topic whose wedge shows it on the site, when not its own'),
        ('provisional', 'boolean', 'True when the topic was unstable across model restarts (agreement under 0.6)'),
        ('terms', 'string', 'Its three strongest words')],
        [(t['id'].split(':')[-1], t['label'], families[t['family']]['short'], None, str(t['provisional']).lower(), t['terms']) for t in topics]
        + [(k, 'Insolvent estates', families[[t['family'] for t in topics if t['id'].endswith(v)][0]]['short'], v, 'false', '') for k, v in FOLD.items()]))
    tid = [t['id'].split(':')[-1] for t in topics]
    res.append(write_csv('stories', [
        ('story_id', 'string', 'Key, as the site uses it (telescope.html?story=...)'), ('tier', 'string', 'reviewed or matched (tiers.csv)'),
        ('title', 'string', 'Title: the review\'s for AI-reviewed stories, the opening words for matched ones'),
        ('year', 'integer', 'Year of first printing in this archive'), ('first_date', 'date', 'First printing in this archive'),
        ('last_date', 'date', 'Last printing in this archive'), ('sources', 'integer', 'Newspapers that printed it'), ('items', 'integer', 'Printings'),
        ('first_source_id', 'string', 'Newspaper of the first printing'), ('first_place_id', 'string', 'Town of the first printing'),
        ('mean_lat', 'number', 'Mean latitude of the towns of the newspapers that printed it'),
        ('topic_id', 'string', 'Strongest topic (wedge) of its printings, T24 shown as T10'), ('topic_share', 'number', 'That topic\'s share of the story\'s topic mix'),
        ('topic2_id', 'string', 'Next strongest topic'), ('long_running', 'boolean', 'A text printed again and again over months (an advertisement, a notice)'),
        ('category', 'string', 'AI-reviewed stories: the review\'s category for its year'), ('site_url', 'string', 'The story in the sky')],
        [(s['id'], TIER[s['kind']], s['title'], s['year'], day(s['first']), day(s['last']), s['papers'], s['prints'], first_item[s['id']][3],
          slug(papers[first_item[s['id']][3]]['place']), s['lat'], tid[s['topic']] if s['topic'] >= 0 else None, s['tconf'] if s['topic'] >= 0 else None,
          tid[s['topic2']] if s['topic2'] >= 0 else None, str(bool(s['long'])).lower(), category_of.get(s['id']) if s['kind'] else None,
          f'{SITE_URL}telescope.html?story={quote(s["id"], safe="")}') for s in stars]))
    res.append(write_csv('items', [
        ('item_id', 'string', 'Key: a reviewed printing\'s id, or matched story id and sequence'), ('story_id', 'string', 'The story it belongs to'),
        ('tier', 'string', 'reviewed or matched'), ('source_id', 'string', 'Newspaper'), ('date', 'date', 'Publication date as printed'),
        ('filed_date', 'date', 'The date the archive files it under, when different'), ('edition', 'integer', 'Edition'), ('page', 'integer', 'Page number'),
        ('page_id', 'string', 'Page in the release'), ('issue_id', 'string', 'Issue in the release'),
        ('page_url', 'string', 'The page scan (PDF) at the Library of Congress'), ('issue_url', 'string', 'The issue at the Library of Congress'),
        ('check', 'string', 'reviewed: the scan grade (faithful, minor_errors, major_problem); matched: whether the passage is also in the page\'s other machine transcription'),
        ('crop_url', 'string', 'reviewed: a crop of the scan, on the site')],
        [it[:-1] for it in sorted(items, key=lambda it: (it[4], it[1], it[0]))]))
    res.append(write_csv('item_texts', [
        ('item_id', 'string', 'Printing (items.csv)'),
        ('excerpt', 'string', 'The passage as the machine transcription reads it, uncorrected. AI-reviewed printings carry their scan grade in items.csv; '
                              'matched ones are not reviewed (about one passage in five has a misreading that changes a fact)')],
        [(it[0], it[-1]) for it in sorted(items, key=lambda it: (it[4], it[1], it[0]))]))
    res.append(write_csv('same_story', [
        ('reviewed_story_id', 'string', 'An AI-reviewed story'), ('matched_story_id', 'string', 'The matched story that holds at least half of its printings: the same story found twice, drawn once as AI-reviewed'),
        ('matched_items', 'integer', 'Printings of the matched story')],
        [(sid, fid, len(matched_groups[fid]['members'])) for fid, sids in sorted(twins.items()) for sid in sids]))
    res.append(write_csv('text_mass', [
        ('source_id', 'string', 'Newspaper'), ('year', 'integer', 'Year'), ('pages', 'integer', 'Usable pages with text'), ('issues', 'integer', 'Issues with usable pages'),
        ('months', 'integer', 'Months with usable pages'), ('words', 'integer', 'Words in the machine transcription chosen for the page')],
        [(l, y, t[0], len(t[1]), len(t[2]), t[3]) for (l, y), t in sorted(text.items())]))
    res.append(write_csv('topic_mass', [
        ('source_id', 'string', 'Newspaper'), ('year', 'integer', 'Year'), ('topic_id', 'string', 'Topic of the model (T24 kept apart here)'),
        ('mass', 'number', 'Word equivalents the topic model gives the topic in that newspaper\'s pages of that year')],
        [(l, y, t, round(v, 3)) for (l, y), c in sorted(mass.items()) for t, v in sorted(c.items())]))
    res.append(write_csv('threads', [
        ('thread_id', 'string', 'Key, as on the site'), ('title', 'string', 'Short title'), ('one', 'string', 'The thread in one sentence (the site\'s)'),
        ('years', 'string', 'Years it covers'), ('window_from', 'date', 'Start of its chart\'s time window'), ('window_to', 'date', 'End of the window'),
        ('mark_date', 'date', 'A date its chart marks'), ('mark_label', 'string', 'The mark\'s words'), ('site_url', 'string', 'The thread on the site')], threads))
    res.append(write_csv('thread_stories', [
        ('thread_id', 'string', 'Thread'), ('order', 'integer', 'Order of first printing within the thread'), ('story_id', 'string', 'An AI-reviewed story the thread follows')],
        thread_stories))

    counts = {'sources': len(papers), 'places': len(places), 'issue_rows': len(issues), 'issues': manifest['counts']['issues'], 'pages': manifest['counts']['pages'],
              'usable_pages': manifest['counts']['eligible_pages'], 'stories': n, 'stories_reviewed': sum(1 for s in stars if s['kind']),
              'stories_matched': sum(1 for s in stars if not s['kind']), 'items': len(items), 'items_reviewed': n_rev, 'items_matched': len(items) - n_rev,
              'same_story_pairs': sum(len(v) for v in twins.values()), 'threads': len(threads), 'topics_shown': len(topics)}
    assert counts['stories_reviewed'] == 857 and counts['stories'] == 48406
    credit = load(ROOT / 'mcp/credit.json')
    pack = {
        'profile': 'tabular-data-package',
        'name': 'newspapers-1770-1810',
        'title': 'Newspaper Night Sky: American newspapers 1770-1810',
        'version': PACK_VERSION,
        'created': datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        'description': ('Every story the archive\'s newspapers printed in two or more papers, 1770-1810, with each printing, the newspapers and towns, '
                        'every surviving issue, and topic text mass. Two tiers of evidence, kept apart: AI-reviewed against the page scans, and matched by '
                        'algorithm, not reviewed. Observed facts only: who printed what, when and where; never who copied whom.'),
        'homepage': SITE_URL,
        'licenses': [credit['licence_data']],
        'sources': credit['upstream'],
        'contributors': [{'title': credit['credit_name'], 'role': 'author'}],
        'nightsky': {
            'format': 'Night Sky data pack', 'format_version': FORMAT_VERSION,
            'kind': 'publications',
            'time': {'start': '1770-01-01', 'end': '1810-12-31', 'grain': 'day', 'mass_grain': 'year'},
            'nouns': {'source': 'newspaper', 'sources': 'newspapers', 'item': 'printing', 'items': 'printings', 'issue': 'issue', 'story': 'story', 'place': 'town'},
            'tiers': ['reviewed', 'matched'],
            'thin_years': [1784, 1785, 1786],
            'map': {'lat': 38.5, 'about': "The Place view's map: longitude scaled by the cosine of this latitude, as the site draws it"},
            'counts': counts,
            'site': {'base': SITE_URL, 'story': 'telescope.html?story={story_id}', 'search': 'telescope.html?q={query}&years={years}&view=place&min=2&evidence=all',
                     'thread': 'stories.html#{thread_id}', 'year': 'telescope.html?years={year}'},
            'provenance': {
                'release': manifest['version'], 'release_manifest_sha256': load(ROOT / 'outputs/data_foundation/CURRENT.json')['manifest_sha256'],
                'dataset': 'RevolutionCrossroads/loc_chronicling_america_1770-1810', 'dataset_revision': manifest['dataset_revision'],
                'site_build_receipt_sha256': sha256(SITE / 'build_validation.json'),
                'site_files': {f: sha256(SITE / f) for f in ('telescope.json', 'years/index.json')},
                'threads_ledger_sha256': sha256(ROOT / 'work/stories.json'),
                'exporter': 'mcp/tools/export_pack.py'},
            'credit': {k: v for k, v in credit.items() if not k.startswith('_')},
        },
        'resources': res,
    }
    for r in pack['resources']:
        key = {'tiers': ['tier_id'], 'places': ['place_id'], 'sources': ['source_id'], 'issues': ['source_id', 'date'], 'topics': ['topic_id'],
               'stories': ['story_id'], 'items': ['item_id'], 'item_texts': ['item_id'], 'threads': ['thread_id'], 'thread_stories': ['thread_id', 'order'],
               'text_mass': ['source_id', 'year'], 'topic_mass': ['source_id', 'year', 'topic_id'], 'same_story': ['reviewed_story_id']}[r['name']]
        r['schema']['primaryKey'] = key
    (OUT / 'datapack.json').write_text(json.dumps(pack, ensure_ascii=False, indent=1), encoding='utf8')
    # For people: what the pack is, how to credit it, and its licence.
    tables = '\n'.join(f'| `{r["path"]}` | {r["rows"]:,} | {", ".join(f["name"] for f in r["schema"]["fields"][:6])}{", ..." if len(r["schema"]["fields"]) > 6 else ""} |'
                       for r in pack['resources'])
    (OUT / 'README.md').write_text(
        f'# {pack["title"]}\n\n{pack["description"]}\n\n'
        f'A Night Sky data pack, format {FORMAT_VERSION} (see the kit\'s FORMAT.md), version {PACK_VERSION}, made from data release v{manifest["version"]} '
        f'of {pack["homepage"]}. {counts["sources"]} newspapers, {counts["issues"]:,} issues, {counts["pages"]:,} pages ({counts["usable_pages"]:,} usable); '
        f'{counts["stories"]:,} stories ({counts["stories_reviewed"]:,} AI-reviewed against the page scans, {counts["stories_matched"]:,} matched by algorithm, not reviewed) '
        f'with {counts["items"]:,} printings.\n\n| File | Rows | Columns |\n|---|---|---|\n{tables}\n\n'
        '`datapack.json` describes every column. Dates are ISO 8601; a date with no row in `issues.csv` is a gap in the archive, not silence.\n\n'
        f'## Credit\n\n{credit["line"]}\n\n{credit["terms"]}\n\nTo cite: {credit["cite"].replace("{figure_or_slice}", "data pack").replace("{date}", datetime.date.today().isoformat()).replace("{release}", manifest["version"])}\n',
        encoding='utf8')
    (OUT / 'CREDIT.txt').write_text(f'{credit["line"]}\n{credit["data_line"]}\n\n{credit["terms"]}\n', encoding='utf8')
    (OUT / 'LICENSE-DATA.md').write_text((ROOT / 'mcp/LICENSE-DATA.md').read_text(encoding='utf8'), encoding='utf8')
    print(json.dumps(counts, indent=1))


if __name__ == '__main__':
    main()
