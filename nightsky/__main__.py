"""The Night Sky kit on the command line (run from the kit's folder):

    python -m nightsky build SRC [OUT] [--coverage-from-items]   your tables -> a checked pack (OUT: deliveries/packs/NAME)
    python -m nightsky check PACK                                 check a built pack
    python -m nightsky sky PACK [options]                         the live sky for a web page: a folder to upload
    python -m nightsky image PACK [options] [--size web]          a picture of the sky (PNG, transparent unless --background solid)
    python -m nightsky video PACK [options] [--seconds 12]        a short film of the sky (MP4)
    python -m nightsky skyfile PACK OUT.json                      only the sky file, for an engine you host yourself

Options for the sky: --view place|topic|orbit --years all|1776|1771-1780 --theme dark|light --background solid|transparent
--evidence all|reviewed --colour tier|region --min N --angle front|side --name FOLDER_NAME. Deliveries go under
NIGHTSKY_DELIVERIES (default: deliveries/ in the kit's folder)."""
import json, sys
from pathlib import Path


def opts(argv):
    pos, kw, flags = [], {}, set()
    it = iter(argv)
    for a in it:
        if a.startswith('--'):
            k = a[2:].replace('-', '_')
            if k in ('coverage_from_items',): flags.add(k)
            else: kw[k] = next(it, '')
        else: pos.append(a)
    return pos, kw, flags


def main(argv):
    if not argv or argv[0] in ('-h', '--help', 'help'):
        print(__doc__); return 0
    cmd, (pos, kw, flags) = argv[0], opts(argv[1:])
    from . import deliver
    if cmd == 'build':
        from .build import build
        if not pos: print('give the folder of your tables'); return 2
        src = Path(pos[0])
        name = json.loads((src / 'nightsky.json').read_text(encoding='utf-8-sig')).get('name', src.name) if (src / 'nightsky.json').exists() else src.name
        out = Path(pos[1]) if len(pos) > 1 else deliver.root() / 'packs' / name
        report, built = build(src, out, 'coverage_from_items' in flags)
        print(report.text()); return 0 if report.ok else 1
    if cmd == 'check':
        from .build import check
        report = check(pos[0]); print(report.text()); return 0 if report.ok else 1
    from .pack import open_pack
    pack = open_pack(pos[0])
    if cmd == 'skyfile':
        from .skyfile import sky_file
        out = Path(pos[1] if len(pos) > 1 else 'sky.json')
        out.write_text(json.dumps(sky_file(pack), ensure_ascii=False, separators=(',', ':')), encoding='utf8'); print(out); return 0
    from . import sky
    common = {k: kw[k] for k in ('view', 'years', 'theme', 'evidence', 'colour', 'angle', 'name') if k in kw}
    if 'min' in kw: common['min_sources'] = int(kw['min'])
    size = {k: (float(kw[k]) if k in ('width', 'height', 'dpi', 'scale') else kw[k]) for k in ('size', 'width', 'height', 'unit', 'dpi', 'scale') if k in kw}
    if cmd == 'sky': m = sky.make_sky_bundle(pack, background=kw.get('background', 'solid'), **common)
    elif cmd == 'image': m = sky.make_sky_image(pack, background=kw.get('background', 'transparent'), **common, **size)
    elif cmd == 'video': m = sky.make_sky_video(pack, seconds=float(kw.get('seconds', 12)), lookback=float(kw.get('lookback', 1)), **common, **size)
    else: print(f'unknown command {cmd}'); print(__doc__); return 2
    print(m['title']); print(m['about']); print('Coverage:', m['coverage']); print('Credit:', m['credit']); print('Folder:', m['folder'])
    if m.get('snippet'): print('\nPut the folder on your website, then in your page:\n' + m['snippet'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
