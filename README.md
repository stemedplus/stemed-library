# STEMEd+ Library

A STEMEd+ page for searching and browsing the [STEMEd+ Library](https://stemedplus.github.io/stemed-library/): the
works STEMEd+ members share on Knowledge Commons Works, and its subcollections. People search and browse here, in
STEMEd+ Commons' own look; they go to Knowledge Commons Works only to open a work. New works come in through
Knowledge Commons Works, with the [Add a Work guide](https://stemedplus.github.io/stemed-start-here/add-a-work/).

## What's on the site

* **Search** (`index.html`): every work as a card (title, authors, kind, year, journal, "Free to download" or
  "Record and link", its subcollections). Search words, filter by subcollection, kind of work, year, free to
  download, and "New this month"; sort by newest added, newest published or title. Filters are kept in the address,
  so a search can be shared (for example `?col=humetainstrumentlibrary&kind=Data%20set`). The cards are written into
  the page itself, so search engines and visitors without JavaScript see every work.
* **Featured collections**: cards at the top of the search page for some subcollections (logo, or initials when a
  collection has none; description; number of works; the newest work; Browse and Add your work). Which ones, and in
  what order, is set in `stemed_library/featured.json`; with an empty list, the six with the most works are shown.
  Logos are each collection's own logo on Knowledge Commons Works (set in the collection's settings there).
* **A page for each subcollection** (`c/<slug>/`): its description, its works, and **Add your work to this
  collection**, which opens the deposit form already set to it.
* **New works feed** (`feed.xml`): the 50 newest works, for the Digest and feed readers.

## How it's made

`Publish the Library` (`.github/workflows/publish.yml`) runs every day, on every change to `main`, and by hand:

1. `python -m stemed_library.fetch data/library.json` reads the Library's works and subcollections from KC Works'
   public API (the same public metadata its own pages show). If KC Works doesn't answer, the last good copy is kept.
2. The shared STEMEd+ look (band, footer, icon) is refreshed from stemedplus-theme.
3. `python -m stemed_library.build data/library.json _site` writes the site, which is published to GitHub Pages.

Python 3.11, no other packages. Tests: `python -m unittest discover -s tests`.

## Setup

Settings › Pages › Source: **GitHub Actions**.
