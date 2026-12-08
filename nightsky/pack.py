"""Open a Night Sky data pack and query it.

A pack is a folder with datapack.json (a Frictionless tabular data package with a 'nightsky' block) and CSV files.
The first time a pack is opened, its tables are loaded into a SQLite file in .cache/ (in the kit's folder) (made again whenever
datapack.json changes); the pack itself is never written to."""
import csv, hashlib, json, re, sqlite3, sys
from pathlib import Path

from . import HOME

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
TYPES = {'integer': 'INTEGER', 'number': 'REAL', 'boolean': 'INTEGER', 'date': 'TEXT', 'string': 'TEXT'}
REQUIRED = {'tiers', 'places', 'sources', 'issues', 'stories', 'items'}   # what every pack has; the rest is optional
INDEXES = {'items': ['story_id', 'source_id, date'], 'issues': ['date'], 'stories': ['first_date', 'tier'], 'topic_mass': ['topic_id'],
           'thread_stories': ['story_id']}


def fold(text):
    """The site's search text (work/build_pulse_explorer.py): spaces collapsed, long s as s, lower case."""
    return re.sub(r'\s+', ' ', (text or '').replace('ſ', 's')).lower().strip()


class Pack:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        raw = (self.dir / 'datapack.json').read_bytes()
        self.meta = json.loads(raw)
        ns = self.meta.get('nightsky') or {}
        if ns.get('format') != 'Night Sky data pack':
            raise ValueError(f'{self.dir} is not a Night Sky data pack (datapack.json has no nightsky block)')
        self.ns = ns
        self.resources = {r['name']: r for r in self.meta['resources']}
        missing = REQUIRED - set(self.resources)
        if missing: raise ValueError(f'the pack lacks {", ".join(sorted(missing))}')
        cache = HOME / '.cache'
        cache.mkdir(exist_ok=True)
        self.db_path = cache / f'{self.meta["name"]}-{hashlib.sha256(raw).hexdigest()[:12]}.sqlite'
        if not self.db_path.exists():
            self._index()
        self.db = sqlite3.connect(f'file:{self.db_path.as_posix()}?mode=ro', uri=True, check_same_thread=False)
        self.db.row_factory = sqlite3.Row

    # ---- loading ----
    def _index(self):
        tmp = self.db_path.with_suffix('.tmp')
        tmp.unlink(missing_ok=True)
        db = sqlite3.connect(tmp)
        for name, r in self.resources.items():
            fields = r['schema']['fields']
            cols = ', '.join(f'"{f["name"]}" {TYPES.get(f["type"], "TEXT")}' for f in fields)
            key = r['schema'].get('primaryKey')
            db.execute(f'CREATE TABLE "{name}" ({cols}{", PRIMARY KEY (" + ", ".join(f'"{k}"' for k in key) + ")" if key else ""})')
            conv = [self._conv(f['type']) for f in fields]
            with open(self.dir / r['path'], encoding='utf8', newline='') as f:
                rows = csv.reader(f)
                head = next(rows)
                assert head == [f['name'] for f in fields], f'{r["path"]}: columns differ from datapack.json'
                db.executemany(f'INSERT INTO "{name}" VALUES ({", ".join("?" * len(fields))})',
                               ([c(v) for c, v in zip(conv, row)] for row in rows))
            for ix in INDEXES.get(name, []):
                db.execute(f'CREATE INDEX "{name}_{re.sub(r"[^a-z]", "_", ix)}" ON "{name}" ({ix})')
        # search text: the title and the opening words of the first printing, as the site searches
        db.execute('ALTER TABLE stories ADD COLUMN search TEXT')
        first = {}
        if 'item_texts' in self.resources:
            for sid, text in db.execute('SELECT i.story_id, t.excerpt FROM items i JOIN item_texts t USING (item_id) ORDER BY i.date DESC, i.item_id DESC'):
                first[sid] = text
        db.executemany('UPDATE stories SET search=? WHERE story_id=?',
                       [(fold(title + ' ' + (first.get(sid) or '')), sid) for sid, title in db.execute('SELECT story_id, title FROM stories').fetchall()])
        db.commit(); db.close()
        tmp.replace(self.db_path)
        for old in self.db_path.parent.glob(f'{self.meta["name"]}-*.sqlite'):   # an index of an older datapack.json
            if old != self.db_path:
                try: old.unlink()
                except OSError: pass

    @staticmethod
    def _conv(kind):
        if kind == 'integer': return lambda v: int(v) if v != '' else None
        if kind == 'number': return lambda v: float(v) if v != '' else None
        if kind == 'boolean': return lambda v: {'true': 1, 'false': 0}.get(v.lower()) if v != '' else None
        return lambda v: v if v != '' else None

    # ---- queries ----
    def q(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def one(self, sql, *args):
        r = self.db.execute(sql, args).fetchone()
        return dict(r) if r else None

    def has(self, name):
        return name in self.resources

    def tiers(self):
        return {t['tier_id']: t for t in self.q('SELECT * FROM tiers')}

    def noun(self, key):
        return (self.ns.get('nouns') or {}).get(key, key)

    def story_link(self, story_id):
        from urllib.parse import quote
        site = self.ns.get('site') or {}
        return site.get('base', '') + site.get('story', '').replace('{story_id}', quote(story_id, safe='')) if site.get('story') else None

    def search(self, query, years=None, tier=None, min_sources=2, limit=20, include_long=False):
        """The Telescope's search rule: commas separate alternatives; the words of one alternative must all appear, each
        at the start of a word; "quotes" keep a phrase. Returns stories, widest first."""
        groups = []
        for part in re.split(r'\s*,\s*', query.lower()):      # as work/findings_parts.search, the Telescope's rule
            terms = [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', part)]
            if terms: groups.append([re.compile(r'(^|[^a-z])' + re.escape(t).replace(r'\ ', r'[\s-]+')) for t in terms])
        if not groups: return [], 0
        sql, args = 'SELECT * FROM stories WHERE sources >= ?', [min_sources]
        if years: sql += ' AND year BETWEEN ? AND ?'; args += list(years)
        if tier: sql += ' AND tier = ?'; args.append(tier)
        if not include_long: sql += ' AND long_running = 0'
        hits = [r for r in self.q(sql, *args) if any(all(rx.search(r['search'] or '') for rx in g) for g in groups)]
        hits.sort(key=lambda r: (-r['sources'], r['tier'] != 'reviewed', r['first_date']))
        return hits[:limit], len(hits)


_open = {}


def open_pack(folder):
    folder = str(Path(folder).resolve())
    if folder not in _open: _open[folder] = Pack(folder)
    return _open[folder]
