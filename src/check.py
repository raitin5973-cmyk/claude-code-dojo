#!/usr/bin/env python3
"""原稿が書き方の決まりに合っているかを調べる。ファイルは書き換えない。

使い方: python3 src/check.py [レッスンID ...]
"""
import re, sys
from build import SRC, Err, build, parse, plain

# デスクトップアプリでは動かない・画面が出ないもの。使うなら、同じ行に「ターミナル」と書いて区別する。
TERMINAL_ONLY = ["Shift+Tab", "/hooks", "/memory", "/plugin", "/sandbox", "/skills", "/tasks", "/resume", "/permissions", "/rewind", "/branch", "/diff", "/export", "claude -p", "claude --"]


def check(lid):
    p = SRC / "lessons" / f"{lid}.txt"
    lesson, qs, tri, figs = build(p)
    head, body = p.read_text("utf-8").split("%% body")[0], p.read_text("utf-8").split("%% body")[1].split("%% quiz")[0]
    turns = len(re.findall(r"^[ST]:", body, re.M))
    warn = []
    if body.count(":::scene") != 1: warn.append("使う場面（:::scene）は 1 つ")
    if ":::steps" not in body: warn.append("1 コマずつの図（:::steps）が 1 つ以上必要")
    if not 8 <= turns <= 20: warn.append(f"会話は 8〜20 回（いま {turns}）")
    if len(qs) != 8: warn.append(f"問題は 8 問（いま {len(qs)}）")
    if len(figs) < 3: warn.append(f"図は 3 つ以上（いま {len(figs)}）")
    for m in re.finditer(r"^T: ?(.*(?:\n(?![ST]:|:::|#).+)*)", body, re.M):
        if len(m[1]) > 260: warn.append(f"先生の発言が長い（{len(m[1])} 文字）: {m[1][:24]}…")
    for q in qs:
        n = [len(plain(c)) for c in q["choices"]]; ok = [n[a] for a in q["answer"]]; ng = [x for i, x in enumerate(n) if i not in q["answer"]]
        if min(ok) > max(ng) * 1.25: warn.append(f"{q['id']}: 正解だけが長い")
    tr = " ".join(s["t"] + " " + s.get("c", "") for s in tri["steps"])
    for w in TERMINAL_ONLY:
        if re.search(rf"(?<![\w./-]){re.escape(w)}(?![\w/-])", plain(tr)) and "ターミナル" not in tr: warn.append(f"練習に、アプリで使えない操作: {w}")
    return f"{lid}: 会話 {turns} / 図 {len(figs)}（うち 1 コマずつ {figs.count('steps')}） / 問題 {len(qs)} / {lesson['chars']} 文字", warn


if __name__ == "__main__":
    bad = 0
    for lid in sys.argv[1:] or sorted(p.stem for p in (SRC / "lessons").glob("*.txt")):
        try: line, warn = check(lid)
        except Err as e: line, warn = f"{lid}: 読めない", [str(e)]
        print(line, *("  - " + w for w in warn), sep="\n"); bad |= bool(warn)
    sys.exit(bad)
