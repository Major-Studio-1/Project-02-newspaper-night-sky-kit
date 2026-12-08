"""A sky file: what the night-sky engine (sky/) loads, made from any Night Sky data pack.

The stars are in the Telescope's own column shape (the site's telescope.json: one array per field,
one entry per story, sorted by first printing), so that the engine draws the same sky as the site from this archive's
pack, and the same kind of sky from anyone else's. The file also carries the places, the regions, the tiers' words and
the credit, so an embedded sky can show them.

    python -m nightsky.skyfile [PACK] [OUT.json]       (from the kit's folder)"""
import datetime, json, sys
from pathlib import Path

# The site's region colours, validated on #050711 (all pairs: only three hues stay apart in a scatter), and their
# counterparts for a light page (validated on #ffffff with the same check, 7 December 2026: README.md).
ENGINE_PROJECT = 'Newspaper Night Sky'
ENGINE_CREDIT = 'Sky drawn with the Newspaper Night Sky engine · Haolong · newspapers.icare.love'
REGION_COLOURS = {'dark': ['#9085e9', '#199e70', '#d95926'], 'light': ['#6a5fd6', '#13845c', '#c4501f']}


def sky_file(pack):
    ns = pack.ns
    epoch = datetime.date.fromisoformat((ns.get('time') or {}).get('start', '1770-01-01'))
    day = lambda iso: (datetime.date.fromisoformat(iso) - epoch).days
    places = {p['place_id']: p for p in pack.q('SELECT * FROM places')}
    topics_all = pack.q('SELECT * FROM topics ORDER BY rowid') if pack.has('topics') else []
    topics = [t for t in topics_all if not t['shown_in']]
    lane = {t['topic_id']: k for k, t in enumerate(topics)}
    lane.update({t['topic_id']: lane[t['shown_in']] for t in topics_all if t['shown_in'] in lane})
    families = list(dict.fromkeys(t['family'] for t in topics))
    stories = pack.q('SELECT story_id, tier, title, year, first_date, last_date, sources, items, first_place_id, mean_lat, topic_id, topic_share, '
                     'topic2_id, long_running FROM stories')
    stories.sort(key=lambda s: (s['first_date'], -s['sources'], s['story_id']))
    # regions, north to south by the mean latitude of their places (the site's order: New England, Middle States, South and West)
    by_region = {}
    for p in places.values(): by_region.setdefault(p['region'] or '', []).append(p['lat'])
    regions = sorted(by_region, key=lambda r: -sum(by_region[r]) / len(by_region[r]))
    reg_ix = {r: k for k, r in enumerate(regions)}
    first_counts = {}
    for s in stories: first_counts[s['first_place_id']] = first_counts.get(s['first_place_id'], 0) + 1
    cols = {k: [] for k in ('id', 'year', 'kind', 'first', 'last', 'papers', 'prints', 'lat', 'long', 'title', 'topic', 'topic2', 'tconf', 'flat', 'flon', 'reg')}
    for s in stories:
        p = places[s['first_place_id']]
        k = lane.get(s['topic_id'], -1)
        for key, v in (('id', s['story_id']), ('year', s['year']), ('kind', 1 if s['tier'] == 'reviewed' else 0), ('first', day(s['first_date'])),
                       ('last', day(s['last_date'])), ('papers', s['sources']), ('prints', s['items']), ('lat', s['mean_lat']), ('long', int(bool(s['long_running']))),
                       ('title', s['title']), ('topic', k), ('topic2', lane.get(s['topic2_id'], -1)), ('tconf', s['topic_share'] if k >= 0 else 0),
                       ('flat', p['lat']), ('flon', p['lon']), ('reg', reg_ix[p['region'] or ''])):
            cols[key].append(v)
    tiers = pack.tiers()
    credit = {k: v for k, v in (ns.get('credit') or {}).items() if k in ('project', 'site', 'site_short', 'credit_name', 'licence_short', 'line', 'data_line', 'terms')}
    try:   # this project's own pack: credit.json wins, as for every delivery
        from .deliver import credit_for
        credit.update({k: v for k, v in credit_for(pack).items() if k in credit or k in ('line', 'data_line')})
    except Exception:
        pass
    return {
        'format': 'Night Sky sky file', 'format_version': '0.1', 'pack': pack.meta['name'], 'pack_version': pack.meta.get('version'),
        'title': pack.meta.get('title'), 'epoch': epoch.isoformat(), 'count': len(stories), **cols,
        'topics': [{'id': t['topic_id'], 'label': t['name'], 'family': families.index(t['family']), 'provisional': bool(t['provisional']), 'terms': t['terms']} for t in topics],
        'families': [{'short': f, 'tiny': f} for f in families],
        'towns': [{'name': p['name'], 'lat': p['lat'], 'lon': p['lon'], 'stories': first_counts[pid]} for pid, p in places.items() if first_counts.get(pid)],
        'regions': [{'label': r, 'stories': sum(1 for x in cols['reg'] if x == k), 'color': REGION_COLOURS['dark'][k] if k < 3 else None,
                     'color_light': REGION_COLOURS['light'][k] if k < 3 else None} for k, r in enumerate(regions)],
        'tiers': {k: {'label': v['label'], 'short': v['short']} for k, v in tiers.items()},
        'nouns': ns.get('nouns') or {}, 'thin_years': ns.get('thin_years') or [], 'site': ns.get('site') or {}, 'credit': credit, 'map': ns.get('map') or {},
        # someone else's data: the sky also credits the engine it is drawn with (MIT; the owner's wish that work made with it credits the project)
        'engine_credit': None if credit.get('project') == ENGINE_PROJECT else ENGINE_CREDIT,
        'display': ns.get('display') or {}, 'coverage_basis': (ns.get('provenance') or {}).get('coverage_basis', 'issues'),
    }


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from nightsky import DEFAULT_PACK
    from nightsky.pack import open_pack
    pack = open_pack(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PACK)
    out = Path(sys.argv[2] if len(sys.argv) > 2 else 'sky.json')
    out.write_text(json.dumps(sky_file(pack), ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    print(out, f'{out.stat().st_size / 1e6:.1f} MB')
