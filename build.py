#!/usr/bin/env python3
"""Builds Darren Alexander Cole's dev site: a short bio, the three projects, and their updates.

    python3 build.py --fmstep ../fm-step --dss1 ../dss1 --cineslice ../cineslice --out site

FM-STEP's `next` branch (--fmstep-next, origin/next by default, read from the same clone): its versions not
released yet get their own "Coming next" block.

The updates come straight from the projects' own repos, so nobody has to open GitHub to follow them:
FM-STEP from its CHANGELOG.md, DSS1 from its release tags and commits, CineSlice from its commits
(TestFlight builds marked). The GitHub Actions workflow runs this every day and on every push."""
import argparse, datetime as dt, html, os, re, shutil, subprocess
from collections import OrderedDict

MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def git_log(repo, n=400):
    out = subprocess.run(["git", "-C", repo, "log", f"-{n}", "--format=%ad\t%s", "--date=short"],
                         capture_output=True, text=True, check=True).stdout
    return [l.split("\t", 1) for l in out.splitlines() if "\t" in l]


def git_tags(repo):
    out = subprocess.run(["git", "-C", repo, "for-each-ref", "--sort=-creatordate",
                          "--format=%(refname:short)\t%(creatordate:short)", "refs/tags"],
                         capture_output=True, text=True).stdout
    return [l.split("\t") for l in out.splitlines() if "\t" in l]


def tidy(s, limit=150):
    s = re.sub(r"\s+", " ", s).strip()
    s = s.split("; ")[0]                       # first clause of long commit subjects
    return s if len(s) <= limit else s[:limit - 1].rsplit(" ", 1)[0] + "…"


SKIP = re.compile(r"^(Merge |README|project\.yml|Biquad|Bump |Fix typo|\.gitignore|Make V2 the main|Add the release-extras)", re.I)


def fmstep_updates(repo):
    """CHANGELOG headings: '## 0.10.1 — title (1 Dec 2026)' or '## 0.9.58 — 30 Nov (title)'."""
    items = []
    year = 2026
    for line in open(os.path.join(repo, "CHANGELOG.md"), encoding="utf-8"):
        m = re.match(r"^## (\d+\.\d+(?:\.\d+)?)\s+—\s+(.*)$", line.strip())
        if not m:
            continue
        ver, rest = m.groups()
        d = re.search(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(?:\s+(\d{4}))?", rest)
        if not d:
            continue
        date = dt.date(int(d.group(3) or year), MON[d.group(2)], int(d.group(1)))
        title = re.sub(r"\(?\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(\s+\d{4})?\)?", "", rest)
        title = title.strip(" —()").replace("(", "").replace(")", "").strip(" —,")
        # SampleBoot was only on the developer's own card; it isn't part of FM-STEP, so the public site leaves it out.
        if re.search(r"SampleBoot|SampQOL|SamplQOL", title, re.I):
            title = ", ".join(t for t in re.split(r",\s*", title) if not re.search(r"SampleBoot|SampQOL|SamplQOL", t, re.I))
            if not title:
                continue
        items.append(dict(date=date, label=f"v{ver}", text=tidy(title or "Update", 160), big=ver.count(".") == 1 or ver.endswith(".0") or ver == "0.10.1"))
    return items


def fmstep_next(repo, ref="origin/next"):
    """The `next` branch's versions, not released yet: '## 0.15.2 — on the test card 2026-12-10 (the `next` line)'
    or '## 0.15.3 — not released yet (the `next` line)'. Each one's text is the bold heads of its bullets.
    Read from the fm-step clone itself (the workflow fetches every branch), so the workflow needs no change."""
    r = subprocess.run(["git", "-C", repo, "show", f"{ref}:CHANGELOG.md"], capture_output=True, text=True)
    if r.returncode != 0:
        return []
    items, cur = [], None
    for line in r.stdout.splitlines():
        m = re.match(r"^## (\d+\.\d+\.\d+)\s+—\s+(.*)$", line.strip())
        if m:
            cur = None
            if "`next` line" in m.group(2):
                d = re.search(r"(\d{4})-(\d{2})-(\d{2})", m.group(2))
                cur = dict(date=dt.date(*map(int, d.groups())) if d else None, label=f"v{m.group(1)}", heads=[], big=m.group(1).endswith(".0"))
                items.append(cur)
            continue
        b = re.match(r"^- \*\*(.+?)\*\*", line)
        if cur is not None and b:
            cur["heads"].append(re.sub(r"[`*]", "", b.group(1)).strip(" .:"))
    for it in items:
        it["text"] = tidy(" · ".join(it.pop("heads")) or "Update", 200)
    return items


def commit_updates(repo, milestone_re=None, tags=None):
    by_day = OrderedDict()
    for d, s in git_log(repo):
        if SKIP.search(s):
            continue
        by_day.setdefault(d, []).append(s)
    tag_by_day = {}
    for t, d in tags or []:
        tag_by_day.setdefault(d, t)
    items = []
    for d, subs in by_day.items():
        date = dt.date.fromisoformat(d)
        miles = [s for s in subs if milestone_re and milestone_re.search(s)]
        rest = [s for s in subs if s not in miles]
        if miles:
            for s in miles:
                label, _, text = s.partition(":")
                items.append(dict(date=date, label=label.replace(" for TestFlight", "").strip(), text=tidy(text or s), big=True))
        if rest:
            label = tag_by_day.get(d, "")
            items.append(dict(date=date, label=label.replace("v", "V", 1) if label else "", text=" · ".join(tidy(s, 90) for s in rest[:3])
                              + (f" · and {len(rest) - 3} more" if len(rest) > 3 else ""), big=bool(label)))
    return items


PROJECTS = [
    dict(key="dss1", name="DSS1", color="#E6A800", kind="Digital Sample Station for macOS",
         headline="Your music, ready for the show.",
         blurb="Get your music ready for the show or the session: sort it, prep cues and loops, shape the sound, chop it onto 128 pads, and deliver it to Rekordbox, Serato or your MPC. Built like a 60s–80s hi-fi with displays from now. Your files are never changed.",
         facts=[("Runs on", "Mac, macOS 13 or later"),
                ("Works with", "Rekordbox, Serato and the MPC"),
                ("Price", "Free (open source, AGPL-3.0)"),
                ("Status", "V2.1 beta, testers wanted")],
         features=[("Sort and prep", "Sort your crates, set cues and loops, and get every track ready before the gig."),
                   ("Chop", "Slice audio onto 128 pads and play it back the way you would on hardware."),
                   ("Deliver", "Send the result to Rekordbox, Serato or your MPC."),
                   ("Safe", "Your original files are never changed.")],
         status="V2.1 beta · macOS 13+ · free · testers wanted", img="dss1.jpg", fig="Chop screen · macOS",
         links=[("Download", "https://github.com/DarrenAlexanderCole/DSS1/releases/latest"),
                ("Beta guide (PDF)", "https://github.com/DarrenAlexanderCole/DSS1/raw/v2/docs/DSS1-V2-Beta-Guide.pdf"),
                ("Source", "https://github.com/DarrenAlexanderCole/DSS1")],
         note="Free, and looking for people to test it and use it. Tell me what works and what doesn't: changes come from the people using it.",
         feedback=("Send feedback", "https://github.com/DarrenAlexanderCole/DSS1/issues")),
    dict(key="fm-step", name="FM-STEP", color="#FE2814", kind="Groovebox for the Akai MPC Sample",
         headline="A groovebox inside your MPC Sample.",
         blurb="A synth and sampler groovebox that runs on the MPC Sample from the SD card: eight synth tracks on instruments modelled on classic hardware, eight sample tracks, a step sequencer with a piano roll and song mode, live performance effects, and one shared room every track plays in. Nothing is flashed; the stock MPC is one exit away.",
         facts=[("Runs on", "Akai MPC Sample, firmware 1.3.0.12, from the SD card"),
                ("Sounds", "Eight instruments after classic hardware (Minitaur, ARP 2600, DX7, OB-X8, Nord organs and more), plus 16-pad sample kits"),
                ("Price", "Free (open source, GPL-3.0)"),
                ("Status", "Experimental release, v0.10.1")],
         features=[("Sixteen tracks", "Tracks 1–8 play instruments after the Minitaur, ARP 2600, DX7, OB-X8 and more, up to 12 voices each; tracks 9–16 play 16-pad sample kits."),
                   ("Patterns and songs", "128 patterns of up to 64 steps, a piano roll for melodies and a song mode to chain them."),
                   ("Hands on", "Fader effects, a mixer and an effects rack, all from the MPC's own pads and knobs."),
                   ("Nothing flashed", "It runs from the SD card. Take the card out and the stock MPC is back.")],
         status="v0.10.1 · experimental · free", img="fmstep.png", fig="MPC Sample · SD card",
         links=[("Download", "https://github.com/DarrenAlexanderCole/fm-step/releases/latest"),
                ("Manual (PDF)", "https://darrenalexandercole.github.io/fm-step/FM-STEP-manual.pdf"),
                ("Press page", "https://darrenalexandercole.github.io/fm-step/press/"),
                ("Source", "https://github.com/DarrenAlexanderCole/fm-step")],
         credit=("The release card boots with HS Boot by ", "Henry Skillz", "https://github.com/henryskillz")),
    dict(key="cineslice", name="CineSlice", color="#0078FE", kind="Video editor for iPhone",
         headline="A film editing table in your pocket.",
         blurb="A native iPhone video editor built like a vintage film editing table. Arrange and trim clips, line them up against a song, ride the volume, and release a 9:16, 4:5 or 16:9 video for Instagram. Footage is never modified, and every edit can be undone.",
         facts=[("Runs on", "iPhone and iPad"),
                ("Exports", "9:16, 4:5 and 16:9"),
                ("Price", "Free"),
                ("Status", "Public TestFlight beta")],
         features=[("Cut to the music", "Arrange and trim clips and line them up against a song."),
                   ("Ride the levels", "Shape the volume through the edit, by hand."),
                   ("Ready to post", "Release a 9:16, 4:5 or 16:9 video for Instagram."),
                   ("Nothing lost", "Footage is never modified, and every edit can be undone.")],
         status="Public beta · iPhone and iPad · free", img="cineslice-lightbox.jpg", fig="LIGHTBOX · iPhone · TestFlight",
         gallery=[("cineslice-lightbox-2.jpg", "LIGHTBOX: two video lanes and a song, with the fade drawn on the audio"),
                  ("cineslice-arrange.jpg", "ARRANGE: the 9:16 viewer and the clips in order")],
         links=[("Join the beta", "https://testflight.apple.com/join/8gvcsFk2"),
                ("Source", "https://github.com/DarrenAlexanderCole/CineSlice")],
         note="Free on TestFlight. Install TestFlight from the App Store, then open the link on your iPhone or iPad."),
]

# Sound pages: off for now. Set SHOW_SOUND = True to bring the SP Sound Library page and home section back.
SHOW_SOUND = False
SOUNDS = [
    dict(key="sp-sound-library", name="SP Sound Library", color="#A028FE", kind="Sound library for a game",
         headline="Sounds for a game, in the making.",
         blurb="The working playlist of sounds Darren is making for a game: spaces and distances built from layered delays, "
               "sub bass under high notes, noise and tornado textures, and the Mushroom four-part loops. It grows as the game does.",
         facts=[("Tracks", "24 so far, about 4 hours 35 minutes"), ("Genre", "Electronic"),
                ("Status", "Working playlist, updated as new sounds are made"), ("Listen", "Free on SoundCloud")],
         url="https://soundcloud.com/alexander-857450270/sets/sp-sound-library", playlist="2088285931"),
]

MISSION_HEAD = "Tools explain practice."
STRAP = "Sound creates the vision."
MISSION = ("Darren Alexander Cole shares an ever-growing suite of tools he has created to reflect on years of his practice: "
           "digital tools for utility and for sparks of inspiration. This kit is a reminder to make.")
MISSION2 = ("Free tools built on the world around us. Experience brings reality to how we program our tools: applications can "
            "mimic our lifestyle, recreate our emotions and define our creative tastes. DSS1 gets the sound ready, FM-STEP "
            "makes the music, CineSlice tells the story.")

BIO = [
    "Darren Alexander Cole is a moving image sound artist, researcher and developer. For more than 20 years he has worked "
    "where sound meets picture, from 16mm film and music video to live broadcast, installation, and augmented and virtual "
    "reality. His films sit between documentary and fiction, drawing on direct cinema and cinéma vérité.",
    "He holds a BFA from the University of Wisconsin–Milwaukee and an MFA in Film/Video from MassArt, and is a PhD student "
    "in Computational Media at Worcester Polytechnic Institute (WPI). His community-engaged research looks at where media "
    "literacy, ethics and social justice meet in emerging technology.",
]

CREDITS = [
    ("2020", "Streaming Outta Fenway", "Co-producer and video editor. Dropkick Murphys, with Bruce Springsteen, the first U.S. stadium concert without an audience; it raised over $700,000 for charity.", "https://plsn.com/articles/event-production/streaming-outta-fenway/"),
    ("2011", "GQ, Rick Ross profile", "Named in GQ's October 2011 cover story as the editor working through the night in Rick Ross's basement editing suite.", "https://www.gq.com/story/rick-ross-interview-gq-october-2011"),
    ("", "Star Seeds", "Co-producer on Missy Whiteman's four-season video installation drawing on Arapaho, Dakota and Anishinabe teachings.", "https://www.starseed-nation.com/about/"),
    ("2021", "Revolutionary Spaces Artist Fellow", "Exhibited at the Old South Meeting House in Boston and in SOURCE at MassArt x SoWa.", "https://sowa.massart.edu/artist/darren-alexander-cole/"),
    ("", "Music and brands", "Work with Rick Ross and John Legend, and commercial projects for Bombay Sapphire and MIT.", "https://urbanoproject.org/darren-cole"),
]
PROFILES = [("GitHub", "https://github.com/DarrenAlexanderCole"),
            ("WPI", "https://www.wpi.edu/student-experience/community/voices/darren-cole"),
            ("FM-STEP press page", "https://darrenalexandercole.github.io/fm-step/press/")]


def fmt(d):
    return f"{d.day} {d.strftime('%b')} {d.year}"


def esc(s):
    return html.escape(s, quote=True)


def update_rows(items, color, limit=None, show_project=None):
    rows = []
    for it in items[:limit] if limit else items:
        proj = f'<a class="pj" style="--c:{show_project[1]}" href="{show_project[2]}">{esc(show_project[0])}</a>' if show_project else ""
        lab = f"<b>{esc(it['label'])}</b> " if it["label"] else ""
        when = f'<time datetime="{it["date"].isoformat()}">{fmt(it["date"])}</time>' if it["date"] else "<time>In testing</time>"
        rows.append(f'<li class="{"big" if it["big"] else ""}" style="--c:{color}">{when}'
                    f'<div>{proj}{lab}{esc(it["text"])}</div></li>')
    return "\n".join(rows)


def latest_label(items):
    for it in items:
        if it["label"]:
            return it["label"]
    return fmt(items[0]["date"]) if items else ""


def btn(t, u, primary=False, arrow=False):
    return f'<a class="btn{" primary" if primary else ""}" href="{u}">{esc(t)}{" →" if arrow else ""}</a>'


def shell(title, desc, root, body, ticker, built, current=None, sub=None, color="#FE2814"):
    nav = "".join(f'<a href="{root}projects/{p["key"]}/"{" aria-current=page" if current == p["key"] else ""}>{esc(p["name"])}</a>' for p in PROJECTS)
    subnav = ""
    if sub:
        cur = lambda w: " aria-current=page" if sub == w else ""
        subnav = (f'<div class="sub" style="--c:{color}"><a href="{root}projects/{current}/"{cur("overview")}>Overview</a>'
                  f'<a href="{root}projects/{current}/changelog/"{cur("changelog")}>Changelog</a></div>')
    sound_nav = (f'<a href="{root}sound/sp-sound-library/"{" aria-current=page" if current == "sp-sound-library" else ""}>Sound</a>' if SHOW_SOUND else "")
    tick = "".join(f'<a href="{root}projects/{p["key"]}/changelog/">{esc(p["name"])}<em>{esc(lab)}</em></a>' for p, lab in ticker)
    foot = "".join(f'<a href="{root}projects/{p["key"]}/changelog/">{esc(p["name"])} changelog</a>' for p in PROJECTS)
    css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "site.css"), encoding="utf-8").read()
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="https://darrenalexandercole.github.io/img/share.png"><meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500&display=swap">
<style>{css}</style></head><body>
<a class="skip" href="#main">Skip to content</a>
<aside class="ticker" aria-label="Latest releases"><div class="wrap"><b>Latest</b>{tick}</div></aside>
<div class="stripe"><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
<header class="top"><div class="wrap"><nav aria-label="Projects"><a class="home" href="{root}">Darren Alexander Cole</a><span class="pl">{nav}{sound_nav}<a href="https://github.com/DarrenAlexanderCole">GitHub</a></span></nav>{subnav}</div></header>
<main id="main"><div class="wrap">{body}</div></main>
<footer><div class="wrap"><p>© {built.year} Darren Alexander Cole. FM-STEP is GPL-3.0 and DSS1 is AGPL-3.0. Independent projects, not affiliated with or endorsed by Akai Professional, inMusic, Pioneer DJ, Serato or Apple. MPC and MPC Sample are trademarks of inMusic Brands.</p>
<nav aria-label="Footer"><a href="{root}">Home</a>{foot}<a href="https://github.com/DarrenAlexanderCole">GitHub</a></nav>
<p class="built">Updates are built from the projects' own changelogs and commits. Last built {fmt(built)}.</p></div></footer>
</body></html>"""


def figure(p, root, label=None):
    n = label or f"Fig. {PROJECTS.index(p) + 1:02d}"
    return (f'<figure class="fig"><div class="shot {p["key"]}"><img src="{root}img/{p["img"]}" alt="{esc(p["name"])} screen"></div>'
            f'<figcaption><span><b>{n}</b> &nbsp;{esc(p["name"])}</span><span>{esc(p["fig"])}</span></figcaption></figure>')


def home(updates, ticker, built):
    rows = []
    for p in PROJECTS:
        days = OrderedDict()
        for it in updates[p["key"]]:
            days.setdefault(it["date"], []).append(it)
        for d, its in list(days.items())[:4]:
            labels = [it["label"] for it in its if it["label"]]
            label = labels[0] if len(labels) == 1 else (f"{labels[-1]}–{labels[0]}" if labels else "")
            text = " · ".join(it["text"] for it in its[:2]) + (f" · and {len(its) - 2} more" if len(its) > 2 else "")
            rows.append((dict(date=d, label=label, text=text, big=any(it["big"] for it in its)), p))
    latest = sorted(rows, key=lambda x: x[0]["date"], reverse=True)[:12]
    feed = "\n".join(update_rows([it], p["color"], show_project=(p["name"], p["color"], f"projects/{p['key']}/changelog/")) for it, p in latest)
    cards = ""
    for p in PROJECTS:
        cards += (f'<a class="card" href="projects/{p["key"]}/" style="--c:{p["color"]}"><div class="shot {p["key"]}"><img src="img/{p["img"]}" alt="" loading="lazy"></div>'
                  f'<div class="cb"><div class="kind"><i></i>{esc(p["kind"])}</div><h3>{esc(p["name"])}</h3><p>{esc(p["headline"])}</p>'
                  f'<div class="st">{esc(p["status"])}<br>Updated {fmt(updates[p["key"]][0]["date"])}</div></div></a>')
    sd = SOUNDS[0]
    sound = "" if not SHOW_SOUND else (f'<section class="block split" id="sound" style="--c:{sd["color"]}"><div><p class="eyebrow">02 · Sound</p><h2>{esc(sd["name"])}</h2>'
             f'<p class="small">{esc(sd["blurb"])}</p><a class="more" href="sound/{sd["key"]}/">More about it →</a></div>{player(sd, 300)}</section>')
    credits = "".join(f'<li><time>{y}</time><div><a href="{u}"><b>{esc(t)}</b></a> {esc(d)}</div></li>' for y, t, d, u in CREDITS)
    profiles = "".join(f'<a href="{u}">{esc(t)} ↗</a>' for t, u in PROFILES)
    body = f"""
<section class="hero" style="--c:#FE2814"><div><p class="eyebrow c">Moving image sound artist · Researcher · Developer</p><h1>{esc(MISSION_HEAD)}</h1>
<p class="strap">{esc(STRAP)}</p>
<p class="lede">{esc(MISSION)}</p><p class="lede">{esc(MISSION2)}</p>
<div class="btns">{btn("The projects", "#projects", True, True)}{btn("Latest updates", "#updates")}{btn("About", "#about")}</div></div>
<figure class="fig portrait"><div class="shot"><img src="img/darren.jpg" alt="Darren Alexander Cole"></div></figure></section>
<section id="projects"><p class="eyebrow">01 · Projects</p><div class="cards">{cards}</div></section>
{sound}
<section class="block split" id="updates"><div><p class="eyebrow">02 · What changed</p><h2>Latest updates</h2><p class="small">From DSS1, FM-STEP and CineSlice, newest first, straight from their changelogs. No GitHub account needed.</p></div>
<ol class="log">{feed}</ol></section>
<section class="block" id="about"><p class="eyebrow">03 · About</p><h2>Darren Alexander Cole</h2><div class="profiles">{profiles}</div></section>"""
    return shell("Darren Alexander Cole · artist, researcher, developer",
                 "DSS1, FM-STEP and CineSlice: free tools from filmmaker Darren Alexander Cole, and what changed in each, without digging through GitHub.", "", body, ticker, built)


NEXT_HEAD = "Coming next: the new line"
NEXT_TEXT = ("Not released yet. A new line of FM-STEP is being built and played on the MPC Sample now: all eight instruments "
             "redone after real hardware, the MPC's four cores put to work, oversampled analog circuits, and one shared room "
             "for every track. The download above is still {rel}; these come in a later release.")


def next_section(p, limit=None):
    """FM-STEP's `next` line, not released yet: its own block, so it never reads as the current version."""
    items = p.get("next") or []
    if not items:
        return ""
    rel = re.search(r"v\d+\.\d+\.\d+", p["status"])
    return (f'<section class="block split" style="--c:{p["color"]}"><div><p class="eyebrow">In testing · not released</p>'
            f'<h2>{esc(NEXT_HEAD)}</h2><p class="small">{esc(NEXT_TEXT.format(rel=rel.group(0) if rel else "the last release"))}</p></div>'
            f'<ol class="log">{update_rows(items, p["color"], limit)}</ol></section>')


def overview(p, items, ticker, built):
    root = "../../"
    facts = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in p["facts"])
    btns = btn(*p["links"][0], True, True) + (btn(*p["links"][1]) if len(p["links"]) > 1 else "") + btn("Changelog", "changelog/")
    credit = ""
    if p.get("credit"):
        a, name, url = p["credit"]
        credit = f'<p class="credit">{esc(a)}<a href="{url}">{esc(name)}</a>.</p>'
    fb = f' <a href="{p["feedback"][1]}">{esc(p["feedback"][0])} →</a>' if p.get("feedback") else ""
    note = f'<p class="note">{esc(p["note"])}{fb}</p>' if p.get("note") else ""
    if p.get("feedback"):
        btns += btn(*p["feedback"])
    feats = "".join(f'<div><span class="n">{i + 1:02d}</span><h3>{esc(h)}</h3><p>{esc(t)}</p></div>' for i, (h, t) in enumerate(p["features"]))
    more = "".join(btn(t, u, i == 0) for i, (t, u) in enumerate(p["links"]))
    gallery = ""
    if p.get("gallery"):
        gallery = ('<section class="block" style="--c:' + p["color"] + '"><p class="eyebrow">Screens</p><div class="gallery">'
                   + "".join(f'<figure><img src="{root}img/{f}" alt="{esc(c)}" loading="lazy"><figcaption>{esc(c)}</figcaption></figure>' for f, c in p["gallery"])
                   + '</div></section>')
    body = f"""
<section class="hero" style="--c:{p["color"]}"><div><p class="eyebrow c">{esc(p["name"])} · {esc(p["kind"])}</p><h1>{esc(p["headline"])}</h1>
<p class="lede">{esc(p["blurb"])}</p><dl class="facts">{facts}</dl><div class="btns">{btns}</div>{note}{credit}</div>{figure(p, root)}</section>
<section class="feats" style="--c:{p["color"]}">{feats}</section>{gallery}{next_section(p, 8)}
<section class="block split" style="--c:{p["color"]}"><div><p class="eyebrow">Recent changes</p><h2>What's new</h2><a class="more" href="changelog/">Full changelog →</a></div>
<ol class="log">{update_rows(items, p["color"], 6)}</ol></section>
<section class="block" style="--c:{p["color"]}"><p class="eyebrow">Get {esc(p["name"])}</p><div class="btns" style="margin-top:0">{more}</div></section>"""
    return shell(f"{p['name']} · {p['headline']}", p["blurb"], root, body, ticker, built, p["key"], "overview", p["color"])


def player(sd, height=450):
    src = ("https://w.soundcloud.com/player/?url=https%3A//api.soundcloud.com/playlists/" + sd["playlist"]
           + "&color=%23" + sd["color"][1:] + "&auto_play=false&hide_related=true&show_comments=false&show_user=true&show_reposts=false&visual=false")
    return f'<iframe class="sc" title="{esc(sd["name"])} on SoundCloud" height="{height}" scrolling="no" frameborder="no" allow="autoplay" loading="lazy" src="{src}"></iframe>'


def sound_page(sd, ticker, built):
    root = "../../"
    facts = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in sd["facts"])
    body = f"""
<section class="hero" style="--c:{sd["color"]}"><div><p class="eyebrow c">{esc(sd["name"])} · {esc(sd["kind"])}</p><h1>{esc(sd["headline"])}</h1>
<p class="lede">{esc(sd["blurb"])}</p><dl class="facts">{facts}</dl><div class="btns">{btn("Listen on SoundCloud", sd["url"], True, True)}</div></div>
<figure class="fig player">{player(sd)}<figcaption><span><b>Listen</b> &nbsp;{esc(sd["name"])}</span><span>SoundCloud</span></figcaption></figure></section>"""
    return shell(f"{sd['name']} · {sd['headline']}", sd["blurb"], root, body, ticker, built, sd["key"], None, sd["color"])


def changelog(p, items, ticker, built):
    root = "../../../"
    months = OrderedDict()
    for it in items:
        months.setdefault(it["date"].strftime("%B %Y"), []).append(it)
    log = "".join(f'<p class="month">{m}</p><ol class="log">{update_rows(its, p["color"])}</ol>' for m, its in months.items())
    src = "changelog" if p["key"] == "fm-step" else "commits and release tags"
    body = f"""
<section class="hero one" style="--c:{p["color"]}"><div><p class="eyebrow c">{esc(p["name"])} · Changelog</p><h1>What changed in {esc(p["name"])}.</h1>
<p class="lede">Every update, newest first, taken straight from the project's own {src}. Currently {esc(p["status"])}.</p>
<div class="btns">{"".join(btn(t, u, i == 0) for i, (t, u) in enumerate(p["links"][:2]))}</div></div></section>
{next_section(p)}<section style="--c:{p["color"]}">{log}</section>"""
    return shell(f"{p['name']} changelog", f"Every {p['name']} update, newest first.", root, body, ticker, built, p["key"], "changelog", p["color"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fmstep", required=True); ap.add_argument("--fmstep-next", default="origin/next"); ap.add_argument("--dss1", required=True)
    ap.add_argument("--cineslice", required=True); ap.add_argument("--out", default="site"); ap.add_argument("--explicit-index", action="store_true")
    a = ap.parse_args()
    updates = {
        "fm-step": fmstep_updates(a.fmstep),
        "dss1": commit_updates(a.dss1, tags=git_tags(a.dss1)),
        "cineslice": commit_updates(a.cineslice, milestone_re=re.compile(r"^Build \d+ for TestFlight", re.I)),
    }
    for k in updates:
        updates[k].sort(key=lambda it: it["date"], reverse=True)
    # FM-STEP's card shows its newest release tag (vX.Y.Z), so a new release needs no edit here.
    rel = sorted((t for t, _ in git_tags(a.fmstep) if re.fullmatch(r"v\d+\.\d+\.\d+", t)),
                 key=lambda t: tuple(int(x) for x in t[1:].split(".")))
    if rel:
        for p in PROJECTS:
            if p["key"] == "fm-step":
                p["status"] = p["status"].replace("v0.10.1", rel[-1])
                p["facts"] = [(k, v.replace("v0.10.1", rel[-1])) for k, v in p["facts"]]
    for p in PROJECTS:  # FM-STEP's `next` branch: what is being tested, shown apart from the releases
        if p["key"] == "fm-step":
            p["next"] = fmstep_next(a.fmstep, a.fmstep_next)
    os.makedirs(os.path.join(a.out, "img"), exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    for f in os.listdir(os.path.join(here, "img")):
        shutil.copy(os.path.join(here, "img", f), os.path.join(a.out, "img", f))
    built = dt.date.today()
    ticker = [(p, latest_label(updates[p["key"]])) for p in PROJECTS]
    def w(path, text):
        if a.explicit_index:
            text = re.sub(r'href="((?:\.\./)*(?:projects/[^"#]*/)?)"', lambda m: f'href="{m.group(1)}index.html"', text)
            text = re.sub(r'href="((?:\.\./)*projects/[^"#]*/|changelog/)"', lambda m: f'href="{m.group(1)}index.html"', text)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(text)
    w(os.path.join(a.out, "index.html"), home(updates, ticker, built))
    for p in PROJECTS:
        w(os.path.join(a.out, "projects", p["key"], "index.html"), overview(p, updates[p["key"]], ticker, built))
        w(os.path.join(a.out, "projects", p["key"], "changelog", "index.html"), changelog(p, updates[p["key"]], ticker, built))
    for sd in SOUNDS if SHOW_SOUND else []:
        w(os.path.join(a.out, "sound", sd["key"], "index.html"), sound_page(sd, ticker, built))
    open(os.path.join(a.out, ".nojekyll"), "w").close()
    print("built", a.out, {k: len(v) for k, v in updates.items()}, "fm-step next:", len(PROJECTS[1].get("next") or []))


if __name__ == "__main__":
    main()
