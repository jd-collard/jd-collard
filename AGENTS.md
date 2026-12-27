# Site checks

Edit the templates and source data in `_sitegen/`. Run `python3 -B _sitegen/build.py` and include the regenerated HTML, robots.txt and sitemap in the same change. The repository is public. Do not copy drafts, private mockups, contact lists or credentials into it.

## Health Stack

- verify: `python3 -B -m unittest discover -s tests -p 'test_*.py'`
- diff: `git diff --check HEAD`
