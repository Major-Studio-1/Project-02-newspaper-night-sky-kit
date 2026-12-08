"""One drawing, two outputs: a list of marks written as SVG, or painted as a PNG.

Coordinates are CSS pixels of the canvas. The PNG is painted at scale x supersampling and reduced, so edges are smooth.
A transparent PNG is painted twice, on black and on white: the two differ only where a mark lets the page through, which
gives each pixel's exact opacity (difference matting). A 'knockout' colour (the surface ring around a mark) is the page
colour itself: the page shows through it, whatever colour the page is."""
import html, json
from xml.sax.saxutils import escape as xesc

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

from .style import SVG_FONT, THEMES, font_file

SS = 3   # supersampling


def _hex(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def num(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.')
    return '0' if s == '-0' else s


class Canvas:
    def __init__(self, w, h, theme='light', scale=1.0):
        self.w, self.h, self.theme, self.scale = float(w), float(h), theme, float(scale)
        self.t = THEMES[theme]
        self.ops = []
        self._fonts = {}

    # ---- colour and type ----
    def colour(self, c):
        return c if c == 'knockout' else (self.t.get(c) or c)

    def _font(self, weight, px):
        key = (600 if weight >= 600 else 400, int(round(px)))
        if key not in self._fonts:
            self._fonts[key] = ImageFont.truetype(str(font_file(key[0])), max(1, key[1]))
        return self._fonts[key]

    def text_width(self, s, size, weight=400):
        return self._font(weight, 200).getlength(s) * size / 200

    def wrap(self, s, size, width, weight=400):
        """Greedy line breaks within width; a word longer than the line is kept whole."""
        lines, cur = [], ''
        for word in s.split():
            trial = (cur + ' ' + word).strip()
            if cur and self.text_width(trial, size, weight) > width:
                lines.append(cur); cur = word
            else:
                cur = trial
        if cur: lines.append(cur)
        return lines

    def fit(self, s, size, width, weight=400):
        """s, shortened with an ellipsis until it fits width."""
        if self.text_width(s, size, weight) <= width: return s
        while s and self.text_width(s + '…', size, weight) > width: s = s[:-1]
        return s.rstrip(' ,;:·') + '…'

    # ---- marks ----
    def line(self, x1, y1, x2, y2, color, width, opacity=1.0, cap='butt'):
        self.ops.append(('line', (x1, y1, x2, y2), self.colour(color), width, opacity, cap))

    def polyline(self, pts, color, width, opacity=1.0):
        if len(pts) > 1: self.ops.append(('poly', tuple(pts), self.colour(color), width, opacity))

    def rect(self, x, y, w, h, color, opacity=1.0, radius=0.0, top_only=False, tip=None):
        if w > 0 and h > 0: self.ops.append(('rect', (x, y, w, h), self.colour(color), opacity, min(radius, w / 2, h), top_only, tip))

    def circle(self, cx, cy, r, color, opacity=1.0, ring=0.0, tip=None):
        """A dot; ring > 0 puts a ring of the page's colour around it (the gap that keeps overlapping dots apart)."""
        self.ops.append(('circle', (cx, cy, r), self.colour(color), opacity, ring, tip))

    def text(self, x, y, s, size, color='ink', anchor='start', weight=400, tip=None):
        if s: self.ops.append(('text', (x, y), str(s), size, self.colour(color), anchor, weight, tip))

    # ---- SVG ----
    def to_svg(self, meta, background=None, width_attr=None, height_attr=None):
        W, H = num(self.w), num(self.h)
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_attr or W}" height="{height_attr or H}" viewBox="0 0 {W} {H}" '
               f'role="img" aria-labelledby="fig-title fig-desc">',
               f'<title id="fig-title">{xesc(meta["title"])}</title><desc id="fig-desc">{xesc(meta["description"])}</desc>',
               '<metadata><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:dc="http://purl.org/dc/elements/1.1/">'
               '<rdf:Description rdf:about="">' + ''.join(f'<dc:{k}>{xesc(str(v))}</dc:{k}>' for k, v in meta['dc'].items()) +
               '</rdf:Description></rdf:RDF>'
               f'<nightsky xmlns="https://newspapers.icare.love/ns/delivery">{xesc(json.dumps(meta["delivery"], ensure_ascii=False))}</nightsky></metadata>',
               f'<style>text{{font-family:{SVG_FONT};}}</style>']
        page = background or self.t['surface']
        if background: out.append(f'<rect width="100%" height="100%" fill="{background}"/>')
        for op in self.ops:
            kind = op[0]
            if kind == 'line':
                (x1, y1, x2, y2), c, w, o, cap = op[1:]
                out.append(f'<line x1="{num(x1)}" y1="{num(y1)}" x2="{num(x2)}" y2="{num(y2)}" stroke="{c}" stroke-width="{num(w)}"'
                           + (f' stroke-opacity="{num(o)}"' if o < 1 else '') + (f' stroke-linecap="{cap}"' if cap != 'butt' else '') + '/>')
            elif kind == 'poly':
                pts, c, w, o = op[1:]
                out.append(f'<polyline points="{" ".join(num(x) + "," + num(y) for x, y in pts)}" fill="none" stroke="{c}" stroke-width="{num(w)}" '
                           f'stroke-linejoin="round" stroke-linecap="round"' + (f' stroke-opacity="{num(o)}"' if o < 1 else '') + '/>')
            elif kind == 'rect':
                (x, y, w, h), c, o, r, top, tip = op[1:]
                fill = page if c == 'knockout' else c
                op_ = f' fill-opacity="{num(o)}"' if o < 1 else ''
                tt = f'<title>{xesc(tip)}</title>' if tip else ''
                if r and top:
                    d = (f'M{num(x)},{num(y + h)}V{num(y + r)}Q{num(x)},{num(y)} {num(x + r)},{num(y)}H{num(x + w - r)}'
                         f'Q{num(x + w)},{num(y)} {num(x + w)},{num(y + r)}V{num(y + h)}Z')
                    out.append(f'<path d="{d}" fill="{fill}"{op_}>{tt}</path>')
                else:
                    out.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}"' + (f' rx="{num(r)}"' if r else '') + f' fill="{fill}"{op_}>{tt}</rect>')
            elif kind == 'circle':
                (cx, cy, r), c, o, ring, tip = op[1:]
                tt = f'<title>{xesc(tip)}</title>' if tip else ''
                ring_ = f' stroke="{page}" stroke-width="{num(ring)}" paint-order="stroke"' if ring else ''
                out.append(f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(r)}" fill="{c}"' + (f' fill-opacity="{num(o)}"' if o < 1 else '') + f'{ring_}>{tt}</circle>')
            elif kind == 'text':
                (x, y), s, size, c, anchor, weight, tip = op[1:]
                tt = f'<title>{xesc(tip)}</title>' if tip else ''
                out.append(f'<text x="{num(x)}" y="{num(y)}" font-size="{num(size)}" fill="{c}"' + (f' text-anchor="{anchor}"' if anchor != 'start' else '')
                           + (f' font-weight="{weight}"' if weight != 400 else '') + f'>{tt}{html.escape(s, quote=False)}</text>')
        out.append('</svg>')
        return '\n'.join(out)

    # ---- PNG ----
    def _paint(self, page_rgb):
        k = self.scale * SS
        im = Image.new('RGB', (max(1, round(self.w * k)), max(1, round(self.h * k))), page_rgb)
        d = ImageDraw.Draw(im, 'RGBA')

        def rgba(c, o=1.0):
            return (*(page_rgb if c == 'knockout' else _hex(c)), int(round(255 * o)))
        for op in self.ops:
            kind = op[0]
            if kind == 'line':
                (x1, y1, x2, y2), c, w, o, cap = op[1:]
                wp = max(1, round(w * k))
                d.line([(x1 * k, y1 * k), (x2 * k, y2 * k)], fill=rgba(c, o), width=wp)
                if cap == 'round' and o >= 1:
                    for x, y in ((x1, y1), (x2, y2)): d.ellipse([x * k - wp / 2, y * k - wp / 2, x * k + wp / 2, y * k + wp / 2], fill=rgba(c, o))
            elif kind == 'poly':
                pts, c, w, o = op[1:]
                wp = max(1, round(w * k))
                if o >= 1:
                    d.line([(x * k, y * k) for x, y in pts], fill=rgba(c, o), width=wp, joint='curve')
                    for x, y in (pts[0], pts[-1]): d.ellipse([x * k - wp / 2, y * k - wp / 2, x * k + wp / 2, y * k + wp / 2], fill=rgba(c, o))
                else:   # a translucent line drawn whole on its own layer, so its joints do not darken
                    layer = Image.new('L', im.size, 0)
                    ImageDraw.Draw(layer).line([(x * k, y * k) for x, y in pts], fill=255, width=wp, joint='curve')
                    im.paste(Image.new('RGB', im.size, _hex(c)), (0, 0), layer.point(lambda v: int(v * o)))
            elif kind == 'rect':
                (x, y, w, h), c, o, r, top, _ = op[1:]
                box = [x * k, y * k, (x + w) * k - 1, (y + h) * k - 1]
                if r: d.rounded_rectangle(box, radius=r * k, fill=rgba(c, o), corners=(True, True, False, False) if top else None)
                else: d.rectangle(box, fill=rgba(c, o))
            elif kind == 'circle':
                (cx, cy, r), c, o, ring, _ = op[1:]
                if ring:
                    R = (r + ring / 2) * k
                    d.ellipse([cx * k - R, cy * k - R, cx * k + R, cy * k + R], fill=rgba('knockout'))
                d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=rgba(c, o))
            elif kind == 'text':
                (x, y), s, size, c, anchor, weight, _ = op[1:]
                d.text((x * k, y * k), s, font=self._font(weight, size * k), fill=rgba(c), anchor={'start': 'ls', 'middle': 'ms', 'end': 'rs'}[anchor])
        size = (max(1, round(self.w * self.scale)), max(1, round(self.h * self.scale)))
        return im.resize(size, Image.Resampling.LANCZOS)

    def to_png(self, background=None):
        """RGBA image. background None: transparent (the page shows through); else a page colour (#rrggbb)."""
        if background:
            return self._paint(_hex(background)).convert('RGBA')
        import numpy as np
        b = np.asarray(self._paint((0, 0, 0)), dtype=np.float64)
        w = np.asarray(self._paint((255, 255, 255)), dtype=np.float64)
        alpha = np.clip(1 - (w - b).mean(axis=2) / 255, 0, 1)
        rgb = np.where(alpha[..., None] > 1e-6, b / np.maximum(alpha[..., None], 1e-6), 0)
        out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).round().astype(np.uint8)
        return Image.fromarray(out, 'RGBA')


def save_png(img, path, meta, dpi):
    info = PngImagePlugin.PngInfo()
    for key in ('Title', 'Author', 'Description', 'Copyright', 'Source', 'Creation Time', 'Software', 'Disclaimer'):
        if meta['png'].get(key): info.add_itxt(key, str(meta['png'][key]))
    info.add_itxt('Comment', json.dumps(meta['delivery'], ensure_ascii=False))
    img.save(path, 'PNG', pnginfo=info, dpi=(dpi, dpi), optimize=True)
