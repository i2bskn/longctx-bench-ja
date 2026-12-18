"""Generate blog figures (SVG) from results.jsonl / results_think.jsonl."""
import collections
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

MODELS = ["2b", "4b", "9b", "27b", "35b-a3b"]
LABEL = {"2b": "2B", "4b": "4B", "9b": "9B", "27b": "27B", "35b-a3b": "35B-A3B"}
# Dense sizes: one-hue ordinal ramp (validated --ordinal). MoE: separate hue.
COLOR = {"2b": "#84b9f3", "4b": "#338ced", "9b": "#1b64be", "27b": "#0e3d7e", "35b-a3b": "#f47230"}
LENGTHS = ["2k", "8k", "30k"]
XLAB = {"2k": "2K", "8k": "8K", "30k": "30K"}
INK, INK_SOFT, LINE, PAPER = "#202521", "#575c52", "#b9b2a1", "#fffefb"


def model_key(r):
    return r["model"].split(":")[1].split("-q4")[0]


def accuracy(path, task, docs=None):
    ok, n = collections.Counter(), collections.Counter()
    for line in open(os.path.join(HERE, path)):
        r = json.loads(line)
        if r["task"] != task or (docs is not None and r["doc"] >= docs):
            continue
        k = (model_key(r), r["length"])
        n[k] += 1
        ok[k] += r["correct"]
    return {k: 100 * ok[k] / n[k] for k in n}, n


def spread(values, gap):
    """Nudge label y positions apart (values sorted by target y) keeping order."""
    items = sorted(values, key=lambda t: t[1])
    for i in range(1, len(items)):
        if items[i][1] - items[i - 1][1] < gap:
            items[i] = (items[i][0], items[i - 1][1] + gap)
    # shift back up if we ran off the bottom
    return dict(items)


def line_chart(acc, title, filename, merge=None, dashed=()):
    W, H = 600, 440
    left, right, top, bottom = 64, 160, 64, 70
    pw, ph = W - left - right, H - top - bottom
    xs = {L: left + pw * i / (len(LENGTHS) - 1) for i, L in enumerate(LENGTHS)}

    def y(v):
        return top + ph * (1 - v / 100)

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<rect width="{W}" height="{H}" fill="{PAPER}"/>',
         f'<text x="{left - 44}" y="34" font-size="20" font-weight="700" fill="{INK}">{title}</text>']
    for v in (0, 25, 50, 75, 100):
        s.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{left + pw}" y2="{y(v):.1f}" stroke="{LINE}" '
                 f'stroke-width="1" {"" if v == 0 else "stroke-dasharray=\"2 4\""}/>')
        s.append(f'<text x="{left - 10}" y="{y(v) + 6:.1f}" font-size="17" text-anchor="end" fill="{INK_SOFT}">{v}%</text>')
    for L in LENGTHS:
        s.append(f'<text x="{xs[L]:.1f}" y="{top + ph + 28}" font-size="17" text-anchor="middle" fill="{INK_SOFT}">{XLAB[L]}</text>')
    s.append(f'<text x="{left + pw / 2:.1f}" y="{H - 12}" font-size="17" text-anchor="middle" fill="{INK_SOFT}">入力の長さ（トークン）</text>')

    for m in MODELS:
        pts = " ".join(f"{xs[L]:.1f},{y(acc[(m, L)]):.1f}" for L in LENGTHS)
        dash = ' stroke-dasharray="7 5"' if m in dashed else ""
        s.append(f'<polyline points="{pts}" fill="none" stroke="{COLOR[m]}" stroke-width="2.5" '
                 f'stroke-linejoin="round"{dash}/>')
        for L in LENGTHS:
            s.append(f'<circle cx="{xs[L]:.1f}" cy="{y(acc[(m, L)]):.1f}" r="5" fill="{COLOR[m]}" '
                     f'stroke="{PAPER}" stroke-width="2"/>')

    # Direct labels at the 30K end
    groups = []
    used = set()
    for m in MODELS:
        if m in used:
            continue
        members = [m] + [o for o in (merge or {}).get(m, [])]
        used.update(members)
        groups.append(members)
    targets = [(tuple(g), y(acc[(g[0], "30k")])) for g in groups]
    pos = spread(targets, 22)
    x_end = xs["30k"]
    for g, ty in pos.items():
        v = acc[(g[0], "30k")]
        name = "・".join(LABEL[m] for m in g)
        sw = "".join(f'<rect x="{x_end + 14 + 10 * i}" y="{ty - 6:.1f}" width="8" height="12" rx="2" fill="{COLOR[m]}"/>'
                     for i, m in enumerate(g))
        tx = x_end + 14 + 10 * len(g) + 4
        s.append(sw)
        if len(g) > 1:  # merged label: name and value on two lines
            s.append(f'<text x="{tx}" y="{ty + 6:.1f}" font-size="17" fill="{INK}">{name}'
                     f'<tspan x="{tx}" dy="22" fill="{INK_SOFT}">{v:.0f}%</tspan></text>')
        else:
            s.append(f'<text x="{tx}" y="{ty + 6:.1f}" font-size="17" fill="{INK}">{name} '
                     f'<tspan fill="{INK_SOFT}">{v:.0f}%</tspan></text>')
    s.append("</svg>")
    path = os.path.join(OUT, filename)
    open(path, "w").write("\n".join(s))
    print(path)


para, n1 = accuracy("results/results.jsonl", "paraphrase")
line_chart(para, "言い換えた質問の正答率（各60問）", "figure-1.svg")

think, n2 = accuracy("results/results_think.jsonl", "multihop")
line_chart(think, "組み合わせる質問の正答率（thinkingあり・各15問）", "figure-2.svg",
           merge={"27b": ["35b-a3b"]}, dashed=("35b-a3b",))
