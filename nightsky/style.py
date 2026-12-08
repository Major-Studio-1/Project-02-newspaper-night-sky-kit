"""Colours, type and size: the rules every figure is drawn by.

Two themes. 'dark' is the site's own palette, validated on #050711 (the site's own check).
'light' is for white pages and print, validated on #ffffff with the dataviz validator on 7 December 2026
(README.md, "Colours"). One meaning per colour, in both themes:
  reviewed   the AI-reviewed tier (warm)        matched   the matched tier (cool grey, on purpose below the chroma floor)
  w1 w2 w3   the three weightings of a topic's share (collection-weighted, equal-newspaper, matched-newspaper)
  issue      a surviving issue (coverage), drawn as a tick, never as a dot
Text is drawn only in the inks (ink, ink2), never in a data colour.

Size: a figure's unit r (its rem) follows the canvas, as the site's root size follows the window:
  r = clamp(10, min(5 + 0.009 w, 6 + 0.016 h), 28) CSS pixels, where w and h are the canvas in CSS pixels (96 a inch).
Type, marks, lines and gaps are multiples of r. A PNG has scale = its pixels per CSS pixel (dpi / 96 for print)."""
import os
from pathlib import Path

THEMES = {
    'dark': {'surface': '#050711', 'ink': '#edf2ff', 'ink2': '#8b98b5', 'grid': '#1a2338', 'rule': '#2a3550',
             'reviewed': '#ffe9c2', 'matched': '#aab6cf', 'issue': '#4a5878', 'line': '#a2afc8',
             'w1': '#3987e5', 'w2': '#d95926', 'w3': '#199e70', 'bar': '#56698f', 'thin': '#8b98b5', 'on_mark': '#050711'},
    'light': {'surface': '#ffffff', 'ink': '#141a26', 'ink2': '#5b6478', 'grid': '#e6e9f0', 'rule': '#c9cfdb',
              'reviewed': '#b06a12', 'matched': '#6b7894', 'issue': '#b9c1d0', 'line': '#7d879b',
              'w1': '#2f6fd0', 'w2': '#c4501f', 'w3': '#13845c', 'bar': '#8e9ab3', 'thin': '#5b6478', 'on_mark': '#ffffff'},
}
SURFACES = {'dark': '#050711', 'light': '#ffffff', 'white': '#ffffff', 'black': '#000000'}

# Sizes by name. Pixel sizes are CSS pixels; scale multiplies the PNG's pixels (2: sharp on high-density screens).
# Physical sizes are drawn at 96 CSS pixels an inch, and the PNG gets dpi/96 pixels for each. h None: the height the
# content needs.
PRESETS = {
    'web': {'w': 960, 'h': None, 'unit': 'px', 'scale': 2},       # a web page or an on-screen report
    'slide': {'w': 1920, 'h': 1080, 'unit': 'px', 'scale': 1},    # a 16:9 slide
    'square': {'w': 432, 'h': 432, 'unit': 'px', 'scale': 2.5},   # a square post: 1080 px, drawn for a phone's width
    'column': {'w': 3.5, 'h': None, 'unit': 'in', 'dpi': 300},    # one column of a paper
    'page': {'w': 7.0, 'h': None, 'unit': 'in', 'dpi': 300},      # the full width of a paper's page
    'poster': {'w': 24.0, 'h': None, 'unit': 'in', 'dpi': 150},   # a poster or a wall
}
UNITS = {'px': 1.0, 'in': 96.0, 'cm': 96 / 2.54, 'mm': 96 / 25.4}


def size_spec(preset=None, width=None, height=None, unit=None, dpi=None, scale=None):
    """The canvas in CSS pixels (w, h; h None = as tall as the content needs) and the PNG's scale."""
    if width is None:
        name = preset or 'web'
        if name not in PRESETS: raise ValueError(f'size must be one of {", ".join(PRESETS)}, or give width (and height) with a unit')
        p = PRESETS[name]
        width, unit = p['w'], p['unit']
        height = p['h'] if height is None else height
        dpi = dpi or p.get('dpi'); scale = scale or p.get('scale')
    unit = unit or 'px'
    if unit not in UNITS: raise ValueError(f'unit must be one of {", ".join(UNITS)}')
    k = UNITS[unit]
    if unit == 'px':
        scale = float(scale or 1); dpi = dpi or 96 * scale
    else:
        dpi = dpi or 300; scale = dpi / 96
    w, h = width * k, (height * k if height else None)
    if not (80 <= w <= 12000) or (h is not None and not (60 <= h <= 12000)):
        raise ValueError('the canvas must be about 1 to 120 inches (80 to 12,000 CSS pixels) a side')
    return {'w': float(w), 'h': float(h) if h else None, 'scale': float(scale), 'dpi': float(dpi), 'unit': unit, 'width': width, 'height': height}


def unit_r(w, h=None):
    r = 5 + 0.009 * w
    if h: r = min(r, 6 + 0.016 * h)
    return max(10.0, min(28.0, r))


# ---- fonts: the site's stack (system-ui, -apple-system, "Segoe UI", sans-serif); for PNGs the first found on disk ----
SVG_FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'
_FONT_DIRS = [Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts', Path('/System/Library/Fonts'), Path('/Library/Fonts'),
              Path('/usr/share/fonts/truetype/dejavu'), Path('/usr/share/fonts/TTF')]
_CANDIDATES = {400: ['segoeui.ttf', 'SFNS.ttf', 'Helvetica.ttc', 'DejaVuSans.ttf'],
               600: ['seguisb.ttf', 'segoeuib.ttf', 'SFNS.ttf', 'Helvetica.ttc', 'DejaVuSans-Bold.ttf']}


def font_file(weight):
    env = os.environ.get('NIGHTSKY_FONT_BOLD' if weight >= 600 else 'NIGHTSKY_FONT')
    if env and Path(env).exists(): return Path(env)
    for name in _CANDIDATES[600 if weight >= 600 else 400]:
        for d in _FONT_DIRS:
            if (d / name).exists(): return d / name
    # matplotlib ships DejaVu Sans, when it is installed
    try:
        import matplotlib
        here = Path(matplotlib.get_data_path()) / 'fonts/ttf'
    except Exception:
        here = Path('.')
    f = here / ('DejaVuSans-Bold.ttf' if weight >= 600 else 'DejaVuSans.ttf')
    if f.exists(): return f
    raise FileNotFoundError('no TrueType font found: set NIGHTSKY_FONT (and NIGHTSKY_FONT_BOLD) to a .ttf file')
