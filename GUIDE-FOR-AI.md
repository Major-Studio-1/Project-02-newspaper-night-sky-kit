# Guide for an AI: turn a person's own collection into a night sky

You are helping a person who has their own collection: newspapers, magazines, broadcasts, posts, any publications. They want the night sky that Newspaper Night Sky draws (https://newspapers.icare.love/telescope.html), and its figures and data slices, made from their data. Your job is to put the data in the shape the kit reads, a **Night Sky data pack**, then build, check and use it. This guide is all you need; `FORMAT.md` is the full reference.

## What they will get

- **The night sky**, live on their own web page (`make_sky_bundle`: a folder to upload and two lines of HTML), as a picture (`make_sky_image`, a PNG with a transparent background if they like) or as a short film for slides (`make_sky_video`). Every story is a star; depth is time; the stars can be arranged by place, by time of year, or by topic if the data has topics.
- **Figures and slices**: a story's spread by place and week (`make_figure` kind `story_spread`), and data slices (`get_slice`).
- Each delivery carries their credit, and the sky also credits the engine it is drawn with.

## First, ask the person

Do not guess any of these; ask, and use their words.

1. **What is one source?** A newspaper, a site, a channel, an account. Each source has a place.
2. **What is one item?** One article, post, broadcast or printing, published by one source on one date.
3. **What is one story?** A group of items that carry the same text, or report the same document or event. How were items grouped: by the person, by a script, or both?
4. **What was checked?** Items read against their source (the page, the recording, the archived post) by a person, or by AI under stated rules, are the tier **reviewed**. Items found automatically and not checked are the tier **matched**. A story and all its items share one tier. Ask for the exact words to show for each tier, for example "checked against the page scans" and "matched by a script, not checked".
5. **What survives, or what was collected?** For every source, every date for which there is an issue (or a day of collecting), whether or not it holds an item. This is the coverage: without it, a gap in the collection would look like silence. If the person has no record of it, say what that costs (see "No record of coverage" below) before going on.
6. **Where is each source?** A place for each, with its latitude and longitude, from the person or from a gazetteer they trust. Never make coordinates up. A region for each place is optional; only three regions get their own colours.
7. **What words should the sky use?** For example source "station", sources "stations", item "broadcast", items "broadcasts", verb "aired", place "city".
8. **The credit.** The name of the collection, the person or group to credit, the licence, and the sources the data came from.

## The folder you make

One folder, holding `nightsky.json` and these CSV files (UTF-8, a header row, dates as `YYYY-MM-DD`, empty cells for nothing):

| File | Columns you must fill | Columns you may leave empty (the builder fills them) | Columns you may add |
|---|---|---|---|
| `tiers.csv` (or `"tiers"` in nightsky.json) | `tier_id` (`reviewed` or `matched`), `label`, `description` | | `short` |
| `places.csv` | `place_id`, `name`, `lat`, `lon` | | `state`, `label`, `region` |
| `sources.csv` | `source_id`, `name`, `place_id` | `first_issue`, `last_issue`, `issues` | `title`, `pages`, `catalogue_url` |
| `issues.csv` | `source_id`, `date` | `issues` (1) | `pages`, `usable_pages` |
| `stories.csv` | `story_id`, `tier`, `title` | `year`, `first_date`, `last_date`, `sources`, `items`, `first_source_id`, `first_place_id`, `mean_lat` | `long_running`, `category`, `site_url`, `topic_id`, `topic_share`, `topic2_id` |
| `items.csv` | `item_id`, `story_id`, `source_id`, `date` | `tier` | `page`, `page_url`, `issue_url`, `check`, `filed_date`, `edition` |
| `item_texts.csv` (optional) | `item_id`, `excerpt` | | |
| `topics.csv` (optional) | `topic_id`, `name`, `family` | | `shown_in`, `provisional`, `terms` |

Ids are any text without commas, unique in their file. Other columns you keep are carried along and left aside.

`nightsky.json`:

```json
{
  "name": "my-collection",
  "title": "Reprinted news in the 1790s",
  "description": "One or two sentences: what the collection is.",
  "nouns": {"source": "newspaper", "sources": "newspapers", "item": "printing", "items": "printings", "story": "story", "stories": "stories",
            "place": "town", "places": "towns", "verb": "printed"},
  "credit": {"project": "Reprinted news in the 1790s", "credit_name": "The person's name", "licence_short": "CC BY 4.0",
             "line": "Reprinted news in the 1790s · The person's name · CC BY 4.0"},
  "licenses": [{"name": "CC-BY-4.0", "path": "https://creativecommons.org/licenses/by/4.0/"}],
  "sources": [{"title": "Where the data came from", "publisher": "Who published it", "path": "https://..."}],
  "thin_years": [],
  "display": {"min": 1}
}
```

Only `name`, `title` and `credit.project` are needed; the rest has defaults. `display.min` is the fewest sources a story needs to show on the sky: without it, 1 (every story) for a collection of up to 20,000 stories, and 3 above that, as the site shows its own archive.

## Turning their files into these tables

People's files rarely come in this shape. While you convert them:

- **Dates.** Write every date as `YYYY-MM-DD`, whatever the person's files use (`7/4/1797`, `4 July 1797`). Where a date could be read two ways (`4/7/1797`), ask which.
- **Ids.** Make each id once and use the same one in every table: a source's `source_id` in `sources.csv`, `issues.csv` and `items.csv`; a place's in `places.csv` and `sources.csv`. If the person has their own numbers or catalogue ids, use those.
- **Names that vary.** Two names can be one source or two ("The Mirror" and "Federal Mirror"; a paper renamed mid-year). Ask the person. Do not merge or split sources yourself: it changes every count on the sky.
- **Repeated rows.** Two rows for one source on one date in their record of issues (two editions, a supplement) become one row, with the number in `issues`.
- **Stories and tiers.** Use the person's own grouping into stories. If the items of one story disagree about being checked, ask: a story has one tier. `thin_years` lists years the person knows are poorly covered. `map.lat` sets the latitude whose cosine scales longitude on the map; leave it out unless they ask.

## A small example

These rows are invented, to show the shape only:

```
places.csv                         sources.csv
place_id,name,lat,lon              source_id,name,place_id
boston,Boston,42.36,-71.06         ma-spy,Massachusetts Spy,boston
nyc,New York,40.71,-74.01          ny-packet,New York Packet,nyc

issues.csv          stories.csv                              items.csv
source_id,date      story_id,tier,title                      item_id,story_id,source_id,date
ma-spy,1791-03-03   s1,reviewed,The President's speech       i1,s1,ny-packet,1791-03-01
ma-spy,1791-03-10   s2,matched,A fire at Albany              i2,s1,ma-spy,1791-03-10
ny-packet,1791-03-01                                         i3,s2,ma-spy,1791-03-03
ny-packet,1791-03-08                                         i4,s2,ny-packet,1791-03-08
ny-packet,1791-03-15
```

The New York Packet's issue of 15 March holds no item of these stories, and it still belongs in `issues.csv`: it shows the paper survives for that week. Every item's source and date must have its row there.

## Rules the data keeps

- **Observed facts only.** A row says that a source published an item on a date. Do not add who copied whom: the format has no place for it, and the sky draws none.
- **Two tiers, kept apart, in the person's words.** Never mark an item reviewed unless it was checked against its source.
- **Coverage beside every count.** `issues.csv` holds every date that survives or was collected, not only the dates with items.
- **Do not invent.** No coordinates, dates, tiers or credit the person did not give you or confirm.

## Build, check, use

1. `build_pack` with the folder (or `python -m nightsky build FOLDER` in the kit's folder). It fills the derived columns, checks every rule, and writes the pack under the deliveries folder; the person's folder is only read. Read its report: each problem names the file and the row. Fix the tables and build again until it says "The pack can be used." Read the warnings to the person.
2. `use_pack` with the folder `build_pack` gave. From then on every tool works on their data (`use_pack` "default" goes back to Newspaper Night Sky).
3. Make what they asked for: `make_sky_bundle` (the live sky for their website), `make_sky_image`, `make_sky_video`, `find_stories`, `get_slice` (story, coverage), `make_figure` kind `story_spread`. The Topic view and `topic_share` need topics (and topic word counts); threads need `threads.csv`.

## No record of coverage

If the person cannot say what was collected beyond the items themselves, `build_pack` can make the coverage from the items (`coverage_from_items`). Then a date with no item cannot be told from a date that was not collected. Say so to the person, and every delivery will say so too.

## Putting the sky on their website

`make_sky_bundle` gives a folder: `index.html` (a sample page), `nightsky-sky.js` (the engine), `lib/three.module.js`, `sky.json` (their data), `render.html`, a README and the licences. They upload the whole folder to any static web host (GitHub Pages, Netlify, their own server). Then, in any page:

```html
<script type="module" src="nightsky-sky.js"></script>
<night-sky src="sky.json" view="orbit" years="all"></night-sky>
```

The attributes are in the bundle's README. The page must be served over http(s), not opened from disk. In slide software that cannot run a page, use `make_sky_image` or `make_sky_video`.

## Credit

Their pack carries their credit, and every delivery shows it. A sky drawn from their data also says it was drawn with the Newspaper Night Sky engine. The engine and the kit are under the MIT License (Haolong); Newspaper Night Sky's own data is CC BY 4.0. Their data stays under the licence they choose.
