"""Night Sky kit: data slices and figures from a Night Sky data pack (FORMAT.md), for people and their AI tools.

Phases 1 to 3 (December 2026): read a pack, give slices with their description, sources and credit, draw the site's
charts and its night sky, and build packs from people's own tables. Python 3.10+, Pillow and numpy; the sky also needs
Node.js and Edge or Chrome. Read-only towards the pack: deliveries are written only under the deliveries folder."""
from pathlib import Path

__version__ = '0.1.0'
KIT = Path(__file__).resolve().parent
HOME = KIT.parent                       # the kit's folder
DEFAULT_PACK = HOME / 'packs' / 'newspapers-1770-1810'
