# darrenalexandercole.github.io

Darren Alexander Cole's site: DSS1, FM-STEP and CineSlice, and what changed in each.

The pages are built by `build.py` from the projects' own repos: FM-STEP's CHANGELOG.md, and the commits and
release tags of DSS1 and CineSlice. GitHub Actions rebuilds and publishes the site every day, on every push to
`main`, and when **Run workflow** is pressed on the Actions tab.

- Words on the pages (headlines, descriptions, facts, links): the `PROJECTS` list and the text near the top of `build.py`.
- Look: `site.css`.
- Pictures: `img/`. `make_share.py` makes the link-preview image `img/share.png`.

Build it locally:

    python3 build.py --fmstep ../fm-step --dss1 ../DSS1 --cineslice ../CineSlice --out _site
