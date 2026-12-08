"""What a figure or a slice shows, computed from a pack. Observed facts only: who printed what, when and where, and how
much of the archive survives beside every count. Nothing here says who copied whom."""
import datetime, math, random, statistics

D = datetime.date.fromisoformat


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    return 6371 * 2 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))


def thin_years(pack):
    return set(pack.ns.get('thin_years') or [])


# ---- coverage ----
def coverage_years(pack, y0=None, y1=None):
    """Per year: newspapers with a surviving issue, issues, pages, usable pages, and the stories first printed that year."""
    rows = {int(r['y']): r for r in pack.q('SELECT substr(date,1,4) y, COUNT(DISTINCT source_id) sources, COALESCE(SUM(issues), COUNT(*)) issues, COALESCE(SUM(pages), 0) pages, '
                                          'COALESCE(SUM(usable_pages), 0) usable_pages FROM issues GROUP BY y')}
    st = {}
    for r in pack.q('SELECT year, tier, COUNT(*) n FROM stories GROUP BY year, tier'):
        st.setdefault(r['year'], {})[r['tier']] = r['n']
    years = sorted(rows)
    y0, y1 = y0 or years[0], y1 or years[-1]
    thin = thin_years(pack)
    return [{'year': y, 'sources': rows.get(y, {}).get('sources', 0), 'issues': rows.get(y, {}).get('issues', 0), 'pages': rows.get(y, {}).get('pages', 0),
             'usable_pages': rows.get(y, {}).get('usable_pages', 0), 'stories_reviewed': st.get(y, {}).get('reviewed', 0),
             'stories_matched': st.get(y, {}).get('matched', 0), 'thin': y in thin} for y in range(y0, y1 + 1)]


def window_issues(pack, start, end):
    """Each newspaper's surviving issue dates between start and end (inclusive)."""
    out = {}
    for r in pack.q('SELECT source_id, date FROM issues WHERE date BETWEEN ? AND ? ORDER BY date', start, end):
        out.setdefault(r['source_id'], []).append(r['date'])
    return out


# ---- a story: its printings by town and date ----
def story_spread(pack, story_id, pad_days=7):
    s = pack.one('SELECT * FROM stories WHERE story_id = ?', story_id)
    if not s: raise KeyError(f'no story {story_id!r}: use find_stories')
    items = pack.q('SELECT i.*, src.name AS source_name, src.title AS source_title, p.place_id, p.name AS town, p.state, p.label AS place, p.lat, p.lon '
                   'FROM items i JOIN sources src USING (source_id) JOIN places p ON p.place_id = src.place_id WHERE i.story_id = ? ORDER BY i.date, i.item_id', story_id)
    texts = {r['item_id']: r['excerpt'] for r in pack.q('SELECT t.item_id, t.excerpt FROM item_texts t JOIN items i USING (item_id) WHERE i.story_id = ?', story_id)} if pack.has('item_texts') else {}
    first = items[0]
    d0 = D(first['date'])
    start = (d0 - datetime.timedelta(days=pad_days)).isoformat()
    end = (D(items[-1]['date']) + datetime.timedelta(days=pad_days)).isoformat()
    for it in items:
        it['km'] = round(km((first['lat'], first['lon']), (it['lat'], it['lon'])))
        it['days_after_first'] = (D(it['date']) - d0).days
        it['weekday'] = D(it['date']).strftime('%A')
        it['excerpt'] = texts.get(it['item_id'])
    alive = window_issues(pack, start, end)
    srcs = {r['source_id']: r for r in pack.q('SELECT src.source_id, src.name, p.place_id, p.name AS town, p.state, p.lat, p.lon FROM sources src JOIN places p USING (place_id)')}
    towns = {}
    for it in items:
        t = towns.setdefault(it['place_id'], {'place_id': it['place_id'], 'town': it['town'], 'state': it['state'], 'km': it['km'], 'items': [], 'printed_by': set(), 'alive': set(), 'issue_dates': set()})
        t['items'].append(it); t['printed_by'].add(it['source_id'])
    for sid, dates in alive.items():
        src = srcs[sid]
        t = towns.setdefault(src['place_id'], {'place_id': src['place_id'], 'town': src['town'], 'state': src['state'],
                                               'km': round(km((first['lat'], first['lon']), (src['lat'], src['lon']))), 'items': [], 'printed_by': set(), 'alive': set(), 'issue_dates': set()})
        t['alive'].add(sid); t['issue_dates'].update(dates)
    rows = sorted((t for t in towns.values() if t['items']), key=lambda t: (t['km'], t['items'][0]['date']))
    silent = sorted((t for t in towns.values() if not t['items']), key=lambda t: t['km'])
    alive_sources = set(alive)
    return {'story': s, 'items': items, 'first': first, 'window': (start, end), 'towns': rows, 'silent': silent,
            'coverage': {'sources_alive': len(alive_sources), 'sources_printing': len({it['source_id'] for it in items}),
                         'printing_without_issue_row': sorted({it['source_id'] for it in items} - alive_sources),
                         'issues_alive': sum(len(v) for v in alive.values()), 'towns_alive': len({srcs[x]['place_id'] for x in alive_sources})}}


# ---- a topic's share of the text, in three weightings ----
def find_topic(pack, text):
    if not pack.has('topic_mass'): raise KeyError('this pack has no topic text mass')
    topics = pack.q('SELECT * FROM topics')
    t = (text or '').strip().lower()
    hit = ([x for x in topics if x['topic_id'].lower() == t] or [x for x in topics if x['name'].lower() == t]
           or [x for x in topics if t and t in x['name'].lower()])
    shown = [x for x in hit if not x['shown_in']] or hit
    if not shown: raise KeyError(f'no topic {text!r}. Topics: ' + '; '.join(f'{x["topic_id"]} {x["name"]}' for x in topics if not x['shown_in']))
    top = shown[0]
    if top['shown_in']: top = next(x for x in topics if x['topic_id'] == top['shown_in'])
    ids = [top['topic_id']] + [x['topic_id'] for x in topics if x['shown_in'] == top['topic_id']]
    return top, ids


def topic_share(pack, text, y0=None, y1=None, min_issues=24, min_months=9):
    """A topic's share of all words, each year: collection-weighted (all pages pooled), equal-newspaper (each paper's share,
    averaged), and matched-newspaper (from one year to the next, only the papers well covered in both: min_issues issues
    in min_months months or more each year), as the first study counted them (work/aggregate_research_review.py)."""
    top, ids = find_topic(pack, text)
    marks = ','.join('?' * len(ids))
    mass = {}
    for r in pack.q(f'SELECT source_id, year, SUM(mass) m FROM topic_mass WHERE topic_id IN ({marks}) GROUP BY source_id, year', *ids):
        mass[(r['source_id'], r['year'])] = r['m']
    text_rows = pack.q('SELECT * FROM text_mass')
    by_year = {}
    for r in text_rows:
        if r['words'] > 0: by_year.setdefault(r['year'], []).append(r)
    years = sorted(by_year)
    y0, y1 = y0 or years[0], y1 or years[-1]
    share = {(r['source_id'], r['year']): mass.get((r['source_id'], r['year']), 0.0) / r['words'] for r in text_rows if r['words'] > 0}
    good = {(r['source_id'], r['year']) for r in text_rows if r['issues'] >= min_issues and r['months'] >= min_months}
    cov = {c['year']: c for c in coverage_years(pack, y0, y1)}
    out = []
    for y in range(y0, y1 + 1):
        rows = by_year.get(y, [])
        row = {'year': y, 'sources_with_text': len(rows), 'pages_with_text': sum(r['pages'] for r in rows), 'words': sum(r['words'] for r in rows),
               'sources_surviving': cov[y]['sources'], 'pages_surviving': cov[y]['pages'], 'thin': cov[y]['thin'],
               'collection_weighted': (sum(mass.get((r['source_id'], y), 0.0) for r in rows) / sum(r['words'] for r in rows)) if rows else None,
               'equal_newspaper': statistics.fmean(share[(r['source_id'], y)] for r in rows) if rows else None}
        both = sorted(r['source_id'] for r in rows if (r['source_id'], y) in good and (r['source_id'], y + 1) in good and y + 1 <= y1)
        if len(both) >= 2:
            a = statistics.fmean(share[(s, y)] for s in both); b = statistics.fmean(share[(s, y + 1)] for s in both)
            row.update(matched_newspapers=len(both), matched_this_year=a, matched_next_year=b, matched_change_points=100 * (b - a))
        else:
            row.update(matched_newspapers=len(both), matched_this_year=None, matched_next_year=None, matched_change_points=None)
        out.append(row)
    return {'topic': top, 'topic_ids': ids, 'years': out, 'rule': {'min_issues': min_issues, 'min_months': min_months}}


# ---- a thread: its stories in the order first printed, among the other stories of those months ----
def thread(pack, thread_id, min_sources=3):
    if not (pack.has('threads') and pack.has('thread_stories')): raise KeyError('this pack has no threads')
    t = pack.one('SELECT * FROM threads WHERE thread_id = ?', thread_id)
    if not t: raise KeyError(f'no thread {thread_id!r}. Threads: ' + ', '.join(r['thread_id'] for r in pack.q('SELECT thread_id FROM threads')))
    own = pack.q('SELECT s.*, ts."order" FROM thread_stories ts JOIN stories s USING (story_id) WHERE ts.thread_id = ? ORDER BY ts."order"', thread_id)
    start, end = t['window_from'] or min(s['first_date'] for s in own), t['window_to'] or max(s['first_date'] for s in own)
    ids = {s['story_id'] for s in own}
    # Every other story first printed in the window. (The site's thread chart takes only the thread's own years, which leaves
    # the part of a window in another year empty, as if nothing had been printed: here the whole window is drawn.)
    years_of = list(range(int(start[:4]), int(end[:4]) + 1))
    back = [s for s in pack.q('SELECT story_id, tier, sources, items, first_date, year, title FROM stories WHERE first_date BETWEEN ? AND ? AND sources >= ? '
                             'AND long_running = 0 ORDER BY story_id', start, end, min_sources) if s['story_id'] not in ids]
    rnd = random.Random(thread_id)   # a fixed spread: the same chart at every run
    for s in back: s['jitter'] = rnd.random() - .5
    cov = {c['year']: c for c in coverage_years(pack, years_of[0], years_of[-1])}
    return {'thread': t, 'stories': own, 'background': back, 'window': (start, end), 'min_sources': min_sources,
            'coverage': [cov[y] for y in years_of]}
