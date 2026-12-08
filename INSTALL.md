# Install the Night Sky kit on your own computer

The kit gives your AI (or you, on the command line) the Newspaper Night Sky archive, and makes the same night sky, figures and data slices from your own data. It runs on your computer; nothing is sent anywhere.

## What you need

| | For | Get it from |
|---|---|---|
| Python 3.10 or later, with Pillow and numpy | everything | python.org; then `pip install pillow numpy` |
| Node.js 22 or later | pictures, films and checks of the sky | nodejs.org |
| Microsoft Edge or Google Chrome | drawing the sky without a window | most computers have one |
| ffmpeg | films only | ffmpeg.org (or `pip install imageio-ffmpeg`) |

If one is installed where the kit does not look, set `NIGHTSKY_NODE`, `NIGHTSKY_BROWSER` or `NIGHTSKY_FFMPEG` to its path.

## Get the kit

Download the kit (this folder) to your computer. Newspaper Night Sky's own data pack comes as `newspapers-1770-1810-pack-v0.1.0.zip` (26 MB), attached to this repository's [release v0.1.0](https://github.com/Major-Studio-1/Project-02-newspaper-night-sky-kit/releases/tag/v0.1.0): unzip it into `packs/`, so that `packs/newspapers-1770-1810/datapack.json` is there. You need it only for that archive, not for your own data.

## Connect it to your AI

**Claude Desktop**: in Settings, Developer, Edit Config, add under `mcpServers` (with your own paths):

```json
"nightsky": {
  "command": "python",
  "args": ["C:/path/to/the/kit/server.py"],
  "env": {"NIGHTSKY_DELIVERIES": "C:/path/to/a/folder/for/the/results"}
}
```

Then restart Claude Desktop. **Claude Code**: `claude mcp add nightsky -- python /path/to/the/kit/server.py`. Any other AI tool that speaks MCP over stdio works the same way.

Ask, for example: "Read the Night Sky guide, then help me turn my spreadsheet of articles into a night sky for my website." The AI reads `GUIDE-FOR-AI.md` (the tool `get_guide`), asks you what it needs to know, builds your pack (`build_pack`), and makes the sky.

## Or on the command line

From the kit's folder:

```
python -m nightsky build MY_TABLES_FOLDER          your tables -> a checked pack
python -m nightsky check PACK_FOLDER               check a pack
python -m nightsky sky PACK_FOLDER --view orbit    the live sky for your website (a folder to upload)
python -m nightsky image PACK_FOLDER --view place  a picture of the sky
python -m nightsky video PACK_FOLDER --years 1790-1799 --seconds 12
```

`GUIDE-FOR-AI.md` explains the tables; it is written for an AI, and people can read it too.

## Put the sky on your website

Upload the folder `python -m nightsky sky` (or `make_sky_bundle`) gives you to any static host: GitHub Pages, Netlify, your own server. Then two lines in any page:

```html
<script type="module" src="nightsky-sky.js"></script>
<night-sky src="sky.json" view="orbit"></night-sky>
```

Change the attributes to change the view (the bundle's README lists them). In slides that cannot run a page, use a picture or a film.

## Credit and licences

The kit and the sky engine are under the MIT License (`LICENSE`, Haolong). Newspaper Night Sky's own data, slices and figures are under CC BY 4.0 (`LICENSE-DATA.md`): credit "Newspaper Night Sky · newspapers.icare.love · Haolong · CC BY 4.0" when you publish what you made with them. Your own data stays under the licence you choose. A sky drawn from your data shows your credit and says it was drawn with the Newspaper Night Sky engine.
