#!/usr/bin/env python3
"""Generate animated 'contribution squares' SVG cards for a GitHub profile README.
No JavaScript: animation lives inside the SVG (SMIL). Run daily by GitHub Actions.
Data comes from the public GitHub API; falls back to baked-in defaults offline.
"""
import json, os, random, urllib.request, html
from collections import Counter

USER = "ahmedmagdyoff"
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

def api(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-squares",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

# ---------- data (real values, refreshed by the Action) ----------
data = dict(name="AHMED MAGDY", repos=9, followers=7, following=19, stars=0, years=5,
            languages=[("TypeScript",34),("PHP",24),("JavaScript",18),("CSS",14),("Python",10)],
            contributions=None, streak=None, days=None)
try:
    u = api(f"https://api.github.com/users/{USER}")
    data.update(repos=u["public_repos"], followers=u["followers"], following=u["following"])
    import datetime
    created = datetime.datetime.fromisoformat(u["created_at"].replace("Z", "+00:00"))
    data["years"] = max(1, round((datetime.datetime.now(datetime.timezone.utc) - created).days / 365.25))
    repos = api(f"https://api.github.com/users/{USER}/repos?per_page=100")
    data["stars"] = sum(r["stargazers_count"] for r in repos)
    langs = Counter()
    for r in repos:
        if r["fork"]:
            continue
        try:
            for k, v in api(r["languages_url"]).items():
                langs[k] += v
        except Exception:
            pass
    if langs:
        total = sum(langs.values())
        top = langs.most_common(5)
        pct = [max(1, round(v/total*100)) for _, v in top]
        pct[0] += 100 - sum(pct)
        data["languages"] = [(k, p) for (k, _), p in zip(top, pct)]
except Exception as e:
    print("API fallback:", e)

# contributions via GraphQL (needs token, present in Actions)
if TOKEN:
    try:
        q = {"query": "query{user(login:\"%s\"){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount}}}}}}" % USER}
        req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps(q).encode(),
            headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "profile-squares"})
        cal = json.load(urllib.request.urlopen(req, timeout=20))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        days = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
        data["days"], data["contributions"] = days, cal["totalContributions"]
        best = cur = 0
        for c in days:
            cur = cur + 1 if c else 0
            best = max(best, cur)
        data["streak"] = best
    except Exception as e:
        print("GraphQL fallback:", e)

# ---------- themes / helpers ----------
THEMES = {
 "dark":  dict(bg="#0d1117", card="#161b22", border="#30363d", text="#e6edf3", muted="#8b949e",
               squares=["#161b22","#003366","#0059b3","#0080ff","#4da6ff"], accent="#0080ff"),
 "light": dict(bg="#ffffff", card="#f6f8fa", border="#d0d7de", text="#1f2328", muted="#656d76",
               squares=["#ebedf0","#99ccff","#4da6ff","#0080ff","#0059b3"], accent="#0066cc"),
}
FONT = 'font-family="Segoe UI,Helvetica,Arial,sans-serif"'
MONO = 'font-family="SFMono-Regular,Consolas,Liberation Mono,monospace"'

def esc(s): return html.escape(str(s))

def sq(x, y, s, fill, delay=0.0, dur=9.0, rx=2):
    return (f"<rect x='{x:.1f}' y='{y:.1f}' width='{s}' height='{s}' rx='{rx}' fill='{fill}' opacity='0'>"
            f"<animate attributeName='opacity' values='0;1;1;1' keyTimes='0;0.08;0.92;1' "
            f"dur='{dur}s' begin='{delay:.2f}s' fill='freeze'/></rect>")

def txt(x, y, s, t, size=15, fill=None, weight="400", anchor="start", mono=False, delay=0.0):
    return (f"<text x='{x}' y='{y}' font-size='{size}' font-weight='{weight}' fill='{fill or t['text']}' "
            f"text-anchor='{anchor}' {MONO if mono else FONT} opacity='0'>{esc(s)}"
            f"<animate attributeName='opacity' values='0;1' dur='0.6s' begin='{delay:.2f}s' fill='freeze'/></text>")

def card(w, h, t, title, body):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
            f"<rect width='{w}' height='{h}' rx='12' fill='{t['bg']}' stroke='{t['border']}'/>"
            + txt(28, 38, title, t, 13, t["accent"], "700", mono=True, delay=0.1)
            + "".join(sq(28+i*16, 48, 11, t["squares"][1+(i % 4)], 0.05*i) for i in range(6))
            + body + "</svg>")

# 5x7 pixel font for the name
FONT5 = {
 'A':["01110","10001","10001","11111","10001","10001","10001"],
 'H':["10001","10001","10001","11111","10001","10001","10001"],
 'M':["10001","11011","10101","10101","10001","10001","10001"],
 'E':["11111","10000","10000","11110","10000","10000","11111"],
 'D':["11110","10001","10001","10001","10001","10001","11110"],
 'G':["01110","10001","10000","10111","10001","10001","01111"],
 'Y':["10001","10001","01010","00100","00100","00100","00100"],
 ' ':["00000"]*7,
}

def avatar_squares(t, x0, y0, n=34, cell=5.4):
    """Redraw the GitHub avatar as contribution squares (needs Pillow; else letter A)."""
    try:
        from PIL import Image
        import io
        req = urllib.request.Request(f"https://avatars.githubusercontent.com/u/83898142?v=4&s=200",
                                     headers={"User-Agent": "profile-squares"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("L").resize((n, n))
        px = list(im.getdata())
        out = []
        for i, v in enumerate(px):
            if v > 190: continue  # light background -> no square (keeps letters bold)
            lvl = 4 if v < 120 else 3  # high-contrast letters only
            out.append(sq(x0+(i % n)*cell, y0+(i//n)*cell, cell-1.5, t["squares"][lvl],
                          delay=(i % n)*0.03 + (i//n)*0.02))
        return "".join(out)
    except Exception as e:
        print("avatar fallback:", e)
        return "".join(sq(x0+c*14, y0+r*14, 11, t["squares"][4], 0.05*(r+c))
                       for r, row in enumerate(FONT5['A']) for c, b in enumerate(row) if b == '1')

def header(t):
    body = [avatar_squares(t, 36, 36)]
    # name in squares
    x, y, cell = 250, 66, 8.5  # 11 chars * 6 * 8.5 = 561px -> ends ~803, safe margin in 900 card
    rng = random.Random(7)
    for ch in "AHMED MAGDY":
        for r, row in enumerate(FONT5[ch]):
            for c, b in enumerate(row):
                if b == '1':
                    body.append(sq(x+c*cell, y+r*cell, cell-2, t["squares"][rng.randint(2,4)],
                                   delay=0.3 + (x+c*cell-250)/900))
        x += 6*cell
    body.append(txt(250, 175, "Computer Science Student • Full-Stack Web Developer", t, 17, weight="600", delay=1.2))
    body.append(txt(250, 202, "Node.js • React.js • WordPress   |   Egypt   |   Freelance", t, 15, t["muted"], delay=1.4))
    body.append(txt(250, 228, "ahmedmagdy.me", t, 15, t["accent"], mono=True, delay=1.6))
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='900' height='258' viewBox='0 0 900 258'>"
            f"<rect width='900' height='258' rx='12' fill='{t['bg']}' stroke='{t['border']}'/>"
            + "".join(body) + "</svg>")

def about(t):
    lines = ["cs-student @ Thebes Academy (3rd year) — ICPC community",
             "full-stack: Laravel/PHP • Node.js • React/Next.js • WordPress",
             "learning: System Design • Docker • CI/CD",
             "building: VocaVault, Thebes ICPC, Qutoof Academy"]
    body = [f"<line x1='44' y1='78' x2='44' y2='{78+len(lines)*34}' stroke='{t['accent']}' stroke-width='2'/>"]
    for i, ln in enumerate(lines):
        y = 92 + i*34
        body.append(sq(38, y-11, 12, t["squares"][4], 0.3+i*0.5, rx=6))
        body.append(txt(66, y, f"* {ln}", t, 15, mono=True, delay=0.4+i*0.5))
    return card(900, 78+len(lines)*34+26, t, "$ git log --oneline about-me", "".join(body))

def stack(t):
    tools = ["Laravel","PHP","MySQL","Node.js","React","Next.js","TypeScript",
             "JavaScript","WordPress","Git","Linux","Nginx","Docker*"]
    body, x, y = [], 28, 84
    for i, name in enumerate(tools):
        w = 52 + len(name)*9.5  # icon+gap+text+right padding, text stays inside
        if x + w > 872: x, y = 28, y + 52
        body.append(f"<g opacity='0'><rect x='{x}' y='{y}' width='{w}' height='38' rx='8' fill='{t['card']}' stroke='{t['border']}'/>"
                    + sq(x+10, y+13, 12, t["squares"][1+i % 4], 0)
                    + txt(x+30, y+24, name, t, 14, weight="600")
                    + f"<animate attributeName='opacity' values='0;1' dur='0.4s' begin='{0.2+i*0.15:.2f}s' fill='freeze'/></g>")
        x += w + 14
    return card(900, y+72, t, "$ stack --blocks", "".join(body))

def stats(t):
    items = [("Public repos", data["repos"]), ("Followers", data["followers"]),
             ("Following", data["following"]), ("Stars earned", data["stars"]),
             ("Years on GitHub", data["years"])]
    body = []
    # five towers spread evenly across the full card width (28..872)
    slot = (872 - 28) / len(items)
    for i, (label, val) in enumerate(items):
        cx = 28 + slot * (i + 0.5)
        blocks = min(10, max(1, int(val) if int(val) < 50 else 10))
        for b in range(blocks):
            body.append(sq(cx-17, 168-b*11, 34, t["squares"][1+b % 4], 0.2+i*0.2+b*0.09, rx=3))
        body.append(txt(cx, 196, str(val), t, 22, weight="700", anchor="middle", delay=0.8+i*0.2))
        body.append(txt(cx, 218, label, t, 12.5, t["muted"], anchor="middle", delay=0.9+i*0.2))
    return card(900, 240, t, "$ stats --towers", "".join(body))

def languages(t):
    colors = ["#3178c6","#4F5D95","#f1e05a","#563d7c","#3572A5"]
    cells, i = [], 0
    for li, (name, pct) in enumerate(data["languages"]):
        for _ in range(pct):
            if i >= 100: break
            cells.append(sq(28+(i % 25)*22, 84+(i//25)*22, 17, colors[li % len(colors)], 0.02*i, rx=3))
            i += 1
    body = ["".join(cells)]
    x = 28
    for li, (name, pct) in enumerate(data["languages"]):
        body.append(sq(x, 196, 12, colors[li % len(colors)], 1.8+li*0.15))
        body.append(txt(x+18, 207, f"{name} {pct}%", t, 14, delay=1.9+li*0.15))
        x += 34 + len(name)*8.5 + 52
    return card(900, 232, t, "$ languages --100-squares", "".join(body))

def streak(t):
    days = data["days"]
    rng = random.Random(USER)
    if not days:  # decorative pattern until the Action supplies real counts
        days = [rng.choice([0,0,1,2,3,5,8]) for _ in range(53*7)]
    body, weeks = [], (len(days)+6)//7
    for i, c in enumerate(days[-53*7:]):
        lvl = 0 if c == 0 else 1 if c <= 2 else 2 if c <= 5 else 3 if c <= 9 else 4
        body.append(sq(28+(i//7)*15.4, 84+(i % 7)*15.4, 12, t["squares"][lvl], 0.008*(i//7)+0.01*(i % 7)))
    label = (f"{data['contributions']} contributions in the last year • longest streak {data['streak']} days"
             if data["contributions"] is not None else "contribution squares — refreshed daily by GitHub Actions")
    body.append(txt(28, 214, label, t, 14, t["muted"], mono=True, delay=1.4))
    return card(900, 238, t, "$ contributions --year", "".join(body))

def projects(t):
    items = [("vocavault","Learn English vocabulary through videos"),
             ("thebes-icpc","Official Thebes ICPC community site"),
             ("qutoof-academy","Quran & skills academy landing page"),
             ("codeforces-counter","CF group stats → CSV extension")]
    body = []
    for i, (name, desc) in enumerate(items):
        x, y = 28+(i % 2)*436, 84+(i//2)*96
        body.append(f"<g opacity='0'><rect x='{x}' y='{y}' width='420' height='82' rx='10' fill='{t['card']}' stroke='{t['border']}'/>"
                    + "".join(sq(x+16+j*16, y+16, 11, t["squares"][1+(j+i) % 4], 0) for j in range(4))
                    + txt(x+16, y+50, name, t, 17, t["accent"], "700", mono=True)
                    + txt(x+16, y+70, desc, t, 13.5, t["muted"])
                    + f"<animate attributeName='opacity' values='0;1' dur='0.5s' begin='{0.2+i*0.25:.2f}s' fill='freeze'/></g>")
    return card(900, 292, t, "$ projects --featured", "".join(body))

def links(t):
    items = ["ahmedmagdy.me", "github.com/ahmedmagdyoff", "linkedin.com/in/ahmedmagdyoff"]
    body, x = [], 28
    for i, name in enumerate(items):
        w = 44 + len(name)*8.6
        body.append(f"<g opacity='0'><rect x='{x}' y='84' width='{w:.0f}' height='42' rx='21' fill='{t['card']}' stroke='{t['accent']}'/>"
                    + sq(x+16, 99, 12, t["squares"][4], 0, rx=6)
                    + txt(x+36, 111, name, t, 14.5, weight="600", mono=True)
                    + f"<animate attributeName='opacity' values='0;1' dur='0.4s' begin='{0.2+i*0.2:.2f}s' fill='freeze'/></g>")
        x += w + 16
    return card(900, 152, t, "$ links", "".join(body))

def footer(t):
    body = [txt(28, 96, "$ git push origin main", t, 16, mono=True, delay=0.2)]
    for i in range(40):
        body.append(sq(28+i*15, 112, 11, t["squares"][4], 0.4+i*0.06))
    body.append(txt(28, 152, "Everything up-to-date ✓  —  thanks for visiting!", t, 15, t["accent"], mono=True, delay=3.0))
    return card(900, 178, t, "$ push", "".join(body))

CARDS = dict(header=header, about=about, stack=stack, stats=stats,
             languages=languages, streak=streak, projects=projects, links=links, footer=footer)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for theme, t in THEMES.items():
        for name, fn in CARDS.items():
            path = os.path.join(OUT, f"{name}-{theme}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(fn(t))
            print("wrote", path)
