"""Three charts the site draws, for any canvas: a story's spread by town and week; a topic's share of the text in three
weightings, with the archive's coverage under it; a thread's timeline. Each figure carries, in its own words: what it
shows, the tier of its evidence, how much of the archive survives for it, its sources and the credit.

Every size follows the unit r (style.unit_r): type, dots, lines and gaps grow and shrink with the canvas. A figure with
no fixed height takes the height its content needs; with a fixed height the plot takes what is left, and r shrinks
until the words fit."""
import datetime, math

from . import measures as M
from .draw import Canvas
from .style import unit_r

D = datetime.date.fromisoformat
MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
MONTH = 'January February March April May June July August September October November December'.split()
LEAD = 1.36


def dmy(d, year=True, long=False):
    d = D(d) if isinstance(d, str) else d
    return f'{d.day} {(MONTH if long else MON)[d.month - 1]}' + (f' {d.year}' if year else '')


def span(a, b):
    a, b = D(a), D(b)
    if a.year != b.year: return f'{dmy(a)} to {dmy(b)}'
    return f'{dmy(a, False)} to {dmy(b)}'


def nice_step(maxv, n=4):
    raw = maxv / max(1, n)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag: return m * mag
    return 10 * mag


def pct(v, step):
    d = 0 if step >= 1 else 1 if step >= .1 else 2
    return f'{v:.{d}f}%'


class Flow:
    """Lines of words, wrapped to a width, stacked down the page."""
    def __init__(self, cv, width):
        self.cv, self.width, self.items, self.h = cv, width, [], 0.0

    def para(self, text, size, color='ink2', weight=400, gap=0.0, max_lines=None):
        if not text: return self
        lines = self.cv.wrap(text, size, self.width, weight)
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]; lines[-1] = self.cv.fit(lines[-1] + ' …', size, self.width, weight)
        for ln in lines:
            self.items.append(('text', ln, size, color, weight)); self.h += size * LEAD
        if gap: self.items.append(('gap', gap)); self.h += gap
        return self

    def legend(self, entries, size, r, gap=0.0):
        """entries: (mark, colour, words). Marks: dot, tick, line, seg, num, bar. One row, wrapping when full."""
        x, rows, row = 0.0, [], []
        for e in entries:
            w = 1.9 * size + self.cv.text_width(e[2], size)
            if row and x + w > self.width: rows.append(row); row, x = [], 0.0
            row.append((x, e)); x += w + 1.3 * size
        if row: rows.append(row)
        for row in rows:
            self.items.append(('legend', row, size, r)); self.h += size * LEAD * 1.1
        if gap: self.items.append(('gap', gap)); self.h += gap
        return self

    def draw(self, cv, x, y):
        for it in self.items:
            if it[0] == 'gap': y += it[1]; continue
            if it[0] == 'text':
                _, ln, size, color, weight = it
                cv.text(x, y + size * 1.0, ln, size, color, weight=weight); y += size * LEAD
            else:
                _, row, size, r = it
                cy = y + size * .62
                for dx, (mark, colour, words) in row:
                    sx = x + dx
                    if mark == 'dot': cv.circle(sx + .55 * size, cy, .34 * size, colour)
                    elif mark == 'tick': cv.line(sx + .55 * size, cy - .45 * size, sx + .55 * size, cy + .45 * size, colour, max(1, .1 * r))
                    elif mark == 'line': cv.line(sx, cy, sx + 1.2 * size, cy, colour, max(1.5, .15 * r), cap='round')
                    elif mark == 'seg':
                        cv.line(sx + .1 * size, cy + .25 * size, sx + 1.1 * size, cy - .25 * size, colour, max(1.5, .15 * r), cap='round')
                        cv.circle(sx + .1 * size, cy + .25 * size, .2 * size, colour); cv.circle(sx + 1.1 * size, cy - .25 * size, .2 * size, colour)
                    elif mark == 'bar': cv.rect(sx + .15 * size, cy - .45 * size, .8 * size, .9 * size, colour, radius=.15 * size, top_only=True)
                    elif mark == 'num':
                        cv.circle(sx + .55 * size, cy, .5 * size, colour)
                        cv.text(sx + .55 * size, cy + .3 * size, '1', .66 * size, 'on_mark', 'middle', 600)
                    cv.text(sx + 1.6 * size, cy + .36 * size, words, size, 'ink2')
                y += size * LEAD * 1.1
        return y


def credit_flow(fl, ctx, r):
    """The credit, on every figure: the project, the name and licence to credit, and the upstream sources."""
    c = ctx['credit']
    fl.para(c['line'], .76 * r, 'ink2')
    fl.para(' · '.join(x for x in (c.get('data_line'), f'release v{ctx["release"]}' if ctx.get('ours') else f'version {ctx["release"]}', f'made {dmy(ctx["date"], long=False)}') if x), .76 * r, 'ink2')
    if not ctx.get('ours'):   # someone else's data: the figure also credits the kit it was made with
        fl.para('Figure made with the Newspaper Night Sky kit · Haolong · newspapers.icare.love', .76 * r, 'ink2')
    return fl


def layout(theme, spec, build, plot_pref, plot_min):
    """Fit a figure: build(cv, r, width) -> (head Flow, foot Flow); plot_pref(r, inner_w) and plot_min(r, inner_w) are
    the plot's heights. Returns (canvas, r, margins, plot box)."""
    w, H = spec['w'], spec['h']
    r = unit_r(w, H)
    if H is not None:     # a fixed canvas with room to spare: larger type before a stretched plot
        for _ in range(30):
            m = 1.25 * r; inner = w - 2 * m
            head, foot = build(Canvas(w, 10, theme, spec['scale']), r, inner)
            if H - (head.h + foot.h + 2 * m + 1.4 * r) <= 1.5 * plot_pref(r, inner) or r >= 40: break
            r *= 1.06
    while True:
        m = 1.25 * r
        inner = w - 2 * m
        probe = Canvas(w, 10, theme, spec['scale'])
        head, foot = build(probe, r, inner)
        fixed = head.h + foot.h + 2 * m + 1.4 * r
        if H is None:
            ph = plot_pref(r, inner); total = fixed + ph
            break
        ph = H - fixed
        if ph >= plot_min(r, inner) or r <= 8.5:
            total = H; ph = max(ph, plot_min(r, inner) * .6)
            break
        r *= .92
    cv = Canvas(w, total if H is None else H, theme, spec['scale'])
    head, foot = build(cv, r, inner)
    y = head.draw(cv, m, m) + .7 * r
    box = (m, y, inner, ph)
    foot.draw(cv, m, y + ph + .7 * r)
    return cv, r, box


# ---- 1 · a story, town by town and week by week ----
def story_spread(data, ctx, theme, spec, words='full'):
    s, items, towns, silent, cov, first = data['story'], data['items'], data['towns'], data['silent'], data['coverage'], data['first']
    tier = ctx['tiers'][s['tier']]
    t0, t1 = D(data['window'][0]), D(data['window'][1])
    ndays = (t1 - t0).days
    n_towns = len(towns)
    rev = s['tier'] == 'reviewed'
    checks = {}
    for it in items: checks[it['check']] = checks.get(it['check'], 0) + 1
    home = first['town']
    rows = towns + silent

    N = ctx.get('nouns') or {}
    nn = lambda k, d: N.get(k, d)
    def build(cv, r, width):
        head = Flow(cv, width)
        head.para(s['title'], 1.32 * r, 'ink', 600, max_lines=2)
        if not ctx.get('ours'):   # someone else's collection: its own nouns and its own words for the tiers
            head.para(f'{len(items)} {nn("items", "items")} by {cov["sources_printing"]} {nn("sources", "sources")} in {n_towns} {nn("places", "places")}, '
                      f'{span(items[0]["date"], items[-1]["date"])} · {tier["label"]}', .92 * r, 'ink2')
            foot = Flow(cv, width)
            foot.legend([('dot', 'reviewed' if rev else 'matched', ('an ' if nn('item', 'item')[:1] in 'aeiou' else 'a ') + nn('item', 'item') + f' ({tier["label"]})'), ('tick', 'issue', 'a surviving issue of that ' + nn('place', 'place') + "'s " + nn('sources', 'sources'))], .8 * r, r, gap=.35 * r)
            foot.para(f'Each row is a {nn("place", "place")}, nearest to {home} first (km as the crow flies); weeks run from the first {nn("item", "item")}, {dmy(first["date"], long=True)}. '
                      f'Coverage: {cov["sources_alive"]} {nn("sources", "sources")} in {cov["towns_alive"]} {nn("places", "places")} have surviving issues in these weeks ({cov["issues_alive"]} issues); '
                      f'{cov["sources_printing"]} of them {nn("verb", "published")} it. A stretch without ticks is a gap in the collection, not silence. '
                      'Observed facts only, not who copied whom.', .8 * r, gap=.25 * r)
            if words != 'short': foot.para(f'{tier["label"][0].upper() + tier["label"][1:]}: {tier["description"]}', .8 * r, gap=.45 * r)
            return head, credit_flow(foot, ctx, r)
        head.para(f'Printed {len(items)} time{"s" * (len(items) != 1)} by {cov["sources_printing"]} newspaper{"s" * (cov["sources_printing"] != 1)} '
                  f'in {n_towns} town{"s" * (n_towns != 1)}, {span(items[0]["date"], items[-1]["date"])} · '
                  f'{tier["label"]}', .92 * r, 'ink2')
        foot = Flow(cv, width)
        foot.legend([('dot', 'reviewed' if rev else 'matched', f'a printing ({tier["label"]})'), ('tick', 'issue', 'a surviving issue of that town\'s newspapers')], .8 * r, r, gap=.35 * r)
        if words == 'short':
            foot.para(f'Rows: towns, nearest to {home} first. Coverage: {cov["sources_alive"]} newspapers in {cov["towns_alive"]} towns survive in these weeks; '
                      f'{cov["sources_printing"]} printed it. Observed facts only, not who copied whom.', .8 * r, gap=.45 * r)
            return head, credit_flow(foot, ctx, r)
        foot.para(f'Each row is a town, nearest to {home} first (km as the crow flies); weeks run from the first printing, {dmy(first["date"], long=True)}. '
                  "Papers: how many of the town's newspapers with surviving issues in these weeks printed it. "
                  'Observed facts only: when and where each paper printed it, not who copied whom.', .8 * r, gap=.25 * r)
        foot.para(f'Coverage: {cov["sources_alive"]} newspapers in {cov["towns_alive"]} towns have surviving issues in these weeks ({cov["issues_alive"]} issues); '
                  f'{cov["sources_printing"]} of them printed it. A row without a dot printed nothing found in its surviving issues; a stretch without ticks '
                  'has no surviving issue there: a gap in the archive, not silence.', .8 * r, gap=.25 * r)
        if rev:
            grades = ', '.join(f'{checks[k]} {w}' for k, w in (('faithful', 'faithful'), ('minor_errors', 'with minor errors'), ('major_problem', 'with a fact-changing misreading')) if checks.get(k))
            foot.para(f'{tier["label"]}: each printing was found, read and compared with its page scan by AI agents under the project\'s rules'
                      + (f' (machine transcriptions: {grades}).' if grades else '.'), .8 * r, gap=.45 * r)
        else:
            foot.para(f'{tier["label"][0].upper() + tier["label"][1:]}: found by shared wording in the machine transcriptions. Printings can be missed, and about one passage in five '
                      'has a misreading that changes a fact: read the scans before quoting.', .8 * r, gap=.45 * r)
        return head, credit_flow(foot, ctx, r)

    band = lambda r: 1.75 * r
    pref = lambda r, w: (len(rows) + (1.2 if silent else 0)) * band(r) + 2.6 * r
    cv, r, (x, y, w, h) = layout(theme, spec, build, pref, lambda r, w: pref(r, w) * .75)
    bh = (h - 2.6 * r - (1.2 * band(r) if silent else 0)) / max(1, len(rows))
    # label column: town, then its distance
    lab = .86 * r
    town_w = max(cv.text_width(t['town'], lab, 600) for t in rows)
    km_w = max(cv.text_width(f'{t["km"]:,} km', .76 * r) for t in rows)
    lw = min(town_w + km_w + 1.6 * r, .42 * w)
    cnt = lambda t: f'{len(t["printed_by"])} of {len(t["alive"]) or len(t["printed_by"])}'
    cw = max(cv.text_width(cnt(t), .78 * r) for t in rows) + 1.0 * r
    head_w = cv.text_width('papers', .7 * r) + .6 * r
    cw = max(cw, head_w)
    px, pw = x + lw, w - lw - cw
    X = lambda d: px + pw * ((D(d) - t0).days + .5) / (ndays + 1)
    top, base = y + .2 * r, y + h - 2.2 * r
    # weeks: a grid line every week from the first printing, labelled with its date (every other one when crowded)
    d0 = D(first['date'])
    weeks = [d0 + datetime.timedelta(days=7 * k) for k in range(-((d0 - t0).days // 7), (t1 - d0).days // 7 + 1)]
    lab_w = cv.text_width('30 Sep', .76 * r) + 1.2 * r
    every = max(1, math.ceil(lab_w / max(1e-6, pw * 7 / (ndays + 1))))
    for k, wk in enumerate(weeks):
        xx = X(wk.isoformat())
        cv.line(xx, top, xx, base, 'grid', max(.75, .08 * r))
        idx = (wk - d0).days // 7
        if idx % every == 0:
            cv.text(xx, base + 1.15 * r, dmy(wk, False), .76 * r, 'ink2', 'middle')
            if wk == d0 or idx == 0: cv.text(xx, base + 2.1 * r, 'first printing', .7 * r, 'ink2', 'middle')
    cv.line(px, base, px + pw, base, 'rule', max(.75, .08 * r))
    yy = top
    colour = 'reviewed' if rev else 'matched'
    dot = min(.42 * r, max(.27 * r, .7 * pw / (ndays + 1)))     # smaller where a day is narrow, so neighbouring days stay apart
    for k, t in enumerate(rows):
        if k == len(towns) and silent:
            cv.line(x, yy + .35 * band(r), x + w, yy + .35 * band(r), 'rule', max(.75, .08 * r))
            cv.text(x, yy + .95 * band(r), 'Surviving in these weeks, no ' + nn('item', 'printing') + ' found', .76 * r, 'ink2')
            yy += 1.2 * band(r)
        cy = yy + bh / 2
        ink = 'ink' if t['items'] else 'ink2'
        cv.text(x, cy + .32 * r, cv.fit(t['town'], lab, lw - km_w - 1.2 * r, 600), lab, ink, weight=600)
        cv.text(px - .7 * r, cy + .3 * r, f'{t["km"]:,} km', .76 * r, 'ink2', 'end')
        cv.line(px, cy, px + pw, cy, 'grid', max(.6, .06 * r))
        for d in sorted(t['issue_dates']):
            if t0 <= D(d) <= t1:
                cv.line(X(d), cy - .42 * r, X(d), cy + .42 * r, 'issue', max(1, .11 * r), cap='round')
        same = {}
        for it in t['items']: same.setdefault(it['date'], []).append(it)
        for d, its in same.items():
            for j, it in enumerate(its):
                off = (j - (len(its) - 1) / 2) * 1.5 * dot
                cv.circle(X(d) + off, cy, dot, colour, ring=.76 * dot,
                          tip=f'{it["source_name"]}, {it["town"]}, {dmy(d, long=True)}, page {it["page"]}' + (f' ({it["check"].replace("_", " ")})' if it.get('check') else ''))
        cv.text(x + w, cy + .3 * r, cnt(t), .78 * r, 'ink' if t['items'] else 'ink2', 'end')
        yy += bh
    cv.text(x + w, top - .45 * r, 'papers' if ctx.get('ours') else nn('sources', 'sources'), .7 * r, 'ink2', 'end')
    return cv, r


# ---- 2 · a topic's share of the text, three ways, with coverage under it ----
def topic_share(data, ctx, theme, spec, words='full'):
    rows, topic = data['years'], data['topic']
    y0, y1 = rows[0]['year'], rows[-1]['year']
    thin = [q['year'] for q in rows if q['thin']]
    vals = [v for q in rows for v in (q['collection_weighted'], q['equal_newspaper'], q['matched_this_year'], q['matched_next_year']) if v is not None]
    vmax = max(vals) * 100 if vals else 1
    step = nice_step(vmax, 4); ymax = step * math.ceil(vmax / step - 1e-9)
    surv = [q['sources_surviving'] for q in rows]
    rule = data['rule']

    def build(cv, r, width):
        head = Flow(cv, width)
        head.para(f'{topic["name"]}: its share of the newspapers\' words, {y0}–{y1}', 1.32 * r, 'ink', 600, max_lines=2)
        head.para('Three ways of counting, side by side, with how much of the archive survives each year under them', .92 * r, 'ink2')
        foot = Flow(cv, width)
        foot.legend([('line', 'w1', 'collection-weighted'), ('line', 'w2', 'equal-newspaper'), ('seg', 'w3', 'matched-newspaper, year to year'),
                     ('bar', 'bar', 'newspapers surviving')], .8 * r, r, gap=.35 * r)
        if words == 'short':
            foot.para(f'One share counted three ways; bars: {min(surv)} to {max(surv)} newspapers survive a year' + (', the shaded years fewest' if thin else '')
                      + '. Machine transcriptions with a topic model, not reviewed; a share of the text, not of attention.', .8 * r, gap=.45 * r)
            return head, credit_flow(foot, ctx, r)
        foot.para('Collection-weighted: every surviving page pooled, so years and newspapers with more pages count for more. Equal-newspaper: each '
                  'newspaper\'s own share, averaged, so each counts once. Matched-newspaper: the same newspapers in two consecutive years, only those '
                  f'with {rule["min_issues"]} or more issues in {rule["min_months"]} or more months in both, so a change is not made by which newspapers survive.', .8 * r, gap=.25 * r)
        thin_txt = (f' In {thin[0]}–{thin[-1]} only {min(q["sources_surviving"] for q in rows if q["thin"])} to {max(q["sources_surviving"] for q in rows if q["thin"])} '
                    'newspapers survive: a thin year is a gap in the archive, not silence.') if thin else ''
        foot.para(f'Coverage: {min(surv)} to {max(surv)} newspapers survive a year; {sum(q["pages_surviving"] for q in rows):,} pages in all, '
                  f'{sum(q["pages_with_text"] for q in rows):,} of them usable.' + thin_txt, .8 * r, gap=.25 * r)
        foot.para('Measured on the machine transcriptions of every usable page with a frozen 24-topic model: not reviewed against the scans, and not a '
                  'tier of stories. A topic\'s share of the text is not the public\'s attention.', .8 * r, gap=.45 * r)
        return head, credit_flow(foot, ctx, r)

    pref = lambda r, w: max(14 * r, min(w * .5, 30 * r))
    cv, r, (x, y, w, h) = layout(theme, spec, build, pref, lambda r, w: 12 * r)
    ylab_w = max(cv.text_width(pct(ymax, step), .76 * r), cv.text_width(str(max(surv)), .76 * r)) + .8 * r
    names = {'collection_weighted': 'collection-weighted', 'equal_newspaper': 'equal-newspaper'}
    right = max(cv.text_width(v, .74 * r) for v in names.values()) + 1.0 * r if w > 40 * r else .6 * r
    px, pw = x + ylab_w, w - ylab_w - right
    n = y1 - y0 + 1
    X = lambda yr: px + pw * (yr - y0 + .5) / n
    gap = 1.6 * r
    hb = max(3.2 * r, (h - 2.2 * r) * .22)            # the coverage panel
    ha = h - hb - gap - 2.2 * r                          # the share panel
    ta, ba = y + .4 * r, y + .4 * r + ha
    tb, bb = ba + gap, ba + gap + hb
    # thin years: a band behind both panels
    if thin:
        xa, xb = X(thin[0]) - pw / n / 2, X(thin[-1]) + pw / n / 2
        cv.rect(xa, ta - .2 * r, xb - xa, bb - ta + .2 * r, 'grid', .55)
        cv.text((xa + xb) / 2, ta + 1.1 * r, 'few papers', .66 * r, 'ink2', 'middle')
    Ya = lambda v: ba - ha * (v * 100) / ymax
    k = 0
    while k * step <= ymax + 1e-9:
        yy = ba - ha * k * step / ymax
        cv.line(px, yy, px + pw, yy, 'grid' if k else 'rule', max(.6, .07 * r))
        cv.text(px - .5 * r, yy + .28 * r, pct(k * step, step), .76 * r, 'ink2', 'end')
        k += 1
    lw = max(1.5, .16 * r)
    for key, colour in (('collection_weighted', 'w1'), ('equal_newspaper', 'w2')):
        run = []
        for q in rows + [None]:
            if q is not None and q[key] is not None:
                run.append((X(q['year']), Ya(q[key])))
            else:
                cv.polyline(run, colour, lw); run = []
    for q in rows:
        if q['matched_this_year'] is not None and q['year'] + 1 <= y1:
            g = .16 * pw / n      # a gap at each end, so that each segment reads as one pair of years
            a, b = (X(q['year']) + g, Ya(q['matched_this_year'])), (X(q['year'] + 1) - g, Ya(q['matched_next_year']))
            cv.line(*a, *b, 'w3', lw * .9, cap='round')
            for p_ in (a, b): cv.circle(*p_, .22 * r, 'w3')
    # direct labels at the last year, in the inks (the legend says the same), when there is room and they do not touch
    last = [q for q in rows if q['collection_weighted'] is not None][-1]
    ends = sorted((Ya(last[k]), names[k]) for k in names)
    if w > 40 * r:
        if ends[1][0] - ends[0][0] < 1.0 * r:      # too close: part them, each with a short leader to its line's end
            mid = (ends[0][0] + ends[1][0]) / 2
            ends = [(mid - .55 * r, ends[0][1], ends[0][0]), (mid + .55 * r, ends[1][1], ends[1][0])]
        else:
            ends = [(e[0], e[1], e[0]) for e in ends]
        for ty, words, ly in ends:
            if abs(ty - ly) > .1: cv.line(X(last['year']) + .3 * r, ly, X(last['year']) + .75 * r, ty, 'ink2', max(.6, .06 * r))
            cv.text(X(last['year']) + .85 * r, ty + .28 * r, words, .74 * r, 'ink2')
    # the coverage panel: newspapers surviving each year
    smax = max(surv)
    cv.text(px, tb - .35 * r, 'Newspapers surviving, each year', .74 * r, 'ink2')
    bw = min(pw / n - max(1.0, .12 * r), 1.7 * r)
    for q in rows:
        hh = (hb - .9 * r) * q['sources_surviving'] / smax
        cv.rect(X(q['year']) - bw / 2, bb - hh, bw, hh, 'bar', radius=min(.2 * r, bw / 2), top_only=True,
                tip=f'{q["year"]}: {q["sources_surviving"]} newspapers, {q["pages_surviving"]:,} pages survive')
    cv.line(px, bb, px + pw, bb, 'rule', max(.6, .07 * r))
    cv.text(px - .5 * r, bb - (hb - .9 * r) + .28 * r, str(smax), .76 * r, 'ink2', 'end')
    cv.text(px - .5 * r, bb + .28 * r, '0', .76 * r, 'ink2', 'end')
    # years along the bottom
    every = next(e for e in (1, 2, 5, 10, 20) if pw / n * e >= cv.text_width('1800', .76 * r) + .8 * r)
    for q in rows:
        if q['year'] % every == 0 or (every == 1):
            cv.text(X(q['year']), bb + 1.2 * r, str(q['year']), .76 * r, 'ink2', 'middle')
    return cv, r


# ---- 3 · a thread: its stories in the order first printed, among the other stories of those months ----
def thread_timeline(data, ctx, theme, spec, words='full'):
    t, own, back = data['thread'], data['stories'], data['background']
    t0, t1 = D(data['window'][0]), D(data['window'][1])
    ndays = (t1 - t0).days
    lo = data['min_sources']
    pmax = max([s['sources'] for s in own] + [b['sources'] for b in back] + [lo + 1])
    n_rev = sum(1 for b in back if b['tier'] == 'reviewed')
    cov = data['coverage']
    tiers = ctx['tiers']

    def build(cv, r, width):
        head = Flow(cv, width)
        head.para(t['title'], 1.32 * r, 'ink', 600, max_lines=2)
        head.para(t['one'], .92 * r, 'ink2')
        foot = Flow(cv, width)
        # the thread's stories, numbered as on the chart
        cols = 2 if width > 46 * r else 1
        colw = (width - (cols - 1) * 1.5 * r) / cols
        entries = [f'{s["title"]} · first printed {dmy(s["first_date"])} · {s["sources"]} newspapers' for s in own]
        per = math.ceil(len(entries) / cols)
        foot.items.append(('list', entries, per, colw, r)); foot.h += per * .82 * r * LEAD * 1.08 + .5 * r
        if words == 'short':
            foot.legend([('num', 'reviewed', "this thread's stories"), ('dot', 'reviewed', tiers['reviewed']['label']), ('dot', 'matched', tiers['matched']['label'])], .8 * r, r, gap=.35 * r)
            foot.para('Numbered by first printing; the line shows order only, not cause. Coverage: ' + '; '.join(f'{c["sources"]} newspapers for {c["year"]}' for c in cov) + '.', .8 * r, gap=.45 * r)
            return head, credit_flow(foot, ctx, r)
        foot.legend([('num', 'reviewed', f'a story of this thread ({tiers["reviewed"]["label"]})'),
                     ('dot', 'reviewed', f'another {tiers["reviewed"]["short"]} story'), ('dot', 'matched', tiers['matched']['label'])], .8 * r, r, gap=.35 * r)
        foot.para('Numbered dots: the thread\'s stories, by the day each was first printed (across) and how many newspapers printed it (up). The line '
                  'joins them in that order and shows order only, not that one caused the next. Faint: the other stories first printed in these months '
                  f'in {lo} or more newspapers ({n_rev} {tiers["reviewed"]["short"]}, {len(back) - n_rev} matched); stories with the same count are spread a '
                  'little up and down so none hides another, and that spread means nothing.', .8 * r, gap=.25 * r)
        foot.para('Coverage: the archive holds ' + '; '.join(f'{c["sources"]} newspapers and {c["pages"]:,} pages for {c["year"]}' for c in cov)
                  + '. Every printing of the thread\'s stories was reviewed against its page scan.', .8 * r, gap=.45 * r)
        return head, credit_flow(foot, ctx, r)

    def draw_list(cv, x, y, item):
        _, entries, per, colw, r = item
        size = .82 * r
        for k, e in enumerate(entries):
            col, row = divmod(k, per)
            xx = x + col * (colw + 1.5 * r); yy = y + row * size * LEAD * 1.08 + size * .62
            cv.circle(xx + .55 * size, yy, .5 * size, 'reviewed')
            cv.text(xx + .55 * size, yy + .3 * size, str(k + 1), .66 * size, 'on_mark', 'middle', 600)
            cv.text(xx + 1.6 * size, yy + .36 * size, cv.fit(e, size, colw - 1.7 * size), size, 'ink2')
        return y + per * size * LEAD * 1.08 + .5 * r

    rows_n = pmax - lo + 1
    pref = lambda r, w: rows_n * 1.45 * r + 3.4 * r
    cv, r, (x, y, w, h) = layout(theme, spec, lambda cv, r, w: _with_list(build(cv, r, w), draw_list), pref, lambda r, w: rows_n * .9 * r + 3 * r)
    ylab = cv.text_width(f'{pmax} newspapers', .76 * r) + .8 * r
    px, pw = x + ylab, w - ylab - .4 * r
    top, base = y + 1.4 * r, y + h - 2 * r
    band = (base - top) / rows_n
    X = lambda d: px + pw * (D(d) - t0).days / max(1, ndays)
    Y = lambda n: top + (pmax - n + .5) * band
    # months
    m = datetime.date(t0.year, t0.month, 1)
    mw = pw * 30.4 / max(1, ndays)
    every = next(e for e in (1, 2, 3, 6, 12) if mw * e >= cv.text_width('Sep', .76 * r) + .6 * r)
    k = 0
    while m <= t1:
        if m >= t0:
            xx = X(m.isoformat())
            cv.line(xx, top - .4 * r, xx, base, 'grid' if m.month != 1 else 'rule', max(.6, .07 * r))
            if k % every == 0:
                cv.text(xx + .3 * r, base + 1.15 * r, MON[m.month - 1] + (f' {m.year}' if m.month == 1 or m == datetime.date(t0.year, t0.month, 1) or k == 0 else ''), .76 * r, 'ink2')
            k += 1
        m = datetime.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    cv.line(px, base, px + pw, base, 'rule', max(.6, .07 * r))
    step = 1 if rows_n <= 9 else 2
    for nn in range(lo, pmax + 1, step):
        cv.text(px - .6 * r, Y(nn) + .28 * r, f'{nn} newspapers' if nn == pmax or nn == lo else str(nn), .76 * r, 'ink2', 'end')
    if t.get('mark_date'):
        xm = X(t['mark_date'])
        cv.line(xm, top - .9 * r, xm, base, 'ink2', max(.75, .08 * r))
        cv.text(xm + .35 * r, top - .45 * r, t.get('mark_label') or dmy(t['mark_date']), .74 * r, 'ink2')
    for b in sorted(back, key=lambda b: b['tier'] == 'reviewed'):
        rev = b['tier'] == 'reviewed'
        cv.circle(X(b['first_date']), Y(b['sources']) + b['jitter'] * band * .7, (.2 if rev else .16) * r, 'reviewed' if rev else 'matched', .9 if rev else .4)
    pts = [[X(s['first_date']), Y(s['sources'])] for s in own]
    for a in range(len(pts)):       # two marks that would cover each other part up and down within their band
        for b in range(a + 1, len(pts)):
            if abs(pts[a][0] - pts[b][0]) < 1.3 * r and abs(pts[a][1] - pts[b][1]) < 1:
                pts[a][1] -= .4 * band; pts[b][1] += .4 * band
    cv.polyline([tuple(p_) for p_ in pts], 'line', max(1.2, .12 * r), .55)
    for k, (s, (xx, yy)) in enumerate(zip(own, pts), 1):
        cv.circle(xx, yy, .62 * r, 'reviewed', ring=.36 * r, tip=f'{k}. {s["title"]}: first printed {dmy(s["first_date"], long=True)}, by {s["sources"]} newspapers in {s["items"]} printings')
        cv.text(xx, yy + .27 * r, str(k), .74 * r, 'on_mark', 'middle', 600)
    return cv, r


def _with_list(pair, draw_list):
    """Let a Flow carry the thread's numbered list (drawn by draw_list) among its lines."""
    head, foot = pair
    orig = foot.draw

    def draw(cv, x, y):
        items, out = foot.items, []
        for it in items:
            if it[0] == 'list':
                foot.items = out; y = orig(cv, x, y); out = []
                y = draw_list(cv, x, y, it)
            else:
                out.append(it)
        foot.items = out; y = orig(cv, x, y); foot.items = items
        return y
    foot.draw = draw
    return head, foot


KINDS = {'story_spread': story_spread, 'topic_share': topic_share, 'thread_timeline': thread_timeline}
