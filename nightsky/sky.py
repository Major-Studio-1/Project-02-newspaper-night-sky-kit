"""The night sky as a delivery (phase 2).

  make_sky_image   a picture of the sky (PNG, transparent if asked), drawn by the sky engine (sky/nightsky-sky.js)
                   in a headless Chromium browser (sky/render.mjs, Node 22 or later)
  make_sky_bundle  the engine itself with the pack's sky file, in a folder ready to put on a website: two lines in a page

Both carry the tiers, the coverage of their years, the sources and the credit, as every delivery does."""
import datetime, hashlib, json, os, shutil, subprocess
from pathlib import Path
from urllib.parse import urlencode

from PIL import Image

from . import HOME, __version__
from . import deliver
from . import measures as M
from .draw import save_png
from .skyfile import sky_file
from .style import UNITS, size_spec

SKY = HOME / 'sky'
VIEWS = {'place': 'the {place} where each {story} was first {verb} (a map, north up)', 'topic': 'its topic (a wedge of the ring)', 'orbit': 'its day of the year (around the ring)'}


def nouns(pack):
    from .schema import DEFAULT_NOUNS
    return {**DEFAULT_NOUNS, **(pack.ns.get('nouns') or {})}


def view_words(pack, view):
    return VIEWS[view].format(**nouns(pack))


def default_min(pack, given=None):
    # the site shows stories in 3 or more newspapers; a smaller collection shows all of them unless it says otherwise
    if given not in (None, '', 0): return max(1, int(given))
    d = (pack.ns.get('display') or {}).get('min')
    return int(d) if d else (3 if (pack.ns.get('counts') or {}).get('stories', 0) > 20000 else 1)


def check_view(pack, view):
    if view == 'topic' and not (pack.has('topics') and pack.q('SELECT COUNT(*) n FROM topics')[0]['n']):
        raise ValueError('this pack has no topics, so it has no ring of topics: use view place or orbit')


def sky_json(pack):
    """The pack's sky file, kept in .cache/ and made again when the pack or the credit changes."""
    credit = (HOME / 'credit.json').read_bytes() if (HOME / 'credit.json').exists() else b''
    key = hashlib.sha256((pack.db_path.name).encode() + credit).hexdigest()[:12]
    path = HOME / '.cache' / f'{pack.meta["name"]}-sky-{key}.json'
    if not path.exists():
        for old in path.parent.glob(f'{pack.meta["name"]}-sky-*.json'):
            try: old.unlink()
            except OSError: pass
        path.write_text(json.dumps(sky_file(pack), ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    return path


def node():
    for c in (os.environ.get('NIGHTSKY_NODE'), shutil.which('node'), 'C:/Program Files/nodejs/node.exe',
              '/usr/local/bin/node', '/opt/homebrew/bin/node', '/usr/bin/node'):
        if c and Path(c).exists(): return c
    raise FileNotFoundError('drawing the sky needs Node.js 22 or later: install it, or set NIGHTSKY_NODE to node')


def parse_years(pack, years):
    rows = M.coverage_years(pack)
    lo, hi = rows[0]['year'], rows[-1]['year']
    y = str(years or 'all').replace('–', '-').strip().lower()
    if y in ('', 'all'): return lo, hi, 'all'
    a, _, b = y.partition('-')
    a, b = max(lo, int(a)), min(hi, int(b or a))
    if a > b: raise ValueError(f'years must fall within {lo}-{hi}')
    return a, b, (str(a) if a == b else f'{a}-{b}')


def window_facts(pack, y0, y1, evidence, min_sources):
    cov = M.coverage_years(pack, y0, y1)
    tiers = pack.tiers()
    counts = {r['tier']: r['n'] for r in pack.q('SELECT tier, COUNT(*) n FROM stories WHERE year BETWEEN ? AND ? AND sources >= ? AND long_running = 0 GROUP BY tier',
                                                 y0, y1, min_sources)}
    if evidence == 'reviewed': counts.pop('matched', None)
    stars = ', '.join(f'{counts.get(t, 0):,} {tiers[t]["label"]}' for t in ('reviewed', 'matched') if t in counts)
    thin = [c for c in cov if c['thin']]
    N = nouns(pack)
    coverage = (f'{min(c["sources"] for c in cov)} to {max(c["sources"] for c in cov)} {N["sources"]} survive a year in {y0}–{y1}' if y0 != y1 else f'{cov[0]["sources"]} {N["sources"]} survive for {y0}')
    pages, issues = sum(c['pages'] or 0 for c in cov), sum(c['issues'] or 0 for c in cov)
    coverage += (f', {pages:,} pages.' if pages else f', {issues:,} {N.get("issue", "issue")}s.') + (f' Thin years: {", ".join(str(c["year"]) for c in thin)}: a gap in the archive, not silence.' if thin else '')
    return stars, coverage, sum(counts.values())


def site_link(pack, view, years, evidence, colour, min_sources, angle):
    site = pack.ns.get('site') or {}
    if not site.get('base'): return None
    q = {'view': view, 'years': years, 'min': min_sources, 'evidence': 'all' if evidence == 'all' else 'checked', 'colour': 'region' if colour == 'region' else 'off', 'drift': 'off'}
    if angle == 'side': q['angle'] = 'side'
    return site['base'] + 'telescope.html?' + urlencode(q)


def _check(view, theme, background, evidence, colour, angle):
    if view not in VIEWS: raise ValueError('view is place, topic or orbit')
    if theme not in ('dark', 'light'): raise ValueError('theme is dark (the night sky) or light (dark stars for a white page)')
    if background not in ('transparent', 'solid'): raise ValueError('background is transparent or solid (the theme\'s own colour)')
    if evidence not in ('all', 'reviewed'): raise ValueError('evidence is all (both tiers) or reviewed (AI-reviewed stories only)')
    if colour not in ('tier', 'region'): raise ValueError('colour is tier or region')
    if angle not in ('front', 'side'): raise ValueError('angle is front or side')


def words(pack, view, years_txt, y0, y1, theme, evidence, colour, min_sources, stars, coverage):
    tiers = pack.tiers()
    period = str(y0) if y0 == y1 else f'{y0}–{y1}'
    project = (pack.ns.get('credit') or {}).get('project') or pack.meta.get('title', 'Night Sky')
    N = nouns(pack)
    by = {'place': f'{N["place"]} first {N["verb"]}', 'topic': 'topic', 'orbit': 'time of year'}[view]
    title = f'{project}: the {N["stories"]} of {period}, by {by}'
    many = f'{min_sources} or more {N["sources"]}' if min_sources > 1 else f'any number of {N["sources"]}'
    about = (f'Every {N["story"]} {N["verb"]} by {many} and first {N["verb"]} in {period} is a star: {stars}. Depth is time: the further away, '
             f'the earlier. Across, each star is placed by {view_words(pack, view)}; larger stars were {N["verb"]} by more {N["sources"]}.')
    if (pack.ns.get('provenance') or {}).get('coverage_basis') == 'items':
        about += ' The coverage of this collection is known only from its items: a date with no item cannot be told from a date that was not collected.'
    warm = f'warm is {tiers["reviewed"]["label"]}' if 'reviewed' in tiers else ''
    grey = f'cool grey is {tiers["matched"]["label"]}' if 'matched' in tiers else ''
    evidence_txt = (f'Colour: {"; ".join(x for x in (warm, grey) if x)}.' if colour == 'tier'
                    else f'Colour: the region of the {N["place"]} where each was first {N["verb"]}. The tiers are drawn alike ({stars}).')
    if evidence == 'reviewed' and 'reviewed' in tiers: evidence_txt = f'Only {tiers["reviewed"]["label"]} {N["stories"]} are drawn. ' + evidence_txt
    return title, about, evidence_txt + f' Observed facts only: who {N["verb"]} what, when and where; never who copied whom.'


def make_sky_image(pack, view='place', years='all', theme='dark', background='transparent', evidence='all', colour='tier', min_sources=None, angle='front',
                   labels=True, size=None, width=None, height=None, unit=None, dpi=None, scale=None, name=None):
    _check(view, theme, background, evidence, colour, angle)
    spec = size_spec(size, width, height, unit, dpi, scale)
    w, h = spec['w'], spec['h'] or spec['w'] * 9 / 16
    y0, y1, years_txt = parse_years(pack, years)
    min_sources = default_min(pack, min_sources); check_view(pack, view)
    ctx = deliver.context(pack)
    stars, coverage, n = window_facts(pack, y0, y1, evidence, min_sources)
    title, about, evidence_txt = words(pack, view, years_txt, y0, y1, theme, evidence, colour, min_sources, stars, coverage)
    link = site_link(pack, view, years_txt, evidence, colour, min_sources, angle)
    out = deliver.folder(name or f'{ctx["date"].isoformat()}_sky_{view}_{deliver.slug(years_txt)}_{theme}' + ('' if background == 'transparent' else '_solid'))
    base = f'sky_{view}_{deliver.slug(years_txt)}_{theme}'
    sj = sky_json(pack)
    q = {'src': '/data/' + sj.name, 'view': view, 'years': years_txt, 'theme': theme, 'background': background, 'evidence': evidence, 'colour': colour,
         'min': min_sources, 'angle': angle, 'labels': 'on' if labels else 'off', 'interactive': 'off'}
    png = out / f'{base}.png'
    cmd = [node(), str(SKY / 'render.mjs'), '--serve', str(SKY), '--serve', f'{sj.parent}=/data/', '--url', 'render.html?' + urlencode(q),
           '--width', str(round(w)), '--height', str(round(h)), '--scale', f'{spec["scale"]:g}', '--out', str(png)] + (['--transparent'] if background == 'transparent' else [])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    result = json.loads((r.stdout.strip().splitlines() or ['{}'])[-1] or '{}')
    if r.returncode or 'error' in result: raise RuntimeError(f'the sky could not be drawn: {result.get("error") or r.stderr[-400:]}')
    size_words = (f'{spec["width"]} x {round(h / UNITS[spec["unit"]], 2) if spec["unit"] != "px" else round(h)} {spec["unit"]}'
                  + (f' at {round(spec["dpi"])} dpi' if spec['unit'] != 'px' else (f' (PNG at {spec["scale"]:g}x)' if spec['scale'] != 1 else '')))
    links = [('The same view in the Telescope', link)] if link else []
    meta_d = deliver.delivery_meta(ctx, 'sky', title, about, evidence_txt, coverage, links,
                                   {'view': view, 'years': years_txt, 'theme': theme, 'background': background, 'evidence': evidence, 'colour': colour,
                                    'min_newspapers': min_sources, 'angle': angle, 'size': size_words, 'stars': n})
    alt = f'{about} {evidence_txt} Coverage: {coverage}'
    meta = {'delivery': meta_d, 'png': {'Title': title, 'Author': ctx['credit'].get('credit_name'), 'Description': alt, 'Copyright': ctx['credit']['line'],
                                        'Source': '; '.join(u['title'] for u in deliver._sources(ctx)), 'Creation Time': ctx['date'].isoformat(),
                                        'Software': ctx.get('tool_line') or f'Night Sky kit {__version__} and sky engine', 'Disclaimer': ctx['credit'].get('terms')}}
    save_png(Image.open(png).convert('RGBA'), png, meta, spec['dpi'])
    cap = (f'{title}. {about} {evidence_txt} Coverage: {coverage} Source: {ctx["credit"]["line"]}. {ctx["credit"].get("data_line", "")}.' + (f' {ctx["tool_line"]}.' if ctx.get('tool_line') else ''))
    (out / 'embed.html').write_text(deliver.embed_html(png.name, alt, cap, link, round(w), round(h)), encoding='utf8')
    how = ('Each star is one story. The frames receding into the picture are earlier and earlier times; the front frame is "now", '
           f'the last day of {y1}. Across: {view_words(pack, view)}. The key at the foot names the colours; the credit is at the foot too.')
    live = ('To put the live sky (turnable, zoomable) on a web page instead of this picture, ask for a sky bundle (make_sky_bundle): a folder with the engine '
            'and the data, used with two lines of HTML.')
    files = [png, out / 'embed.html', out / 'README.md', out / 'CREDIT.txt']
    (out / 'README.md').write_text(deliver.readme(title, about, [('How to read it', how), ('The evidence', evidence_txt), ('Coverage', coverage),
                                                                 ('A caption you can use', cap), ('The live sky', live),
                                                                 ('Files', '\n'.join(f'- `{f.name}`' for f in files))], ctx, 'figure', None, links), encoding='utf8')
    (out / 'CREDIT.txt').write_text(deliver.credit_txt(ctx, 'figure'), encoding='utf8')
    return {'folder': str(out), 'files': [str(f) for f in files], 'title': title, 'about': about, 'evidence': evidence_txt, 'coverage': coverage,
            'credit': ctx['credit']['line'], 'cite': deliver.cite(ctx, 'figure'), 'links': dict(links), 'size': size_words, 'caption': cap, 'png': str(png)}


BUNDLE_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<!-- The two lines that put the sky on any page: the script (once per page), and the element (as many as you like). -->
<script type="module" src="nightsky-sky.js"></script>
<style>body{{margin:0;padding:2rem;font:16px/1.5 system-ui,sans-serif;background:{page};color:{ink}}} main{{max-width:72rem;margin:auto}} night-sky{{border-radius:8px}}</style>
</head>
<body>
<main>
<h1 style="font-size:1.4rem">{title}</h1>
<night-sky src="sky.json" {attrs}></night-sky>
<p style="font-size:.9rem;opacity:.85">{caption}</p>
</main>
</body>
</html>
"""


def make_sky_bundle(pack, view='place', years='all', theme='dark', background='solid', evidence='all', colour='tier', min_sources=None, angle='front', name=None):
    _check(view, theme, background, evidence, colour, angle)
    y0, y1, years_txt = parse_years(pack, years)
    min_sources = default_min(pack, min_sources); check_view(pack, view)
    ctx = deliver.context(pack)
    stars, coverage, n = window_facts(pack, y0, y1, evidence, min_sources)
    title, about, evidence_txt = words(pack, view, years_txt, y0, y1, theme, evidence, colour, min_sources, stars, coverage)
    link = site_link(pack, view, years_txt, evidence, colour, min_sources, angle)
    out = deliver.folder(name or f'{ctx["date"].isoformat()}_sky-bundle_{view}_{deliver.slug(years_txt)}_{theme}')
    (out / 'lib').mkdir(exist_ok=True)
    shutil.copyfile(SKY / 'nightsky-sky.js', out / 'nightsky-sky.js')
    shutil.copyfile(SKY / 'lib' / 'three.module.js', out / 'lib' / 'three.module.js')
    shutil.copyfile(SKY / 'render.html', out / 'render.html')
    shutil.copyfile(sky_json(pack), out / 'sky.json')
    attrs = {'view': view, 'years': years_txt, 'theme': theme, 'background': background, 'evidence': evidence, 'colour': colour, 'min': min_sources, 'angle': angle}
    attr_txt = ' '.join(f'{k}="{v}"' for k, v in attrs.items())
    cap = f'{about} {evidence_txt} Coverage: {coverage} {ctx["credit"]["line"]}. {ctx["credit"].get("data_line", "")}.' + (f' {ctx["tool_line"]}.' if ctx.get('tool_line') else '')
    import html as H
    (out / 'index.html').write_text(BUNDLE_PAGE.format(title=H.escape(title), attrs=attr_txt, caption=H.escape(cap), page='#ffffff' if theme == 'light' else '#050711',
                                                       ink='#141a26' if theme == 'light' else '#edf2ff'), encoding='utf8')
    shutil.copyfile(HOME / 'LICENSE', out / 'LICENSE')
    shutil.copyfile(HOME / 'LICENSE-DATA.md', out / 'LICENSE-DATA.md')
    (out / 'CREDIT.txt').write_text(deliver.credit_txt(ctx, 'sky'), encoding='utf8')
    use = (f'1. Put this folder on your web server (any static host: GitHub Pages, Netlify, your own site). It must be served over http(s), not opened from disk.\n'
           f'2. In your page, once: `<script type="module" src="nightsky-sky.js"></script>`\n'
           f'3. Where the sky goes: `<night-sky src="sky.json" {attr_txt}></night-sky>`\n\n'
           'The element takes the width you give it and a 16:9 height unless you set one (CSS). Its attributes: `view` place|topic|orbit, `years` 1776 or '
           '1771-1780 or all, `theme` dark|light, `background` solid|transparent, `evidence` all|reviewed, `colour` tier|region, `min` (newspapers), `angle` '
           'front|side, `size` (star size, %), `drift` on|off, `labels` on|off, `interactive` on|off. A drag turns the sky, Ctrl and the wheel (or a pinch) zooms, '
           'a double click sets it back. Several skies can share one page.\n\n'
           'Where only an iframe is allowed (some blogs and notebooks): `<iframe src="render.html?src=sky.json&view=orbit&years=1776" width="960" height="540"></iframe>`.\n\n'
           'In slides: PowerPoint, Keynote and Google Slides cannot run a live page; use a picture of the sky (make_sky_image, a PNG with a transparent background if '
           'you like). A deck made of HTML (reveal.js and the like) takes the element as it is.')
    files = ['index.html', 'nightsky-sky.js', 'lib/three.module.js', 'sky.json', 'render.html', 'README.md', 'CREDIT.txt', 'LICENSE', 'LICENSE-DATA.md']
    (out / 'README.md').write_text(deliver.readme(f'The night sky, ready for a web page: {title}', about,
                                                  [('Put it on a page', use), ('The evidence', evidence_txt), ('Coverage', coverage),
                                                   ('Licences', 'The engine (`nightsky-sky.js`) is MIT (`LICENSE`); three.js (`lib/three.module.js`) is MIT, (c) 2010-2023 Three.js Authors; '
                                                                'the data (`sky.json`) is CC BY 4.0 (`LICENSE-DATA.md`). The credit at the foot of the sky is part of it: keep it when you publish.'),
                                                   ('Files', '\n'.join(f'- `{f}`' for f in files))], ctx, 'sky', None, [('The same view in the Telescope', link)] if link else []),
                                    encoding='utf8')
    mb = sum(p.stat().st_size for p in out.rglob('*') if p.is_file()) / 1e6
    return {'folder': str(out), 'files': [str(out / f) for f in files], 'title': title, 'about': about, 'evidence': evidence_txt, 'coverage': coverage,
            'credit': ctx['credit']['line'], 'cite': deliver.cite(ctx, 'sky'), 'links': {'The same view in the Telescope': link} if link else {},
            'size': f'{mb:.1f} MB', 'snippet': f'<script type="module" src="nightsky-sky.js"></script>\n<night-sky src="sky.json" {attr_txt}></night-sky>'}


def ffmpeg():
    # an environment variable, the PATH, then an ffmpeg that pip's imageio-ffmpeg put in a virtual environment under ~/.venvs
    venvs = sorted(str(f) for f in Path.home().glob('.venvs/*/[Ll]ib/**/imageio_ffmpeg/binaries/ffmpeg*') if f.is_file())
    for c in (os.environ.get('NIGHTSKY_FFMPEG'), shutil.which('ffmpeg'), *venvs):
        if c and Path(c).exists(): return c
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise FileNotFoundError('a film of the sky needs ffmpeg: install it, or set NIGHTSKY_FFMPEG')


def make_sky_video(pack, view='place', years='all', lookback=1, seconds=12, fps=30, theme='dark', evidence='all', colour='tier', min_sources=None,
                   angle='front', size=None, width=None, height=None, unit=None, dpi=None, scale=None, name=None):
    """A short film (MP4) for slides: time passes, as in the site's Drift. "Now" moves from 1 January of the first year to 31 December of the last,
    and the sky looks back `lookback` years from it, so stories arrive at the front and recede into the past."""
    import tempfile
    _check(view, theme, 'solid', evidence, colour, angle)
    spec = size_spec(size or ('slide' if width is None else None), width, height, unit, dpi, scale)
    w, h = spec['w'], spec['h'] or spec['w'] * 9 / 16
    y0, y1, years_txt = parse_years(pack, years)
    lookback = max(.25, min(10.0, float(lookback or 1))); seconds = max(2.0, min(60.0, float(seconds or 12))); fps = int(fps or 30)
    frames = int(round(seconds * fps))
    min_sources = default_min(pack, min_sources); check_view(pack, view)
    ctx = deliver.context(pack)
    stars, coverage, n = window_facts(pack, y0, y1, evidence, min_sources)
    title, about, evidence_txt = words(pack, view, years_txt, y0, y1, theme, evidence, colour, min_sources, stars, coverage)
    title = title.replace('the stories of', 'time passing through')
    about = (f'Time passes from 1 January {y0} to 31 December {y1} in {seconds:g} seconds; the sky looks back {lookback:g} '
             f'year{"s" * (lookback != 1)} from each moment, so stories arrive at the front as they are first printed and recede into the past. ') + about
    out = deliver.folder(name or f'{ctx["date"].isoformat()}_sky-film_{view}_{deliver.slug(years_txt)}_{theme}')
    base = f'sky-film_{view}_{deliver.slug(years_txt)}_{theme}'
    sj = sky_json(pack)
    q = {'src': '/data/' + sj.name, 'view': view, 'lookback': f'{lookback:g}', 'now': f'{y0}-01-01', 'theme': theme, 'background': 'solid', 'evidence': evidence,
         'colour': colour, 'min': min_sources, 'angle': angle, 'interactive': 'off'}
    t0 = int(datetime.datetime(y0, 1, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)
    t1 = int(datetime.datetime(y1, 12, 31, tzinfo=datetime.timezone.utc).timestamp() * 1000)
    js = (f"const s = document.querySelector('night-sky'); const t = {t0} + ({t1} - {t0}) * (n > 1 ? k / (n - 1) : 1);"
          "s.setAttribute('now', new Date(t).toISOString().slice(0, 10)); s.redraw();")
    tmp = Path(tempfile.mkdtemp(prefix='frames-', dir=HOME / '.cache'))
    try:
        cmd = [node(), str(SKY / 'render.mjs'), '--serve', str(SKY), '--serve', f'{sj.parent}=/data/', '--url', 'render.html?' + urlencode(q),
               '--width', str(round(w)), '--height', str(round(h)), '--scale', f'{spec["scale"]:g}', '--frames', str(frames), '--frame-js', js,
               '--timeout', str(int(60 + frames * .6)), '--out', str(tmp)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120 + frames)
        result = json.loads((r.stdout.strip().splitlines() or ['{}'])[-1] or '{}')
        if r.returncode or 'error' in result: raise RuntimeError(f'the sky could not be filmed: {result.get("error") or r.stderr[-400:]}')
        mp4, poster = out / f'{base}.mp4', out / f'{base}.png'
        c = ctx['credit']
        enc = [ffmpeg(), '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', str(tmp / 'frame_%05d.png'), '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2',
               '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-movflags', '+faststart',
               '-metadata', f'title={title}', '-metadata', f'artist={c.get("credit_name", "")}', '-metadata', f'copyright={c["line"]}',
               '-metadata', f'comment={c.get("data_line", "")}. {c.get("terms", "")}', str(mp4)]
        e = subprocess.run(enc, capture_output=True, text=True, timeout=600)
        if e.returncode: raise RuntimeError('ffmpeg: ' + e.stderr[-400:])
        alt = f'{about} {evidence_txt} Coverage: {coverage}'   # the last frame, as a picture, with the same text inside it as every picture
        meta = {'delivery': deliver.delivery_meta(ctx, 'sky film', title, about, evidence_txt, coverage, [], {'view': view, 'years': years_txt, 'frame': 'last'}),
                'png': {'Title': title, 'Author': c.get('credit_name'), 'Description': alt, 'Copyright': c['line'], 'Source': '; '.join(u['title'] for u in deliver._sources(ctx)),
                        'Creation Time': ctx['date'].isoformat(), 'Software': ctx.get('tool_line') or f'Night Sky kit {__version__} and sky engine', 'Disclaimer': c.get('terms')}}
        save_png(Image.open(tmp / f'frame_{frames - 1:05d}.png').convert('RGBA'), poster, meta, spec['dpi'])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    link = site_link(pack, view, years_txt, evidence, colour, min_sources, angle)
    links = [('The same years in the Telescope', link)] if link else []
    cap = f'{title}. {about} {evidence_txt} Coverage: {coverage} Source: {ctx["credit"]["line"]}. {ctx["credit"].get("data_line", "")}.' + (f' {ctx["tool_line"]}.' if ctx.get('tool_line') else '')
    import html as H
    (out / 'embed.html').write_text(
        f'<!-- A Newspaper Night Sky film. Keep the files beside the page, and the caption\'s credit when you publish. In slides, insert the MP4 itself. -->\n'
        f'<figure style="margin:1em 0;max-width:{round(w)}px">\n  <video src="{mp4.name}" poster="{poster.name}" controls muted playsinline width="{round(w)}" height="{round(h)}" '
        f'style="display:block;width:100%;height:auto" aria-label="{H.escape(about)}"></video>\n  <figcaption style="font-size:.85em;line-height:1.4">{H.escape(cap)}</figcaption>\n</figure>\n',
        encoding='utf8')
    size_words = f'{round(w * spec["scale"])} x {round(h * spec["scale"])} px, {seconds:g} s at {fps} frames a second'
    files = [mp4, poster, out / 'embed.html', out / 'README.md', out / 'CREDIT.txt']
    (out / 'README.md').write_text(deliver.readme(title, about, [('The evidence', evidence_txt), ('Coverage', coverage), ('A caption you can use', cap),
                                                                 ('In slides', 'PowerPoint, Keynote and Google Slides insert an MP4 as a video. The film\'s last frame, '
                                                                               'as a picture, is beside it for a slide that cannot play video.'),
                                                                 ('Files', '\n'.join(f'- `{f.name}`' for f in files))], ctx, 'film', None, links), encoding='utf8')
    (out / 'CREDIT.txt').write_text(deliver.credit_txt(ctx, 'film'), encoding='utf8')
    return {'folder': str(out), 'files': [str(f) for f in files], 'title': title, 'about': about, 'evidence': evidence_txt, 'coverage': coverage,
            'credit': ctx['credit']['line'], 'cite': deliver.cite(ctx, 'film'), 'links': dict(links), 'size': size_words, 'caption': cap, 'png': str(poster),
            'mb': round(mp4.stat().st_size / 1e6, 1)}
