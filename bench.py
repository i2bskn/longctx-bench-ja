"""Long-context benchmark for local Ollama models.

Tasks
  literal    : question repeats the needle's wording
  paraphrase : question asks with different words than the needle
  multihop   : answer needs two facts placed at different depths

Each document holds 3 items (needles or fact chains). Questions are asked one by
one on the same document so the document prefix is reused from Ollama's cache.

Usage: python3 -I bench.py <out.jsonl> <model> [<model> ...]
         [--docs N] [--lengths 2k,8k,30k] [--tasks literal,paraphrase,multihop] [--think]

Re-running with the same output file skips questions already recorded.
"""
import argparse
import json
import os
import random
import time
import unicodedata
import urllib.request

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corpus import DEPTS, PEOPLE, CLIENTS, haystack as base_haystack  # noqa: E402

OLLAMA = "http://localhost:11434/api/chat"
LENGTHS = {"2k": (100, 4096), "8k": (412, 10240), "30k": (1555, 32768)}
DEPTHS = [0.1, 0.5, 0.9]
THINK_BUDGET = 8192  # max generated tokens (thinking + answer) when --think
CHAIN_DEPTHS = [(0.1, 0.5), (0.5, 0.9), (0.1, 0.9)]

# Names that never appear in the haystack
NAMES = ["真壁", "山岸", "久我", "東雲", "朝比奈", "葛西", "南雲", "早乙女", "九条", "宇佐美", "白石", "長谷部",
         "如月", "桐生", "相楽", "氷室", "神崎", "柚木", "鳴海", "皆川", "篠宮", "千早", "御影", "芹沢"]
PLACES = ["第3倉庫", "旧館の資料室", "屋上の機械室", "地下の書庫", "東棟のサーバ室", "第2駐輪場の物置"]
PROJECTS = ["青嵐", "白鷺", "疾風", "黎明", "翡翠", "流星", "蒼穹", "銀河", "紅葉", "雷鳥", "朧月", "霧島"]
KATAKANA = ["ハヤブサ", "カワセミ", "オオルリ", "ミサゴ", "ツグミ", "ヒバリ", "メジロ", "セキレイ", "ウグイス", "コマドリ"]
PARTNERS = ["北斗精工", "南洋化学", "磯辺製作所", "鷹野テック", "桜川印刷", "白浜食品", "豊岡紙器", "森川産機"]
CITIES = ["釧路", "函館", "松江", "高知", "長崎", "金沢", "盛岡", "鳥取", "宮崎", "弘前", "尾道", "別府"]
EVENTS = ["忘年会", "新年会", "納涼会", "歓迎会", "社内ボウリング大会", "創立記念パーティー"]
WEEKDAYS = ["月曜日", "火曜日", "水曜日", "木曜日", "金曜日"]
MOUNTAINS = ["槍ヶ岳", "八ヶ岳", "大山", "石鎚山", "白山", "鳥海山"]


# Sentences shaped like the needles, about other people/places, so needles do not stand out.
DISTRACTOR_PLACES = ["第1倉庫", "第5倉庫", "新館の資料室", "1階の倉庫", "西棟のサーバ室", "第1駐輪場の物置"]
DISTRACTOR_TEMPLATES = [
    "{dept}の新しい内線番号は{code}になった。",
    "{place}の入館暗証番号は{code}に変更された。",
    "{p}さんの内線番号は{code}だ。",
    "{p}さんの席は{fl}階の通路側にある。",
    "{p}さんは{city}の出身である。",
    "{client}の担当は{p}さんが引き継いだ。",
    "{p}さんは最近、パン作りにはまっているらしい。",
    "{p}さんは週末に{city}へ旅行に行ってきたそうだ。",
    "{p}さんは昼休みによく将棋を指している。",
    "{p}さんは先月からギター教室に通い始めた。",
    "{p}さんは休日に映画館をはしごするのが楽しみだという。",
]


def haystack(n_sent, seed):
    rng = random.Random(seed + 7919)
    sents = base_haystack(n_sent, seed=seed)
    for i in range(len(sents)):
        if i % 6 == 3 and not sents[i].startswith("\n"):
            sents[i] = rng.choice(DISTRACTOR_TEMPLATES).format(
                dept=rng.choice(DEPTS), place=rng.choice(DISTRACTOR_PLACES), p=rng.choice(PEOPLE),
                code=str(rng.randint(1000, 9999)), fl=rng.randint(2, 9), city=rng.choice(CITIES),
                client=rng.choice(CLIENTS))
    return sents


def code4(rng):
    return str(rng.randint(1000, 9999))


# ---------- literal: (needle, question, answer) ----------
def literal_items(rng):
    p, pj, pt, ct, ev = rng.choice(PLACES), rng.choice(PROJECTS), rng.choice(PARTNERS), rng.choice(CITIES), rng.choice(EVENTS)
    m, d = rng.randint(1, 12), rng.randint(1, 28)
    c1, c2, kana = code4(rng), code4(rng), rng.choice(KATAKANA)
    pool = [
        (f"{p}の入館暗証番号は{c1}に変更された。", f"{p}の入館暗証番号は何番に変更されましたか？", c1),
        (f"プロジェクト{pj}の社内コードネームは{kana}とする。", f"プロジェクト{pj}の社内コードネームは何ですか？", kana),
        (f"取引先の{pt}との契約更新日は{m}月{d}日である。", f"取引先の{pt}との契約更新日はいつですか？", f"{m}月{d}日"),
        (f"今年の{ev}の開催地は{ct}に決まった。", f"今年の{ev}の開催地はどこに決まりましたか？", ct),
        (f"品質保証部の新しい内線番号は{c2}になった。", "品質保証部の新しい内線番号は何番ですか？", c2),
    ]
    return rng.sample(pool, 3)


# ---------- paraphrase: question avoids the needle's key words ----------
def paraphrase_items(rng):
    names = rng.sample(NAMES, 6)
    wd, mt, ct = rng.choice(WEEKDAYS), rng.choice(MOUNTAINS), rng.choice(CITIES)
    pool = [
        (f"{names[0]}さんは来月から、{wd}だけ自宅から業務にあたる。", f"{wd}に在宅勤務をする予定の社員は誰ですか？", names[0]),
        (f"{names[1]}さんは先週末、{mt}の頂上に立ってきたそうだ。", "週末に山登りをした社員は誰ですか？", names[1]),
        (f"{names[2]}さんの娘さんが、この春ランドセルを背負って通い始めた。", "子どもが小学校に入学した社員は誰ですか？", names[2]),
        (f"{names[3]}さんは学生時代、フルマラソンを3時間台で完走している。", "陸上競技の経験がある社員は誰ですか？", names[3]),
        (f"{names[4]}さんは{ct}の実家に戻り、家業の旅館を継ぐことにしたらしい。", "退職して家業を継ぐ予定の社員は誰ですか？", names[4]),
        (f"{names[5]}さんは毎朝、愛犬の柴犬を連れて近所の川沿いを歩いている。", "ペットを飼っている社員は誰ですか？", names[5]),
    ]
    return rng.sample(pool, 3)


# ---------- multihop: ((fact1, fact2), question, answer); same template x3 so fact1 is required ----------
def multihop_items(rng):
    kind = rng.randrange(3)
    names = rng.sample(NAMES, 3)
    items = []
    if kind == 0:
        pjs = rng.sample(PROJECTS, 3)
        for pj, nm in zip(pjs, names):
            ext = code4(rng)
            items.append(((f"プロジェクト{pj}の責任者は{nm}さんである。", f"{nm}さんの内線番号は{ext}だ。"),
                          f"プロジェクト{pj}の責任者の内線番号は何番ですか？", ext))
    elif kind == 1:
        pts, cts = rng.sample(PARTNERS, 3), rng.sample(CITIES, 3)
        for pt, nm, ct in zip(pts, names, cts):
            items.append(((f"{pt}の担当は{nm}さんが引き継いだ。", f"{nm}さんは{ct}の出身である。"),
                          f"{pt}の現在の担当者の出身地はどこですか？", ct))
    else:
        evs, floors = rng.sample(EVENTS, 3), rng.sample(range(2, 10), 3)
        for ev, nm, fl in zip(evs, names, floors):
            items.append(((f"{ev}の幹事は{nm}さんに決まった。", f"{nm}さんの席は{fl}階の窓際にある。"),
                          f"{ev}の幹事の席は何階にありますか？", f"{fl}階"))
    return items


def build(task, n_sent, seed):
    rng = random.Random(seed)
    sents = haystack(n_sent, seed=seed)
    inserts = []  # (index, order, text)
    qs = []
    if task == "multihop":
        for i, ((f1, f2), q, a) in enumerate(multihop_items(rng)):
            d1, d2 = CHAIN_DEPTHS[i]
            inserts += [(int(n_sent * d1), i, f1), (int(n_sent * d2), i, f2)]
            qs.append({"q": q, "answer": a, "depth": f"{d1}-{d2}"})
    else:
        items = literal_items(rng) if task == "literal" else paraphrase_items(rng)
        for i, (needle, q, a) in enumerate(items):
            inserts.append((int(n_sent * DEPTHS[i]), i, needle))
            qs.append({"q": q, "answer": a, "depth": str(DEPTHS[i])})
    for idx, _, text in sorted(inserts, key=lambda x: (x[0], x[1]), reverse=True):
        sents.insert(idx, text)
    return "".join(sents), qs


def norm(s):
    return unicodedata.normalize("NFKC", s).replace(" ", "").replace("　", "")


def ask(model, doc, question, num_ctx, think=False, num_predict=64):
    prompt = ("以下の文書を読んで、最後の質問に答えてください。答えだけを短く書いてください。\n\n"
              f"<文書>\n{doc}\n</文書>\n\n質問: {question}")
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, "think": think,
            "options": {"num_ctx": num_ctx, "num_predict": num_predict, "seed": 0}}
    if not think:
        # Greedy for the no-thinking runs. Thinking runs keep the model's recommended sampling
        # (temperature 1, top_k 20, top_p 0.95, presence_penalty 1.5): greedy makes thinking loop.
        body["options"]["temperature"] = 0
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=3600) as r:
        res = json.load(r)
    res["_wall"] = time.time() - t0
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("models", nargs="+")
    ap.add_argument("--docs", type=int, default=20)
    ap.add_argument("--lengths", default="2k,8k,30k")
    ap.add_argument("--tasks", default="literal,paraphrase,multihop")
    ap.add_argument("--think", action="store_true", help="enable thinking (adds THINK_BUDGET to num_ctx)")
    args = ap.parse_args()

    done = set()
    if os.path.exists(args.out):
        for line in open(args.out):
            r = json.loads(line)
            done.add((r["model"], r["task"], r["length"], r["doc"], r["qi"]))

    with open(args.out, "a") as f:
        for model in args.models:
            for length in args.lengths.split(","):
                n_sent, num_ctx = LENGTHS[length]
                if args.think:
                    num_ctx += THINK_BUDGET
                for task in args.tasks.split(","):
                    for doc_i in range(args.docs):
                        seed = {"literal": 1000, "paraphrase": 2000, "multihop": 3000}[task] + doc_i
                        doc, qs = build(task, n_sent, seed)
                        for qi, q in enumerate(qs):
                            key = (model, task, length, doc_i, qi)
                            if key in done:
                                continue
                            res = ask(model, doc, q["q"], num_ctx, think=args.think,
                                      num_predict=THINK_BUDGET if args.think else 64)
                            reply = res["message"]["content"].strip()
                            rec = {"model": model, "task": task, "length": length, "doc": doc_i, "qi": qi,
                                   "depth": q["depth"], "question": q["q"], "answer": q["answer"], "reply": reply,
                                   "correct": norm(q["answer"]) in norm(reply),
                                   "prompt_tokens": res.get("prompt_eval_count"), "num_ctx": num_ctx,
                                   "prefill_s": round(res.get("prompt_eval_duration", 0) / 1e9, 2),
                                   "wall_s": round(res["_wall"], 1), "think": args.think,
                                   "eval_tokens": res.get("eval_count"), "done_reason": res.get("done_reason"),
                                   "thinking": res["message"].get("thinking") or ""}
                            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                            f.flush()
                            print(json.dumps(rec, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
