"""Phase 3: build a Night Sky data pack from someone's own tables, and check any pack.

    build(SRC, OUT)  SRC holds nightsky.json (the settings: name, title, credit, nouns, ...) and the tables as CSV files
                     (in SRC or SRC/data). The builder fills every derived column (a story's first date, its number of
                     sources, ...), checks everything, and writes a complete pack to OUT. SRC is never changed.
    check(PACK)      checks a built pack (datapack.json and its tables), this archive's own included.

Both return a Report: errors (the pack cannot be used until they are fixed) and warnings (it can, but read them), each
in plain words with the file and row, so that a person or their AI can fix the data. GUIDE-FOR-AI.md explains the shape."""
import csv, datetime, hashlib, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

from . import __version__
from .schema import DEFAULT_NOUNS, TABLES, TIER_IDS, fields

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


class Report:
    def __init__(self):
        self.errors, self.warnings, self.notes = [], [], []
        self._seen = Counter()

    def error(self, kind, text):
        self._seen[('e', kind)] += 1
        if self._seen[('e', kind)] <= 5: self.errors.append(text)
        elif self._seen[('e', kind)] == 6: self.errors.append(f'(more of the same kind: {kind}; fix the first ones and check again)')

    def warn(self, kind, text):
        self._seen[('w', kind)] += 1
        if self._seen[('w', kind)] <= 3: self.warnings.append(text)

    @property
    def ok(self): return not self.errors

    def text(self):
        out = ['The pack can be used.' if self.ok else f'The pack cannot be used yet: {sum(n for (t, _), n in self._seen.items() if t == "e")} problems to fix.']
        if self.errors: out += ['', 'Fix these:'] + [f'- {e}' for e in self.errors]
        if self.warnings: out += ['', 'Read these (they do not stop it):'] + [f'- {w}' for w in self.warnings]
        if self.notes: out += [''] + self.notes
        return '\n'.join(out)


def _read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f)
        return [h.strip() for h in (r.fieldnames or [])], [{k.strip(): (v or '').strip() for k, v in row.items() if k} for row in r]


def _parse(kind, v):
    if v == '': return None
    if kind == 'integer': return int(float(v)) if re.fullmatch(r'-?\d+(\.0+)?', v) else _bad
    if kind == 'number':
        try: return float(v)
        except ValueError: return _bad
    if kind == 'boolean':
        b = {'true': True, 'false': False, 'yes': True, 'no': False, '1': True, '0': False}.get(v.lower())
        return _bad if b is None else b
    if kind == 'date':
        if not DATE.match(v): return _bad
        try: datetime.date.fromisoformat(v); return v
        except ValueError: return _bad
    return v


_bad = object()


def load_tables(folder, report, built=False):
    """Read every table the format knows from folder (or folder/data), typed, with its rows numbered as in the file."""
    folder = Path(folder)
    base = folder / 'data' if (folder / 'data').is_dir() else folder
    tables, extra = {}, {}
    for name, spec in TABLES.items():
        path = base / f'{name}.csv'
        if not path.exists():
            if spec['need'] == 'required' and not (name == 'tiers' and not built): report.error(f'missing-{name}', f'{name}.csv is missing: every pack needs it (GUIDE-FOR-AI.md, "{name}").')
            continue
        head, rows = _read(path)
        cols = spec['columns']
        for c, (t, need, _) in cols.items():
            if need == 'required' and c not in head: report.error(f'col-{name}-{c}', f'{name}.csv has no column "{c}" ({cols[c][2]}).')
        extra[name] = [h for h in head if h not in cols]
        if extra[name] and not built: report.warn(f'extra-{name}', f'{name}.csv has columns the format does not know ({", ".join(extra[name][:6])}): they are kept, and the kit leaves them aside.')
        typed = []
        for n, row in enumerate(rows, 2):
            out = {}
            for c, v in row.items():
                if c in cols:
                    p = _parse(cols[c][0], v)
                    if p is _bad: report.error(f'type-{name}-{c}', f'{name}.csv row {n}: "{c}" is "{v[:40]}", not a {cols[c][0]}' + (' (write dates as YYYY-MM-DD)' if cols[c][0] == 'date' else '') + '.'); p = None
                    if p is None and cols[c][1] == 'required' and v == '': report.error(f'empty-{name}-{c}', f'{name}.csv row {n}: "{c}" is empty, and it is required.')
                    out[c] = p
                else:
                    out[c] = v
            out['_row'] = n
            typed.append(out)
        tables[name] = typed
    return tables, extra


def _index(rows, key, name, report):
    idx = {}
    for r in rows:
        k = tuple(r.get(c) for c in key)
        if None in k: continue
        if k in idx: report.error(f'dup-{name}', f'{name}.csv row {r["_row"]}: {", ".join(key)} {"/".join(map(str, k))} appears twice (first in row {idx[k]["_row"]}).')
        else: idx[k] = r
    return idx


def derive(t, report, coverage_from_items=False):
    """Fill the derived columns from the other tables. Returns the basis of the coverage: 'issues' or 'items'."""
    stories, items, sources, places = t.get('stories', []), t.get('items', []), t.get('sources', []), t.get('places', [])
    story_of = {s['story_id']: s for s in stories if s.get('story_id')}
    src_of = {s['source_id']: s for s in sources if s.get('source_id')}
    place_of = {p['place_id']: p for p in places if p.get('place_id')}
    for it in items:
        s = story_of.get(it.get('story_id'))
        if s and not it.get('tier'): it['tier'] = s.get('tier')
    basis = 'issues'
    if coverage_from_items and not t.get('issues'):
        t['issues'] = [{'source_id': k[0], 'date': k[1], 'issues': 1, '_row': 0} for k in sorted({(i['source_id'], i['date']) for i in items if i.get('source_id') and i.get('date')})]
        basis = 'items'
        report.warn('coverage-items', 'No issues.csv: the coverage was made from the items themselves, so a date with no item cannot be told from a date that was not '
                                      'collected. Every delivery will say so. Give issues.csv (every date that was collected, item or not) for real coverage.')
    for r in t.get('issues', []):
        if r.get('issues') is None: r['issues'] = 1
    by_story = defaultdict(list)
    for it in items:
        if it.get('story_id') in story_of and it.get('date'): by_story[it['story_id']].append(it)
    for sid, s in story_of.items():
        its = sorted(by_story.get(sid, []), key=lambda i: (i['date'], str(i.get('item_id'))))
        if not its: continue
        first = its[0]; srcs = sorted({i['source_id'] for i in its if i.get('source_id') in src_of})
        lats = [place_of[src_of[x]['place_id']]['lat'] for x in srcs if src_of[x].get('place_id') in place_of and place_of[src_of[x]['place_id']].get('lat') is not None]
        fill = {'first_date': first['date'], 'last_date': its[-1]['date'], 'year': int(first['date'][:4]), 'items': len(its), 'sources': len(srcs),
                'first_source_id': first.get('source_id'), 'first_place_id': (src_of.get(first.get('source_id')) or {}).get('place_id'),
                'mean_lat': round(sum(lats) / len(lats), 3) if lats else None}
        for k, v in fill.items():
            if s.get(k) in (None, ''): s[k] = v
        if s.get('long_running') is None: s['long_running'] = False
    iss = defaultdict(list)
    for r in t.get('issues', []):
        if r.get('date'): iss[r.get('source_id')].append(r)
    for sid, s in src_of.items():
        rows = sorted(iss.get(sid, []), key=lambda r: r['date'])
        if rows:
            for k, v in (('first_issue', rows[0]['date']), ('last_issue', rows[-1]['date']), ('issues', sum(r.get('issues') or 1 for r in rows))):
                if s.get(k) in (None, ''): s[k] = v
    return basis


def check_tables(t, settings, report, built=False):
    tiers = _index(t.get('tiers', []), ['tier_id'], 'tiers', report)
    for (tid,), r in tiers.items():
        if tid not in TIER_IDS: report.error('tier-id', f'tiers.csv row {r["_row"]}: tier_id "{tid}" must be "reviewed" or "matched" (the two roles; the words shown are your label).')
    places = _index(t.get('places', []), ['place_id'], 'places', report)
    for r in places.values():
        if r.get('lat') is not None and not -90 <= r['lat'] <= 90: report.error('lat', f'places.csv row {r["_row"]}: lat {r["lat"]} is not a latitude.')
        if r.get('lon') is not None and not -180 <= r['lon'] <= 180: report.error('lon', f'places.csv row {r["_row"]}: lon {r["lon"]} is not a longitude.')
    regions = sorted({r.get('region') for r in places.values() if r.get('region')})
    if len(regions) > 3:
        report.warn('regions', f'{len(regions)} regions ({", ".join(regions[:6])}): only three colours stay apart when every star can sit beside every other, so the '
                               'sky colours the first three by region and leaves the others in the tier colours. Merge regions into three if you want all coloured.')
    sources = _index(t.get('sources', []), ['source_id'], 'sources', report)
    for r in sources.values():
        if r.get('place_id') and (r['place_id'],) not in places: report.error('src-place', f'sources.csv row {r["_row"]}: place_id "{r["place_id"]}" is not in places.csv.')
    issues = _index(t.get('issues', []), ['source_id', 'date'], 'issues', report)
    for r in issues.values():
        if (r.get('source_id'),) not in sources: report.error('iss-src', f'issues.csv row {r["_row"]}: source_id "{r.get("source_id")}" is not in sources.csv.')
    stories = _index(t.get('stories', []), ['story_id'], 'stories', report)
    for r in stories.values():
        if r.get('tier') and (r['tier'],) not in tiers: report.error('story-tier', f'stories.csv row {r["_row"]}: tier "{r["tier"]}" is not in tiers.csv.')
    items = _index(t.get('items', []), ['item_id'], 'items', report)
    has_item, missing_cov = set(), 0
    for r in items.values():
        s = stories.get((r.get('story_id'),))
        if not s: report.error('item-story', f'items.csv row {r["_row"]}: story_id "{r.get("story_id")}" is not in stories.csv.'); continue
        has_item.add(r['story_id'])
        if (r.get('source_id'),) not in sources: report.error('item-src', f'items.csv row {r["_row"]}: source_id "{r.get("source_id")}" is not in sources.csv.')
        if r.get('tier') and s.get('tier') and r['tier'] != s['tier']:
            report.error('item-tier', f'items.csv row {r["_row"]}: its tier "{r["tier"]}" is not its story\'s ("{s["tier"]}"). A story and its items share one tier.')
        if r.get('date') and (r.get('source_id'), r['date']) not in issues:
            missing_cov += 1
            report.error('item-coverage', f'items.csv row {r["_row"]}: {r.get("source_id")} on {r["date"]} has no row in issues.csv. The coverage must include '
                                          'every date an item was published (add the issue), or the sky would show items from issues that do not survive.')
    for (sid,), s in stories.items():
        if sid not in has_item: report.error('story-empty', f'stories.csv row {s["_row"]}: story "{sid}" has no item in items.csv.')
        if built:
            for k in ('first_date', 'sources', 'items', 'first_place_id'):
                if s.get(k) in (None, ''): report.error(f'story-{k}', f'stories.csv row {s["_row"]}: "{k}" is empty (the builder fills it).')
    if 'topics' in t:
        topics = _index(t['topics'], ['topic_id'], 'topics', report)
        for (sid,), s in stories.items():
            for k in ('topic_id', 'topic2_id'):
                if s.get(k) and (s[k],) not in topics: report.error('story-topic', f'stories.csv row {s["_row"]}: {k} "{s[k]}" is not in topics.csv.')
        fams = {r.get('family') for r in topics.values()}
        if len(fams) > 12: report.warn('families', f'{len(fams)} families of topics: the ring of topics reads best with seven or fewer.')
    elif any(s.get('topic_id') for s in stories.values()):
        report.error('no-topics', 'stories.csv gives topic_id, but there is no topics.csv to name the topics.')
    if 'thread_stories' in t:
        threads = _index(t.get('threads', []), ['thread_id'], 'threads', report)
        for r in t['thread_stories']:
            if (r.get('thread_id'),) not in threads: report.error('ts-thread', f'thread_stories.csv row {r["_row"]}: thread "{r.get("thread_id")}" is not in threads.csv.')
            if (r.get('story_id'),) not in stories: report.error('ts-story', f'thread_stories.csv row {r["_row"]}: story "{r.get("story_id")}" is not in stories.csv.')
    credit = (settings or {}).get('credit') or {}
    if not credit.get('project'): report.error('credit', 'The credit has no "project": name the collection, so every delivery can be credited (nightsky.json, "credit").')
    if not credit.get('credit_name'): report.warn('credit-name', 'The credit names no person or group ("credit_name"): deliveries will credit the project only.')
    if not (settings or {}).get('licenses') and not credit.get('licence_short'): report.warn('licence', 'No licence is named: say what others may do with what is made from this data.')
    if not (settings or {}).get('sources'): report.warn('upstream', 'No upstream sources are named ("sources" in nightsky.json): name where the data came from, so deliveries can credit it.')
    report.notes.append(f'Checked: {len(sources)} sources, {len(issues):,} issues, {len(places)} places, {len(stories):,} stories, {len(items):,} items'
                        + (f'; {missing_cov:,} items have no surviving issue' if missing_cov else '') + '.')
    return report


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def build(src, out, coverage_from_items=False):
    """Build a pack from SRC into OUT. Returns (report, OUT or None)."""
    src, out, report = Path(src), Path(out), Report()
    sfile = src / 'nightsky.json'
    if not sfile.exists():
        report.error('settings', f'{sfile} is missing: it names the collection, its credit and its words (GUIDE-FOR-AI.md, "nightsky.json").')
        return report, None
    try: settings = json.loads(sfile.read_text(encoding='utf-8-sig'))
    except json.JSONDecodeError as e:
        report.error('settings', f'nightsky.json is not valid JSON: {e}'); return report, None
    t, extra = load_tables(src, report)
    if 'tiers' not in t and settings.get('tiers'):
        t['tiers'] = [{**r, '_row': k + 1} for k, r in enumerate(settings['tiers'])]
    if 'tiers' not in t: report.error('missing-tiers', 'No tiers: give tiers.csv or "tiers" in nightsky.json (reviewed and/or matched, with the words to show).')
    if report.errors: return report, None
    basis = derive(t, report, coverage_from_items)
    check_tables(t, settings, report, built=True)
    if report.errors: return report, None
    name = re.sub(r'[^a-z0-9-]+', '-', str(settings.get('name') or src.name).lower()).strip('-') or 'my-pack'
    (out / 'data').mkdir(parents=True, exist_ok=True)
    resources, dates = [], [i['date'] for i in t['items'] if i.get('date')]
    for tname, rows in t.items():
        cols = [c for c in TABLES[tname]['columns']] + extra.get(tname, [])
        path = out / 'data' / f'{tname}.csv'
        with open(path, 'w', encoding='utf8', newline='') as f:
            w = csv.writer(f, lineterminator='\n'); w.writerow(cols)
            for r in rows:
                w.writerow(['' if r.get(c) is None else (str(r[c]).lower() if isinstance(r.get(c), bool) else r[c]) for c in cols])
        schema = {'fields': fields(tname) + [{'name': c, 'type': 'string', 'description': 'Kept from the source tables'} for c in extra.get(tname, [])],
                  'primaryKey': TABLES[tname]['key']}
        resources.append({'name': tname, 'path': f'data/{tname}.csv', 'profile': 'tabular-data-resource', 'format': 'csv', 'mediatype': 'text/csv', 'encoding': 'utf-8',
                          'bytes': path.stat().st_size, 'hash': 'sha256:' + _sha(path), 'rows': len(rows), 'schema': schema})
    credit = dict(settings.get('credit') or {})
    credit.setdefault('line', ' · '.join(x for x in (credit.get('project'), credit.get('site_short') or credit.get('site'), credit.get('credit_name'), credit.get('licence_short')) if x))
    credit.setdefault('data_line', 'Data: ' + '; '.join(u.get('publisher') or u.get('title', '') for u in settings.get('sources') or []) if settings.get('sources') else '')
    credit.setdefault('terms', 'When you publish anything made with this data, credit it as below.')
    credit.setdefault('cite', f'{credit.get("credit_name", "")}. {credit["project"]} ({{figure_or_slice}}, made {{date}}).'.strip('. ') + '.')
    credit['upstream'] = settings.get('sources') or []
    stories = t['stories']
    counts = {'sources': len(t['sources']), 'places': len(t['places']), 'issue_rows': len(t['issues']), 'issues': sum(r.get('issues') or 1 for r in t['issues']),
              'pages': sum(r.get('pages') or 0 for r in t['issues']), 'usable_pages': sum(r.get('usable_pages') or 0 for r in t['issues']),
              'stories': len(stories), 'stories_reviewed': sum(1 for s in stories if s['tier'] == 'reviewed'), 'stories_matched': sum(1 for s in stories if s['tier'] == 'matched'),
              'items': len(t['items']), 'items_reviewed': sum(1 for i in t['items'] if i.get('tier') == 'reviewed'), 'items_matched': sum(1 for i in t['items'] if i.get('tier') == 'matched')}
    pack = {
        'profile': 'tabular-data-package', 'name': name, 'title': settings.get('title') or name, 'version': settings.get('version') or '0.1.0',
        'created': datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(), 'description': settings.get('description') or '',
        'homepage': settings.get('homepage') or credit.get('site') or '', 'licenses': settings.get('licenses') or ([{'name': credit['licence_short']}] if credit.get('licence_short') else []),
        'sources': settings.get('sources') or [], 'contributors': [{'title': credit['credit_name'], 'role': 'author'}] if credit.get('credit_name') else [],
        'nightsky': {'format': 'Night Sky data pack', 'format_version': '0.1', 'kind': settings.get('kind') or 'publications',
                     'time': {'start': (settings.get('time') or {}).get('start') or min(dates), 'end': (settings.get('time') or {}).get('end') or max(dates), 'grain': 'day', 'mass_grain': 'year'},
                     'nouns': {**DEFAULT_NOUNS, **(settings.get('nouns') or {})}, 'tiers': sorted({s['tier'] for s in stories}), 'thin_years': settings.get('thin_years') or [],
                     'map': settings.get('map') or {}, 'counts': counts, 'site': settings.get('site') or {}, 'display': settings.get('display') or {}, 'credit': credit,
                     'provenance': {'built_by': f'Night Sky kit {__version__}', 'built': datetime.date.today().isoformat(), 'from': src.name, 'coverage_basis': basis}},
        'resources': resources}
    (out / 'datapack.json').write_text(json.dumps(pack, ensure_ascii=False, indent=1), encoding='utf8')
    (out / 'CREDIT.txt').write_text(f'{credit["line"]}\n{credit.get("data_line", "")}\n\n{credit["terms"]}\n', encoding='utf8')
    nouns = pack['nightsky']['nouns']
    (out / 'README.md').write_text(f'# {pack["title"]}\n\n{pack["description"]}\n\nA Night Sky data pack (format 0.1), built {datetime.date.today().isoformat()} by the Night Sky kit from `{src.name}`: '
                                   f'{counts["sources"]} {nouns["sources"]}, {counts["stories"]:,} {nouns.get("stories", "stories")} ({counts["stories_reviewed"]:,} reviewed, '
                                   f'{counts["stories_matched"]:,} matched), {counts["items"]:,} {nouns["items"]}.'
                                   + (' Its coverage was made from the items themselves: a date with no item cannot be told from a date that was not collected.' if basis == 'items' else '')
                                   + f'\n\n## Credit\n\n{credit["line"]}\n\n{credit["terms"]}\n', encoding='utf8')
    report.notes.append(f'Built: {out}')
    return report, out


def check(folder):
    """Check a built pack: datapack.json, each table's hash, and every rule of the format."""
    folder, report = Path(folder), Report()
    dp = folder / 'datapack.json'
    if not dp.exists(): report.error('datapack', f'{dp} is missing: build the pack first (python -m nightsky build).'); return report
    meta = json.loads(dp.read_text(encoding='utf8'))
    ns = meta.get('nightsky') or {}
    if ns.get('format') != 'Night Sky data pack': report.error('format', 'datapack.json has no "nightsky" block naming the format.')
    if str(ns.get('format_version')) not in ('0.1',): report.warn('version', f'format version {ns.get("format_version")}: this kit reads 0.1.')
    for r in meta.get('resources', []):
        p = folder / r['path']
        if not p.exists(): report.error('file', f'{r["path"]} is listed in datapack.json but missing.'); continue
        if r.get('hash', '').startswith('sha256:') and _sha(p) != r['hash'][7:]: report.error('hash', f'{r["path"]} has changed since datapack.json was written: build the pack again.')
    t, _ = load_tables(folder, report, built=True)
    check_tables(t, {'credit': ns.get('credit'), 'licenses': meta.get('licenses'), 'sources': meta.get('sources')}, report, built=True)
    return report
