"""The Night Sky data pack, format 0.1, as code: its tables, their columns, and what must hold (FORMAT.md says the same in words).

Each column: (type, need, meaning). need is 'required' (the person gives it), 'derived' (the builder fills it from the other
tables when it is empty or missing) or 'optional'. Types: string, integer, number, boolean, date (YYYY-MM-DD)."""

TIER_IDS = ('reviewed', 'matched')   # the two roles a tier can have; the words shown for each are the pack's own

TABLES = {
    'tiers': {'need': 'required', 'key': ['tier_id'], 'columns': {
        'tier_id': ('string', 'required', 'reviewed (each item checked against its source, by people or by AI under stated rules) or matched (found automatically, not checked)'),
        'label': ('string', 'required', 'The exact words every figure and slice shows for this tier'),
        'short': ('string', 'optional', 'A short name'),
        'description': ('string', 'required', 'What the tier is, and how far it can be trusted')}},
    'places': {'need': 'required', 'key': ['place_id'], 'columns': {
        'place_id': ('string', 'required', 'Key'), 'name': ('string', 'required', 'Town, city or place'),
        'state': ('string', 'optional', 'State, province or country'), 'label': ('string', 'optional', 'How the place is written in full'),
        'lat': ('number', 'required', 'Latitude (WGS84)'), 'lon': ('number', 'required', 'Longitude (WGS84)'),
        'region': ('string', 'optional', 'A region of places (at most three are coloured apart on the sky)')}},
    'sources': {'need': 'required', 'key': ['source_id'], 'columns': {
        'source_id': ('string', 'required', 'Key: a newspaper, magazine, station, site or account'), 'name': ('string', 'required', 'Short name'),
        'title': ('string', 'optional', 'Full or catalogue title'), 'place_id': ('string', 'required', 'Where it published'),
        'first_issue': ('date', 'derived', 'Its earliest surviving issue'), 'last_issue': ('date', 'derived', 'Its latest surviving issue'),
        'issues': ('integer', 'derived', 'Surviving issues'), 'pages': ('integer', 'optional', 'Surviving pages'),
        'usable_pages': ('integer', 'optional', 'Pages usable for analysis'), 'catalogue_url': ('string', 'optional', 'Where it is described')}},
    'issues': {'need': 'required', 'key': ['source_id', 'date'], 'columns': {
        'source_id': ('string', 'required', 'The source'), 'date': ('date', 'required', 'A date with a surviving issue (or a day that was collected)'),
        'issues': ('integer', 'optional', 'Issues or editions surviving for that date (1 if empty)'), 'pages': ('integer', 'optional', 'Pages surviving'),
        'usable_pages': ('integer', 'optional', 'Pages usable for analysis')}},
    'stories': {'need': 'required', 'key': ['story_id'], 'columns': {
        'story_id': ('string', 'required', 'Key'), 'tier': ('string', 'required', 'reviewed or matched (tiers.csv)'), 'title': ('string', 'required', 'Title'),
        'year': ('integer', 'derived', 'Year of the first item'), 'first_date': ('date', 'derived', 'Date of the first item'),
        'last_date': ('date', 'derived', 'Date of the last item'), 'sources': ('integer', 'derived', 'How many sources published it'),
        'items': ('integer', 'derived', 'How many items'), 'first_source_id': ('string', 'derived', 'Source of the first item'),
        'first_place_id': ('string', 'derived', 'Place of the first item'), 'mean_lat': ('number', 'derived', 'Mean latitude of the places of its sources'),
        'topic_id': ('string', 'optional', 'Its topic (topics.csv)'), 'topic_share': ('number', 'optional', 'How purely it is about that topic, 0 to 1'),
        'topic2_id': ('string', 'optional', 'Its next topic'), 'long_running': ('boolean', 'optional', 'A text published again and again (an advertisement, a standing notice)'),
        'category': ('string', 'optional', 'A category'), 'site_url': ('string', 'optional', 'Where it can be seen on the web')}},
    'items': {'need': 'required', 'key': ['item_id'], 'columns': {
        'item_id': ('string', 'required', 'Key'), 'story_id': ('string', 'required', 'The story it belongs to'),
        'tier': ('string', 'derived', 'Its story\'s tier'), 'source_id': ('string', 'required', 'The source that published it'),
        'date': ('date', 'required', 'Date published'), 'filed_date': ('date', 'optional', 'Date it is filed under, when different'),
        'edition': ('integer', 'optional', 'Edition'), 'page': ('integer', 'optional', 'Page'), 'page_id': ('string', 'optional', 'Page key'),
        'issue_id': ('string', 'optional', 'Issue key'), 'page_url': ('string', 'optional', 'Where the page or item can be seen'),
        'issue_url': ('string', 'optional', 'Where the issue can be seen'), 'check': ('string', 'optional', 'The result of its check'),
        'crop_url': ('string', 'optional', 'A picture of the item')}},
    'item_texts': {'need': 'optional', 'key': ['item_id'], 'columns': {
        'item_id': ('string', 'required', 'The item'), 'excerpt': ('string', 'required', 'Its text, or its opening words')}},
    'topics': {'need': 'optional', 'key': ['topic_id'], 'columns': {
        'topic_id': ('string', 'required', 'Key'), 'name': ('string', 'required', 'Its name'), 'family': ('string', 'required', 'The family of topics it belongs to'),
        'shown_in': ('string', 'optional', 'A topic whose wedge shows it'), 'provisional': ('boolean', 'optional', 'True when it is uncertain'),
        'terms': ('string', 'optional', 'Its strongest words')}},
    'text_mass': {'need': 'optional', 'key': ['source_id', 'year'], 'columns': {
        'source_id': ('string', 'required', 'Source'), 'year': ('integer', 'required', 'Year'), 'pages': ('integer', 'required', 'Pages with text'),
        'issues': ('integer', 'required', 'Issues with text'), 'months': ('integer', 'required', 'Months with text'), 'words': ('integer', 'required', 'Words')}},
    'topic_mass': {'need': 'optional', 'key': ['source_id', 'year', 'topic_id'], 'columns': {
        'source_id': ('string', 'required', 'Source'), 'year': ('integer', 'required', 'Year'), 'topic_id': ('string', 'required', 'Topic'),
        'mass': ('number', 'required', 'Words a topic model gives the topic')}},
    'threads': {'need': 'optional', 'key': ['thread_id'], 'columns': {
        'thread_id': ('string', 'required', 'Key'), 'title': ('string', 'required', 'Title'), 'one': ('string', 'required', 'The thread in one sentence'),
        'years': ('string', 'optional', 'Years it covers'), 'window_from': ('date', 'optional', 'Start of its time window'),
        'window_to': ('date', 'optional', 'End of its time window'), 'mark_date': ('date', 'optional', 'A date to mark'),
        'mark_label': ('string', 'optional', 'Words for the mark'), 'site_url': ('string', 'optional', 'Where it can be seen')}},
    'thread_stories': {'need': 'optional', 'key': ['thread_id', 'order'], 'columns': {
        'thread_id': ('string', 'required', 'Thread'), 'order': ('integer', 'required', 'Order of first publication in the thread'),
        'story_id': ('string', 'required', 'A story it follows')}},
    'same_story': {'need': 'optional', 'key': ['reviewed_story_id'], 'columns': {
        'reviewed_story_id': ('string', 'required', 'A reviewed story'), 'matched_story_id': ('string', 'required', 'The matched story found to be the same'),
        'matched_items': ('integer', 'optional', 'Items of the matched story')}},
}

DEFAULT_NOUNS = {'source': 'newspaper', 'sources': 'newspapers', 'item': 'printing', 'items': 'printings', 'issue': 'issue',
                 'story': 'story', 'stories': 'stories', 'place': 'town', 'places': 'towns', 'verb': 'printed'}


def fields(table):
    """Frictionless field descriptors for a table."""
    return [{'name': c, 'type': t, 'description': d, **({'constraints': {'required': True}} if need == 'required' else {})}
            for c, (t, need, d) in TABLES[table]['columns'].items()]
