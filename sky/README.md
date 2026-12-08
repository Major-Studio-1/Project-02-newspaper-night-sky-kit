# The sky engine

The night sky of the site's Telescope (https://newspapers.icare.love/telescope.html), as one element any web page can hold. It draws from a **sky file** made from a Night Sky data pack, so it can show this archive or anyone's own data in the same shape.

```html
<script type="module" src="nightsky-sky.js"></script>
<night-sky src="sky.json" view="orbit" years="1776"></night-sky>
```

Every story is a star. Depth is time: the further away, the earlier. Across, the stars are arranged by **place** (the town where each story was first printed in the archive, a map with north up), **topic** (a wedge of the ring of topics) or **orbit** (the day of the year, around the ring). Larger stars were printed by more newspapers. Warm stars are AI-reviewed against the page scans; cool grey ones are matched by algorithm, not reviewed. The tiers' key and the credit are drawn at the foot of the sky, always.

From this archive's pack the engine draws the site's own sky: the sky file holds the same values as the site's `telescope.json`, all 16 columns of all 48,406 stars, and the placement, shaders and camera are the Telescope's. The site's controls are not part of it: no search, timeline or story panel.

## Attributes

| Attribute | Values | Default |
|---|---|---|
| `src` | the sky file's address | (required) |
| `view` | `place`, `topic`, `orbit` | `place` |
| `years` | `1776`, `1771-1780`, `all` | `all` |
| `now`, `lookback` | a date (`1776-07-04`) and the years to look back from it | from `years` |
| `angle` | `front`, `side` (the tunnel of time a little from the side) | `front` |
| `evidence` | `all` (both tiers), `reviewed` | `all` |
| `long` | `on` shows texts printed again and again (advertisements, notices) | `off` |
| `min` | the fewest newspapers a story was printed by | `3` |
| `colour` | `tier`, `region` (where first printed) | `tier` |
| `theme` | `dark` (the site's sky), `light` (dark stars for a white page) | `dark` |
| `background` | `solid`, `transparent` (the page shows through) | `solid` |
| `size` | star size, in % | `100` |
| `drift` | `on`: time passes slowly, as on the site | `off` |
| `labels` | `off` hides frames, years, towns, topic names and months (not the key or the credit) | `on` |
| `interactive` | `off`: no drag or zoom | `on` |
| `pixel-ratio` | the canvas's pixels per CSS pixel | the screen's, at most 2 |

A drag turns the sky; Ctrl (or ⌘) with the wheel, or a pinch, zooms, and the wheel alone scrolls the page; a double click sets the view back. The element is 16:9 unless its height is set. Its words and stars are sized by its own box, not by the window. It draws only when something changes, and stops when it is off screen. Several skies can share a page, and they share one copy of the data. The element has `role="img"` and an `aria-label` that says what it shows. It sets `data-ready="1"` and fires `nightsky-ready` once it has drawn; `redraw()` draws at once.

## Files

| File | What it is |
|---|---|
| `nightsky-sky.js` | The engine (an ES module; MIT License, (c) 2026 Haolong) |
| `lib/three.module.js` | three.js r160 (MIT License, (c) 2010-2023 Three.js Authors), loaded from beside the engine: no CDN |
| `render.html` | One sky filling the window, its attributes from the address: for iframes and for the renderer |
| `render.mjs` | Photographs a page with headless Edge or Chrome (Node 22+, no packages): a PNG, transparent if asked, or the frames of a film |

A sky file comes from a pack: `python -m nightsky.skyfile PACK sky.json` (from the kit's folder). For this archive it is 7.7 MB. The MCP server makes it when it is needed (`make_sky_image`, `make_sky_video`, `make_sky_bundle`).

## Pictures and films

`render.mjs` serves the folders it is given on `127.0.0.1` for the run only, starts the browser with a profile of its own and a port the system chooses, so that it never meets another headless browser, and closes both at the end:

```
node render.mjs --serve sky --serve DIR_OF_SKY_JSON=/data/ --url "render.html?src=/data/sky.json&view=orbit&years=1776" --width 1920 --height 1080 --transparent --out sky.png
```

With `--frames N --frame-js "..."`, it runs the script for each frame (`k` of `n`) and saves `frame_00000.png` and on; the kit then makes an MP4 with ffmpeg.
