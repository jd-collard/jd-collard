"""Build the English site as static, dependency-free HTML for the existing Pages root."""

import argparse
import hashlib
import json
import re
import subprocess
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
BASE = "https://www.jdcollard.com"
RESEARCH = "/papers-awards.html"
WORK = "/companies-projects.html"
PREVIEW = "/notes/ai-agency-operating-model.html"
LINKEDIN = "https://www.linkedin.com/in/jeandavidcollard/"
SCHOLAR = "https://scholar.google.com/citations?hl=en&user=CCilYLgAAAAJ"
CHAPTER = "https://link.springer.com/chapter/10.1007/978-3-032-21480-5_26"
AUTHOR = {"@type": "Person", "@id": BASE + "/#person", "name": "Jean-David Collard", "url": BASE + "/"}
PAPERS = [
    (2026, "Deep Reinforcement Learning for Collaborative Parking Search Optimization",
     "Springer · LOD 2025 · Published 1 May 2026", CHAPTER),
    (2025, "Agent-based Modelling of On-street Parking Supply and Demand",
     "Procedia Computer Science", "https://www.sciencedirect.com/science/article/pii/S1877050925007525"),
    (2022, "The GT Model of On-street Parking Supply and Demand",
     "IEEE · ISC2", "https://doi.org/10.1109/ISC255366.2022.9922181"),
    (2022, "Une approche collaborative pour la recherche de places de stationnement",
     "PFIA · JFSMA", "https://ci.mines-stetienne.fr/pfia2022/downloads/Actes-JFSMA22.pdf"),
    (2021, "The “ReadyPark” Collaborative Parking Search Strategy",
     "Smart Cities", "https://www.mdpi.com/2624-6511/4/3/60"),
]


def arrow(angle=0):
    return (f'<svg class="arrow" aria-hidden="true" viewBox="0 0 24 24">'
            f'<path transform="rotate({angle} 12 12)" d="M2.5 12h18M13 4.5l7.5 7.5L13 19.5" '
            'fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" '
            'stroke-linejoin="round"/></svg>')


def template(name, **values):
    markup = (SOURCE / (name + ".html")).read_text(encoding="utf-8")
    return Template(markup).substitute(
        arrow=arrow(), external=arrow(-45), up=arrow(-90), scholar=escape(SCHOLAR),
        linkedin=LINKEDIN, **values
    ).strip()


def publishing(settings):
    """Only listed, approved public content is rendered. Never scan a drafts directory."""
    signup = settings["signup_url"]
    if signup is not None:
        url = urlsplit(signup)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.port == 0 or any(c.isspace() for c in signup) or "\\" in signup):
            raise ValueError("Provide the approved public HTTPS signup page or null")
    seen = set()
    for note in settings["approved_notes"]:
        slug = note["slug"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in seen:
            raise ValueError(f"Invalid or duplicate note slug: {slug}")
        seen.add(slug)
        if "card_emphasis" in note:
            emphasis = note["card_emphasis"]
            if not emphasis.strip() or not note["title"].endswith(" " + emphasis):
                raise ValueError(f"Card emphasis must end the title of {slug}")
        published = date.fromisoformat(note["date"])
        if published.isoformat() != note["date"]:
            raise ValueError("Use a YYYY-MM-DD publication date")
        if published > date.today():
            raise ValueError("A future article is not a publication")
        for field in ("title", "description", "topic", "html"):
            if not note[field].strip():
                raise ValueError("Missing note " + field)
    return signup, sorted(settings["approved_notes"], key=lambda n: n["date"], reverse=True)


def note_url(note):
    return f'/notes/{note["slug"]}/'


def publication_time(note):
    """Use English month names even on a workstation with a different locale."""
    published = date.fromisoformat(note["date"])
    months = ("January", "February", "March", "April", "May", "June",
              "July", "August", "September", "October", "November", "December")
    label = f"{published.day} {months[published.month - 1]} {published.year}"
    return f'<time datetime="{published.isoformat()}">{label}</time>'


def featured(note, heading="h3"):
    if note:
        url = note_url(note)
        title, subject, description = (escape(note[k]) for k in ("title", "topic", "description"))
    else:
        url = RESEARCH + "#parking"
        subject = "Multi-agent systems"
        title = 'Finding a parking space,<br> <em>together.</em>'
        description = ("What can drivers learn from one another when parking is scarce? "
                       "A study of how agents use shared information to find an open space.")
    when = f' {publication_time(note)}' if note else ""
    return f'''<a class="feature" href="{url}">
        <div class="summary"><span class="micro">{subject}</span>{when}<{heading}>{title}</{heading}></div>
        <p>{description}</p>
        <div class="more">{arrow(-45)}</div>
      </a>'''


def home(notes):
    return template("home", read_url="/notes/" if notes else RESEARCH,
                    read_label="Read my notes" if notes else "Explore my research",
                    featured="Featured note" if notes else "Featured research",
                    all_url="/notes/" if notes else RESEARCH + "#papers-h",
                    all_label="All notes" if notes else "All publications",
                    highlight=featured(notes[0] if notes else None))


def research():
    rows = []
    for year, title, venue, url in PAPERS:
        lang = ' lang="fr"' if venue == "PFIA · JFSMA" else ""
        rows.append(f'''<a class="pub" href="{url}">
        <time datetime="{year}">{year}</time>
        <div><h3{lang}>{escape(title)}</h3><p>{escape(venue)}</p></div>{arrow(-45)}
      </a>''')
    return template("research", publications="\n      ".join(rows), chapter=CHAPTER)


def notebook(notes):
    desc = ("What I’m learning about AI, how the pieces fit together and where I think we’re heading."
            if notes else "I haven’t published any notes here yet.")
    header = f'''<header class="frame phead">
      <span class="micro">Writing by <a href="/" rel="author">Jean-David Collard</a></span>
      <h1>Notes</h1>
      <p>{desc}</p>
    </header>'''
    if not notes:
        return header + f'''
    <section class="frame selected">
      <div class="rule"><h2>From my research</h2><a href="{RESEARCH}">Research {arrow()}</a></div>
      {featured(None)}
    </section>'''
    items = "\n      ".join(featured(n, "h2") for n in notes)
    return f'{header}\n    <div class="frame nlist note-list">\n      {items}\n    </div>'


def article(note, notes):
    # The body is trusted editorial HTML reviewed with the public commit.
    body = f'''<article class="frame long">
      <div class="back"><a href="/notes/">{arrow(180)} All notes</a>
        <span class="micro">{escape(note["topic"])}</span></div>
      <h1>{escape(note["title"])}</h1>
      <div class="by"><span>By <a href="/" rel="author">Jean-David Collard, PhD</a></span>
        {publication_time(note)}</div>
      <div class="reading">{note["html"]}</div>
      <footer class="signature">
        <a href="/">Jean-David Collard, PhD {arrow(-45)}</a>
        <p>AI researcher, entrepreneur and educator. I write about how AI is changing the way we design and build software.</p>
      </footer>
    </article>'''
    other = next((n for n in notes if n["slug"] != note["slug"]), None)
    if other:
        return body, f'''<section class="frame selected">
      <div class="rule"><h2>Read next</h2></div>
      {featured(other)}
    </section>'''
    return body, ""


def newsletter(signup):
    if not signup:
        return ""
    return f'''<aside class="frame letter" id="letter">
      <div><h2>SF Signals</h2>
      <p>Once a month, I connect ideas from AI research, software development and product work.
      I share selected notes and what I think they tell us about where AI is going.</p></div>
      <a class="readlink" href="{escape(signup)}">Subscribe to SF Signals {arrow(-45)}</a>
    </aside>'''


def note_card(note):
    """Use a fresh image URL when the title, topic or card design changes."""
    fields = [note["title"], note["topic"], note.get("card_emphasis")]
    design = hashlib.sha256((SOURCE / "cards.cjs").read_text(encoding="utf-8").encode())
    for font in sorted((SOURCE.parent / "fonts").glob("*.woff2")):
        design.update(font.read_bytes())
    design.update(json.dumps(fields).encode())
    key = design.hexdigest()[:10]
    return f'note-{note["slug"]}-{key}'


def prepare_cards(settings, generate):
    """The normal build only needs the checked-in PNGs. Rendering is optional."""
    _, notes = publishing(settings)
    missing = []
    for note in notes:
        filename = f"images/share-{note_card(note)}.png"
        if not (ROOT / filename).is_file():
            missing.append(dict(filename=filename, title=note["title"], topic=note["topic"],
                                emphasis=note.get("card_emphasis")))
    if missing and not generate:
        raise SystemExit("Missing note images. Run python3 -B _sitegen/build.py --cards")
    if missing:
        subprocess.run(["node", str(SOURCE / "cards.cjs")], cwd=ROOT, check=True,
                       input=json.dumps(missing), text=True)


def metadata(path, title, description, card, kind, note):
    url = BASE + path
    image = BASE + "/images/share-" + card + ".png"
    data = {"@context": "https://schema.org", "@type": kind, "url": url, "name": title,
            "description": description, "image": image}
    if kind == "ProfilePage":
        data["mainEntity"] = dict(AUTHOR, honorificSuffix="PhD", sameAs=[LINKEDIN, SCHOLAR],
                                  image=BASE + "/images/jdc-pro.webp")
    else:
        data["author"] = AUTHOR
    image_alt = ""
    if note:
        label = escape(f'{note["title"]} · Jean-David Collard, PhD')
        image_alt = (f'\n  <meta property="og:image:alt" content="{label}">'
                     f'\n  <meta name="twitter:image:alt" content="{label}">')
        data.update(headline=note["title"], datePublished=note["date"], mainEntityOfPage=url)
    jsonld = json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return f'''<link rel="canonical" href="{url}">
  <meta property="og:url" content="{url}">
  <meta property="og:type" content="{"article" if note else "website"}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:image" content="{image}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{image}">{image_alt}
  <script type="application/ld+json">{jsonld}</script>'''


def render(settings):
    signup, notes = publishing(settings)
    pages = {}
    indexed = []
    menu = [("/notes/", "Notes")] if notes else []
    menu.extend([(RESEARCH, "Research"), (WORK, "Work"), ("/#contact", "Contact")])

    def page(path, title, description, body, card=None, kind="WebPage", note=None, after=""):
        links = []
        for url, label in menu:
            active = ' aria-current="page"' if path == url else ""
            links.append(f'<a href="{url}"{active}>{label}</a>')
        meta = '<meta name="robots" content="noindex,follow">'
        if card:
            indexed.append(path)
            meta = metadata(path, title, description, card, kind, note)
        signals = f'<a class="signals" href="{escape(signup)}">SF Signals {arrow(-45)}</a>' if signup else ""
        if signup and card:
            body += "\n    " + newsletter(signup)
        if after:
            body += "\n    " + after
        filename = path[1:] + ("index.html" if path.endswith("/") else "")
        pages[filename] = template("layout", title=escape(title), description=escape(description),
                                   metadata=meta, content=body, links=" ".join(links), signals=signals)

    page("/", "Jean-David Collard, PhD · AI researcher, entrepreneur and educator",
         "I study how agents cooperate and make decisions. I build AI products and share what I learn through teaching and writing.",
         home(notes), "home", "ProfilePage")
    page(RESEARCH, "Research · Jean-David Collard, PhD",
         "Research on reinforcement learning, multi-agent systems and game theory, including collaborative parking and urban mobility.",
         research(), "research", "CollectionPage")
    page(WORK, "Work · Jean-David Collard, PhD",
         "Companies and products I’ve helped build, including Angels Bay Tech, TitanOne, CheckIA, Nodina and ReadyPark.",
         template("work"), "work")
    page("/notes/", "Notes · Jean-David Collard, PhD",
         "Writing on AI research, software development and product management by Jean-David Collard.",
         notebook(notes), "notes" if notes else None, "CollectionPage")
    for item in notes:
        body, after = article(item, notes)
        page(note_url(item), item["title"] + " · Jean-David Collard", item["description"],
             body, note_card(item), "Article", item, after)
    page(PREVIEW, "AI Agency · Unfinished preview · Jean-David Collard",
         "An unfinished preview about the transition from an AI prototype to a service.",
         f'''<article class="frame long">
      <span class="micro">Unfinished preview</span>
      <h1>AI Agency: From Prototype to Operating Model</h1>
      <div class="reading">
        <p>What changes when an AI capability stops being a demo and becomes a durable service — with an owner, a team, a budget and an accountability model?</p>
        <p>This is an early outline. No full article has been published at this address.</p>
        <a href="/">About Jean-David Collard {arrow()}</a>
      </div>
    </article>''')
    page("/404.html", "Page not found · Jean-David Collard",
         "This page could not be found. Return to Jean-David Collard’s homepage.",
         f'''<section class="frame phead">
      <span class="micro">Error 404</span>
      <h1>Page not found</h1>
      <p>The page you’re looking for may have moved.</p>
      <a class="readlink" href="/">Return home {arrow()}</a>
    </section>''')
    urls = "\n".join(f"  <url><loc>{BASE}{path}</loc></url>" for path in indexed)
    pages["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            + urls + "\n</urlset>")
    pages["robots.txt"] = f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml"
    return {path: "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
            for path, text in pages.items()}


def build(root, settings):
    files = render(settings)
    # Check every existing article before any write, even if its slug is being reused.
    retired = []
    for old in (root / "notes").glob("*/index.html"):
        if old.is_symlink() or old.parent.is_symlink() or not old.read_text(encoding="utf-8").startswith(
            "<!doctype html>\n<!-- Generated by _sitegen/build.py."
        ):
            raise ValueError(f"Unknown page: {old}")
        if old.relative_to(root).as_posix() not in files:
            retired.append(old)
    for path in files:
        dest = root / path
        if dest.is_symlink() or dest.parent.is_symlink() or (dest.exists() and not dest.is_file()):
            raise ValueError(f"Unexpected destination: {dest}")
    for path, text in files.items():
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    for old in retired:
        old.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cards", action="store_true", help="Render missing article cards offline")
    settings = json.loads((SOURCE / "publishing.json").read_text(encoding="utf-8"))
    prepare_cards(settings, parser.parse_args().cards)
    build(ROOT, settings)
