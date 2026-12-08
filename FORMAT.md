# The Night Sky data pack, format 0.1

A Night Sky data pack is an archive of publications in a neutral shape: **sources** that published **issues** on dates, **items** printed in those issues, **stories** that group items with the same text or about the same document, the **places** of the sources, and **tiers** that say how far each story was checked. The Newspaper Night Sky archive (American newspapers 1770–1810) is its first dataset. Another archive can take the same shape: magazines, broadcasts, posts, modern news sites. The kit then draws the same figures and gives the same slices for it, and the night sky (phase 2) will read it too.

It is a [Frictionless tabular data package](https://specs.frictionlessdata.io/tabular-data-package/): a folder with `datapack.json` and CSV files, readable by any tool that reads CSV (pandas, R, a spreadsheet) and by Frictionless tools. One extra block, `nightsky`, says what the tables mean.

## What every pack keeps

- **Observed facts only.** A row says that a source published an item on a date. A pack has no table of who copied whom, and the kit draws no such edges.
- **Tiers kept apart.** Every story and every item has a tier, and the pack defines each tier's words (`tiers.csv`). The words go onto every figure and slice.
- **Coverage beside every count.** `issues.csv` lists what survives, source by source and date by date. A date with no issue is a gap in the archive, not silence, and the kit says so.
- **Sources and credit.** `datapack.json` names the upstream sources and the credit, and the kit puts them on every delivery.

## The folder

```
datapack.json          the descriptor: what the pack is, its tables and their fields, credit, provenance
data/tiers.csv         required
data/places.csv        required
data/sources.csv       required
data/issues.csv        required: what survives
data/stories.csv       required
data/items.csv         required
data/item_texts.csv    optional: the items' texts
data/topics.csv        optional: topics, for the Topic view and a topic's share
data/text_mass.csv     optional: words per source and year (for a topic's share)
data/topic_mass.csv    optional: each topic's words per source and year
data/threads.csv       optional: threads (an affair followed through several stories)
data/thread_stories.csv
data/same_story.csv    optional: the same story found twice, in two tiers
README.md, CREDIT.txt  for people
```

CSV files are UTF-8 with a header row; dates are ISO 8601 (`1776-07-06`); an empty cell is no value; booleans are `true` or `false`; coordinates are WGS84 degrees.

## datapack.json

A Frictionless descriptor (`profile: tabular-data-package`, `name`, `title`, `version`, `description`, `licenses`, `sources`, `contributors`, and `resources` with a `schema` for each CSV), plus:

```json
"nightsky": {
  "format": "Night Sky data pack",
  "format_version": "0.1",
  "kind": "publications",
  "time": {"start": "1770-01-01", "end": "1810-12-31", "grain": "day", "mass_grain": "year"},
  "nouns": {"source": "newspaper", "item": "printing", "issue": "issue", "story": "story", "place": "town"},
  "tiers": ["reviewed", "matched"],
  "thin_years": [1784, 1785, 1786],
  "map": {"lat": 38.5},
  "counts": {"...": "..."},
  "site": {"base": "https://...", "story": "telescope.html?story={story_id}", "thread": "stories.html#{thread_id}"},
  "provenance": {"...": "where every table came from, with hashes"},
  "credit": {"project": "...", "line": "...", "data_line": "...", "terms": "...", "cite": "...", "upstream": ["..."]}
}
```

`nouns` let the kit speak of newspapers and printings for this archive, and of channels and episodes for another. `thin_years` are years the pack itself calls too thin to judge. `map.lat` is the latitude whose cosine scales longitude on the Place view's map (optional: without it, the middle of the places' latitudes). `site` is optional: where a story or a thread can be seen on the web.

## The tables

**tiers** · `tier_id`, `label` (the exact words to show), `short`, `description` (what it is and how far it can be trusted). `tier_id` is one of two roles: `reviewed` (each item checked against its source, by people or by AI under stated rules: warm on the sky) or `matched` (found automatically, not checked: grey). The words shown are the pack's own. This archive: `reviewed` "AI-reviewed against the page scans" and `matched` "matched by algorithm, not reviewed".

**places** · `place_id`, `name`, `state`, `label`, `lat`, `lon`, `region`.

**sources** · `source_id`, `name`, `title`, `place_id`, `first_issue`, `last_issue`, `issues`, `pages`, `usable_pages`, `catalogue_url`.

**issues** (coverage) · `source_id`, `date`, `issues` (issues or editions surviving for that date), `pages`, `usable_pages`. One row per source and date. This is the table that lets every count stand beside what survives.

**stories** · `story_id`, `tier`, `title`, `year`, `first_date`, `last_date`, `sources` (how many published it), `items`, `first_source_id`, `first_place_id`, `mean_lat`, `topic_id`, `topic_share`, `topic2_id`, `long_running` (a text printed again and again: an advertisement, a standing notice), `category`, `site_url`. A story is drawn once: if it was found in two tiers, the pack keeps the better-checked one and records the other in `same_story`.

**items** · `item_id`, `story_id`, `tier`, `source_id`, `date` (as published), `filed_date` (when the archive files it under another date), `edition`, `page`, `page_id`, `issue_id`, `page_url`, `issue_url`, `check` (for reviewed items, the scan grade; for matched items, an automatic check), `crop_url`.

**item_texts** · `item_id`, `excerpt`: the text as the machine transcription reads it, uncorrected.

**topics** · `topic_id`, `name`, `family`, `shown_in` (a topic shown inside another one), `provisional`, `terms`.

**text_mass** · `source_id`, `year`, `pages`, `issues`, `months`, `words`. **topic_mass** · `source_id`, `year`, `topic_id`, `mass` (the words a topic model gives the topic). With these two, the kit counts a topic's share three ways: collection-weighted (all pages pooled), equal-newspaper (each source's share, averaged) and matched-newspaper (only the sources well covered in two consecutive years).

**threads** · `thread_id`, `title`, `one` (the thread in one sentence), `years`, `window_from`, `window_to`, `mark_date`, `mark_label`, `site_url`. **thread_stories** · `thread_id`, `order`, `story_id`.

**same_story** · `reviewed_story_id`, `matched_story_id`, `matched_items`.

## Building a pack from one's own tables

A person (or their AI) gives the columns marked required; the builder (`python -m nightsky build FOLDER`, or the MCP tool `build_pack`) fills the derived ones: a story's `year`, `first_date`, `last_date`, `sources`, `items`, `first_source_id`, `first_place_id` and `mean_lat`, each item's `tier`, and each source's `first_issue`, `last_issue` and `issues`. It checks keys, types, links between tables, and that every item's source and date has its row in `issues`. Settings in `nightsky.json`: `name`, `title`, `description`, `nouns`, `tiers` (instead of tiers.csv), `credit`, `licenses`, `sources`, `thin_years`, `map`, `display` (`min`: the fewest sources a story needs to show on the sky). With no record of what was collected, `--coverage-from-items` makes the coverage from the items and the pack says so (`provenance.coverage_basis`: `items`).

## Another dataset in this shape

| This archive | Another archive could be |
|---|---|
| a newspaper (source) | a magazine, a radio station, a news site, an account |
| an issue that survives | an edition, an episode, a day of posts that was collected |
| a printing (item) | an article, a segment, a post |
| a story | the same text or event across sources |
| AI-reviewed / matched | checked by people / matched by a script, or any tiers its makers define |
| a town | a city, a country, a region |

What a new pack must not skip: the `issues` table (what was collected, so gaps are visible) and the tiers' own words.

## For the phases to come

- **Phase 2, the night sky (built, December 2026: `sky/`):** a pack becomes a *sky file* (`nightsky/skyfile.py`), which the engine reads. From this archive's pack the sky file holds the same values as the site's own star data. The engine places each story by `first_date` (time runs into depth), by place (`first_place_id`, `mean_lat`), by topic (`topic_id`, `topic_share`, `topic2_id`) and by the day of the year (Orbit); its size follows `sources`, its colour its `tier`; Day by day plays `items` by date and place. All of these columns are already in the pack.
- **Embedding** (the owner, 7 December 2026: "Then they can easily plugin to their website or presentation"): the engine as one element and one script in someone's page, sized by its own box, loading a compact sky file made from a pack, with the pack's credit visible. A pack's paths are relative, so it can be served as it is; an optional `display` block (the view to open, a title, tier colours for light and dark pages) may come in format 0.2.
- **Phase 3, people's own data (built, December 2026):** `GUIDE-FOR-AI.md` for the AI preparing the tables; `nightsky/build.py` fills the derived columns (a story's dates, sources, items, first place; a source's issues) and checks every rule; `nightsky/schema.py` holds the tables as code; `INSTALL.md` for installing the kit. The rest of this bullet was written before: a guide for an AI to turn a collection into this shape, a checker that says what is missing, and the engine installed on one's own computer. Format 0.1 may still change before then; a pack names its `format_version`, and the kit will read older versions.
