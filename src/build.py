#!/usr/bin/env python3
"""src/lessons/*.txt から、data.json の本文・問題と missions.json の練習を作る。

使い方: python3 src/build.py [レッスンID ...]
書き方は src/README.md を参照。
"""
import html, json, re, sys, time
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
CI = {
    "note": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5z"/><path d="M8 7h7M8 11h5"/>',
}
ICONS = "you claude file hook term web shield clock folder git helper phone memo cloud check book db key".split()
YOMI = json.loads((SRC / "yomi.json").read_text("utf-8"))
YOMI_W1_ONLY = {"Claude", "Claude Code"}


class Err(Exception):
    pass


# ---------------------------------------------------------------- inline
def inline(s):
    out, i = [], 0
    for m in re.finditer(r"``(.+?)``(?!`)|`([^`]+)`|\*\*(.+?)\*\*|\[\[([a-z]\d)\|(.+?)\]\]|\[\[(https://[^|\]]+)\|(.+?)\]\]|<kbd>(.+?)</kbd>|<br>", s):
        out.append(html.escape(s[i:m.start()], quote=True).replace("&#x27;", "&#39;"))
        if m[1] or m[2]: out.append(f"<code>{html.escape(m[1] or m[2])}</code>")
        elif m[3]: out.append(f"<strong>{inline(m[3])}</strong>")
        elif m[4]: out.append(f'<a class="xref" href="#l-{m[4]}">{inline(m[5])}</a>')
        elif m[6]: out.append(f'<a href="{html.escape(m[6])}" target="_blank" rel="noopener">{inline(m[7])}</a>')
        elif m[8]: out.append(f"<kbd>{html.escape(m[8])}</kbd>")
        else: out.append("<br>")
        i = m.end()
    out.append(html.escape(s[i:], quote=True).replace("&#x27;", "&#39;"))
    return "".join(out)


def blocks(lines):
    """段落・箇条書きだけの短い文章。"""
    out, i = [], 0
    lines = [l.strip() for l in lines if l.strip()]
    while i < len(lines):
        m = re.match(r"(- |\d+\. )", lines[i])
        if not m:
            out.append(f"<p>{inline(lines[i])}</p>"); i += 1; continue
        tag, pat = ("ul", r"- ") if m[1] == "- " else ("ol", r"\d+\. ")
        items = []
        while i < len(lines) and re.match(pat, lines[i]):
            items.append(f"<li>{inline(re.sub(pat, '', lines[i], count=1))}</li>"); i += 1
        out.append(f"<{tag}>{''.join(items)}</{tag}>")
    return "".join(out)


def cells(line):
    return [c.strip() for c in re.split(r"\s\|(?:\s|$)", line.strip())]


# ---------------------------------------------------------------- code
def highlight(src, lang):
    if lang in ("json", "js"):
        pat = r'(?P<attr>"(?:[^"\\]|\\.)*"(?=\s*:))|(?P<string>"(?:[^"\\]|\\.)*")|(?P<comment>//[^\n]*)'
    elif lang in ("yaml", "markdown", "md", "bash", "python", "toml"):
        pat = r'(?P<comment>(?m:(?:^|(?<=\s))#[^\n]*))|(?P<attr>(?m:^[ -]*[\w-]+(?=:(?:\s|$))))|(?P<string>"[^"\n]*")'
        if lang in ("bash", "python"): pat = r'(?P<comment>(?m:(?:^|(?<=\s))#[^\n]*))|(?P<string>"[^"\n]*")'
        if lang in ("markdown", "md"): pat = r'(?P<section>(?m:^#+ [^\n]*))|(?P<attr>(?m:^[\w-]+(?=:\s)))'
    else:
        return html.escape(src)
    out, i = [], 0
    for m in re.finditer(pat, src):
        out += [html.escape(src[i:m.start()]), f'<span class="hljs-{m.lastgroup}">{html.escape(m[0])}</span>']
        i = m.end()
    return "".join(out) + html.escape(src[i:])


def code(src, lang):
    label = f'<span class="code-lang">{lang}</span>' if lang else ""
    return f'<div class="code">{label}<button class="copy" type="button" aria-label="コードをコピー">コピー</button><pre><code class="hljs">{highlight(src, lang)}</code></pre></div>'


# ---------------------------------------------------------------- figures
def fig(kind, title, body, cap=""):
    c = f'<p class="fig-cap">{inline(cap)}</p>' if cap else ""
    return f'<figure class="fig fig-{kind}"><figcaption class="fig-title">{inline(title)}</figcaption>{body}{c}</figure>'


def take(lines, key):
    """`key: 値` の行を取り出す。"""
    rest, val = [], ""
    for l in lines:
        if l.startswith(key + ":"): val = l[len(key) + 1:].strip()
        else: rest.append(l)
    return val, rest


def b_flow(title, lines, opt):
    cap, lines = take(lines, "cap"); loop, lines = take(lines, "loop")
    lis = []
    for n, l in enumerate([l for l in lines if l.strip()], 1):
        c = cells(l.strip()[2:]) + [""]
        lis.append(f'<li><span class="flow-n">{n}</span><b>{inline(c[0])}</b>' + (f"<span>{inline(c[1])}</span>" if c[1] else "") + "</li>")
    body = f'<ol class="flow{" flow-row" if "row" in opt else ""}">{"".join(lis)}</ol>'
    if loop: body += f'<p class="flow-loop"><span aria-hidden="true">↻</span> {inline(loop)}</p>'
    return fig("flow", title, body, cap)


def b_compare(title, lines, opt):
    cap, lines = take(lines, "cap")
    out, cur = [], None
    for l in lines:
        if l.startswith("# "):
            cur = [cells(l[2:]) + [""], []]; out.append(cur)
        elif l.strip():
            if not cur: raise Err("compare: 最初に # 見出し が必要")
            cur[1].append(re.sub(r"^- ", "", l.strip()))
    secs = "".join(f"<section><h4>{inline(h[0])}</h4>" + (f'<p class="cmp-sub">{inline(h[1])}</p>' if h[1] else "") +
                   (f"<ul>{''.join(f'<li>{inline(x)}</li>' for x in items)}</ul>" if items else "") + "</section>" for h, items in out)
    return fig("compare", title, f'<div class="cmp">{secs}</div>', cap)


def b_tree(title, lines, opt):
    cap, lines = take(lines, "cap")
    rows = [((len(l) - len(l.lstrip())) // 2, cells(l) + [""]) for l in lines if l.strip()]
    lis = []
    for i, (d, c) in enumerate(rows):
        def more(depth):  # この深さに、まだ続きがあるか
            for r in rows[i + 1:]:
                if r[0] <= depth: return r[0] == depth
            return False
        pre = "".join("│  " if more(k) else "   " for k in range(1, d)) + ("" if d == 0 else "├─ " if more(d) else "└─ ")
        name = c[0]
        lis.append(f'<li style="--d:{d}"><code class="tree-n{" dir" if name.endswith("/") else ""}"><span class="tree-p" aria-hidden="true">{pre}</span>{html.escape(name)}</code>' +
                   (f'<span class="tree-d">{inline(c[1])}</span>' if c[1] else "") + "</li>")
    return fig("tree", title, f'<ul class="tree">{"".join(lis)}</ul>', cap)


def b_stack(title, lines, opt):
    cap, lines = take(lines, "cap"); axis, lines = take(lines, "axis")
    a, z = (cells(axis) + ["弱い"])[:2] if axis else ("強い", "弱い")
    rows = [cells(l.strip()[2:]) + [""] for l in lines if l.strip()]
    lis = "".join(f'<li style="--lv:{(len(rows) - 1 - i) / max(1, len(rows) - 1):.2f}"><b>{inline(c[0])}</b>' + (f"<span>{inline(c[1])}</span>" if c[1] else "") + "</li>" for i, c in enumerate(rows))
    return fig("stack", title, f'<div class="stack"><div class="stack-axis" aria-hidden="true"><span>{a}</span><i></i><span>{z}</span></div><ol class="stack-list">{lis}</ol></div>', cap)


def b_screen(title, lines, opt):
    cap, lines = take(lines, "cap")
    k = lines.index("---") if "---" in lines else len(lines)
    badge = lambda s: re.sub(r"\[(\d)\]", r'<span class="scr-badge">\1</span>', html.escape(s))
    notes = "".join(f'<li><span class="scr-badge">{c[0]}</span><span>{inline(c[1])}</span></li>' for c in (cells(l) for l in lines[k + 1:] if l.strip()))
    t = html.escape(re.sub(r"[`*]", "", title))
    body = f'<div class="scr" role="img" aria-label="{t}"><div class="scr-bar" aria-hidden="true"><i></i><i></i><i></i></div><pre>' + "\n".join(badge(l) for l in lines[:k]) + "</pre></div>"
    return fig("screen", title, body + (f'<ol class="scr-notes">{notes}</ol>' if notes else ""), cap)


TONE = r"!(ok|bad|warn)$"


def b_steps(title, lines, opt):
    """ボタンで 1 コマずつ進む図。中身は JSON で持ち、index.html が描く。"""
    cap, lines = take(lines, "cap")
    actors, frames = [], []
    for l in lines:
        if not l.strip(): continue
        if l.startswith("@"):
            m = re.match(r"@(\w+)(?:\((\w+)\))?\s+([^=]+?)(?:\s*=\s*(.+))?$", l)
            if not m: raise Err("steps: 登場人物の書き方がちがう: " + l)
            icon = m[2] or m[1]
            if icon not in ICONS: raise Err(f"steps: 絵がない: {icon}（{' '.join(ICONS)}）")
            actors.append({"id": m[1], "icon": icon, "name": m[3], **({"s": state(m[4])} if m[4] else {})})
        else:
            c = cells(l)
            if len(c) < 3: raise Err("steps: 「だれ > だれ | ひとこと | 説明」が必要: " + l)
            m = re.match(r"(\w+)\s*(?:>\s*(\w+))?$", c[0])
            ids = [a["id"] for a in actors]
            if not m or m[1] not in ids or (m[2] and m[2] not in ids): raise Err("steps: 登場人物がちがう: " + l)
            fr = {"a": ids.index(m[1]), "b": ids.index(m[2]) if m[2] else ids.index(m[1]), "m": inline(c[1]), "c": inline(c[2])}
            if len(c) > 3 and c[3]:
                fr["s"] = {}
                for x in c[3].split(";"):
                    k, v = x.split("=", 1)
                    if k.strip() not in ids: raise Err("steps: 状態の相手がちがう: " + l)
                    fr["s"][ids.index(k.strip())] = state(v)
            frames.append(fr)
    if not 2 <= len(actors) <= 4: raise Err(f"steps: 登場人物は 2〜4（いま {len(actors)}）")
    if not 3 <= len(frames) <= 8: raise Err(f"steps: コマは 3〜8（いま {len(frames)}）")
    for a in actors:
        if len(a["name"]) > 9: raise Err(f"steps: 名前は 9 文字まで: {a['name']}")
    data = html.escape(json.dumps({"a": actors, "f": frames}, ensure_ascii=False, separators=(",", ":")), quote=True)
    plain = "".join(f"<li>{f['c']}</li>" for f in frames)
    return fig("steps", title, f'<div class="stepper" data-steps="{data}"><ol>{plain}</ol></div>', cap)


def state(v):
    v = v.strip(); m = re.search(TONE, v)
    return [inline(re.sub(TONE, "", v).strip()), m[1] if m else ""]


SCENE = {"アプリ": "phone", "毎日": "clock", "サイト": "web"}


def b_scene(title, lines, opt):
    kind, _, name = title.partition(" ")
    if kind not in SCENE: raise Err(f"scene: 種類は {'・'.join(SCENE)}")
    col = {"before": [], "after": []}
    for l in lines:
        if not l.strip(): continue
        k, _, v = l.partition(":")
        if k not in col: raise Err("scene: before: か after: だけ: " + l)
        col[k].append(f"<li>{inline(v.strip())}</li>")
    return (f'<figure class="scene"><figcaption><span class="scene-k"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#ic-{SCENE[kind]}"/></svg>使う場面</span><b>{inline(name)}</b></figcaption>'
            f'<div class="scene-2"><section class="was"><h4>使う前</h4><ul>{"".join(col["before"])}</ul></section><section class="now"><h4>使うと</h4><ul>{"".join(col["after"])}</ul></section></div></figure>')


def b_read(title, lines, opt):
    """設定を色分けして日本語で読む。ask = Claude への頼み方、code = 折りたたむ全文。"""
    ask, src, lang, rows, mode, cap = [], [], "", [], "rows", ""
    for l in lines:
        m = re.match(r"code (\w+):$", l)
        if m: mode, lang = "code", m[1]; continue
        if l.startswith("ask:") and mode != "code": mode = "ask"; ask.append(l[4:].strip()); continue
        if mode == "code": src.append(l)
        elif mode == "ask": ask.append(l)
        elif l.startswith("cap:"): cap = l[4:].strip()
        elif l.strip(): rows.append(cells(l) + ["", ""])
    trs = "".join(f'<li class="rd-{i % 4 + 1}"><span class="rd-k">{inline(r[0])}</span><code>{html.escape(r[1])}</code><span class="rd-j">{inline(r[2])}</span></li>' for i, r in enumerate(rows))
    out = f'<ol class="rdl">{trs}</ol>' if rows else ""
    askt = "\n".join(ask).strip()
    if askt: out += f'<p class="rd-ask">Claude にこう頼めば書いてくれます</p>{code(askt, "")}'
    if src: out += f'<details class="rd-src"><summary>全文を見る（覚えなくて大丈夫です）</summary>{code(chr(10).join(src).strip(chr(10)), lang)}</details>'
    return fig("read", title, out, cap)


CALL = {"tip": "tip", "warn": "warn", "pro": "pro", "work": "tip work"}
ICON_CALL = json.loads((SRC / "callout-icons.json").read_text("utf-8"))


def b_callout(kind):
    def f(title, lines, opt):
        t = title or ("仕事ではこう使う" if kind == "work" else "")
        return f'<aside class="callout {CALL[kind]}"><p class="callout-title">{ICON_CALL[kind]}<span>{inline(t)}</span></p>{blocks(lines)}</aside>'
    return f


def b_terms(title, lines, opt):
    lis = "".join(f'<li><span class="t-term"><strong>{inline(c[0])}</strong></span><span class="t-def">{inline(c[1])}</span></li>' for c in (cells(l.strip()[2:]) for l in lines if l.strip()))
    return f'<aside class="callout note terms"><p class="callout-title">{ICON_CALL["terms"]}<span>このレッスンの言葉</span></p><ul>{lis}</ul></aside>'


def b_table(title, lines, opt):
    rows = [cells(l) for l in lines if l.strip()]
    if len({len(r) for r in rows}) != 1: raise Err("table: 列の数がそろっていない: " + " / ".join(str(len(r)) for r in rows))
    # data-h は、スマホで 1 行を 1 枚のカードにするときの見出し
    head = [html.escape(plain(inline(c)), quote=True) for c in rows[0]]
    th = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
    tr = "".join("<tr>" + "".join(f'<td data-h="{h}">{inline(c)}</td>' for h, c in zip(head, r)) + "</tr>" for r in rows[1:])
    name = f'<p class="tbl-title">{inline(title)}</p>' if title else ""
    return f'{name}<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def b_code(title, lines, opt):
    return code("\n".join(lines), title.strip())


def b_recap(title, lines, opt):
    return f'<ul class="recap">{"".join(f"<li>{inline(l.strip()[2:])}</li>" for l in lines if l.strip())}</ul>'


BLOCK = {"scene": b_scene, "steps": b_steps, "read": b_read, "flow": b_flow, "compare": b_compare, "tree": b_tree, "stack": b_stack,
         "screen": b_screen, "terms": b_terms, "table": b_table, "code": b_code, "recap": b_recap, **{k: b_callout(k) for k in CALL}}
FIGS = {"scene", "steps", "flow", "compare", "tree", "stack", "screen", "read"}


def turn(who, lines):
    w, n = ("s", "生徒") if who == "S" else ("t", "先生")
    return f'<div class="turn {w}"><svg class="av" viewBox="0 0 48 48" aria-hidden="true"><use href="#av-{w}"/></svg><div class="say"><span class="who">{n}</span><div class="bubble">{blocks(lines)}</div></div></div>'


# ---------------------------------------------------------------- readings
def add_yomi(h, lid):
    """英語の言葉に、レッスンで最初に出たときだけ読みがなを付ける。"""
    terms = sorted((t for t in YOMI if lid == "w1" or t not in YOMI_W1_ONLY), key=len, reverse=True)
    pat = re.compile(r"(?<![A-Za-z0-9_./~@-])(" + "|".join(re.escape(t) for t in terms if re.search("[A-Za-z]", t)) + r")(?![A-Za-z0-9_/-]|\.[a-z])")
    seen, skip, out, prev = set(), 0, [], ""
    parts = re.split(r"(<[^>]+>)", h)
    stack = []
    for i, p in enumerate(parts):
        if p.startswith("<"):
            m = re.match(r"<(/?)([a-z0-9]+)([^>]*)>", p)
            if m and not p.endswith("/>") and m[2] not in ("br",):
                if m[1]:
                    top = stack.pop() if stack else ("", False, "")
                    out.append(p)
                    if top[2] and not any(s[1] for s in stack): out.append(top[2])
                    continue
                cls = m[3]
                no = m[2] in ("pre", "h2", "h3", "h4", "a", "button", "figure", "table")
                stack.append([m[2], no, ""])
            out.append(p); continue
        if not p or any(s[1] for s in stack): out.append(p); continue
        if stack and stack[-1][0] == "code":
            t = html.unescape(p)
            nxt = "".join(parts[i + 1:i + 3])
            if t in terms and t not in seen and not re.match(r"</code>\s*（", nxt):
                seen.add(t); stack[-1][2] = f'<span class="yomi">（{YOMI[t]}）</span>'
            out.append(p); continue
        def rep(m):
            t = m[1]
            if t in seen: return t
            seen.add(t)
            if p[m.end():].lstrip().startswith("（"): return t
            return f'{t}<span class="yomi">（{YOMI[t]}）</span>'
        out.append(pat.sub(rep, p))
    return "".join(out)


# ---------------------------------------------------------------- lesson file
def parse(path):
    lid = path.stem
    head, body, quiz, tri = {}, [], [], []
    sec, goals = "head", []
    for l in path.read_text("utf-8").split("\n"):
        if l.startswith("%% "): sec = l[3:].strip(); continue
        if sec == "head":
            if l.startswith("- "): goals.append(inline(l[2:].strip()))
            elif ":" in l: k, v = l.split(":", 1); head[k.strip()] = v.strip()
        elif sec == "body": body.append(l.rstrip())
        elif sec == "quiz": quiz.append(l.rstrip())
        elif sec == "try": tri.append(l.rstrip())
        else: raise Err("知らない区切り: " + sec)
    return lid, head, goals, body, quiz, tri


def body_html(lid, lines):
    out, toc, figs, i, n = [], [], [], 0, 0
    start = re.compile(r"(S:|T:|## |### |:::\w)")
    while i < len(lines):
        l = lines[i]
        if not l.strip(): i += 1; continue
        if l.startswith("## "):
            n += 1; t = l[3:].strip(); hid = f"{lid}-s{n}"
            toc.append({"id": hid, "text": re.sub(r"[`*]", "", t)})
            cls = ' class="recap-h"' if t == "まとめ" else ""
            out.append(f'<h2 id="{hid}"{cls}><span class="h2n" aria-hidden="true">{n}</span>{inline(t)}</h2>'); i += 1
        elif l.startswith("### "):
            out.append(f"<h3>{inline(l[4:].strip())}</h3>"); i += 1
        elif l.startswith(":::"):
            m = re.match(r":::(\w+)(?:\[(\w+)\])?\s*(.*)$", l)
            if not m or m[1] not in BLOCK: raise Err("知らない部品: " + l)
            j = i + 1
            while j < len(lines) and lines[j] != ":::": j += 1
            if j == len(lines): raise Err("::: で閉じていない: " + l)
            out.append(BLOCK[m[1]](m[3].strip(), lines[i + 1:j], m[2] or ""))
            if m[1] in FIGS: figs.append(m[1])
            i = j + 1
        elif l[:2] in ("S:", "T:"):
            j = i + 1; buf = [l[2:].strip()]
            while j < len(lines) and not start.match(lines[j]): buf.append(lines[j]); j += 1
            out.append(turn(l[0], buf)); i = j
        else: raise Err("どの部品にも入っていない行: " + l)
    return "\n".join(out), toc, figs


def parse_quiz(lid, lines):
    qs, q = [], None
    for l in lines:
        if not l.strip(): continue
        m = re.match(r"Q ([a-z]\d-\d+)(?: (multi))?$", l)
        if m:
            if m[1].split("-")[0] != lid: raise Err("問題の番号がちがう: " + l)
            q = {"id": m[1], "lesson": lid, "q": "", "choices": [], "answer": [], "multi": bool(m[2]), "explain": ""}; qs.append(q)
        elif q is None: raise Err("Q の行が先に必要: " + l)
        elif l[:2] in ("- ", "* "):
            if l[0] == "*": q["answer"].append(len(q["choices"]))
            q["choices"].append(inline(l[2:].strip()))
        elif l.startswith("! "): q["explain"] += f"<p>{inline(l[2:].strip())}</p>"
        else: q["q"] += ("<br>" if q["q"] else "") + inline(l.strip())
    for q in qs:
        if not (q["q"] and q["explain"] and 3 <= len(q["choices"]) <= 6): raise Err(f"{q['id']}: 問題文・選択肢・解説のどれかが足りない")
        if (len(q["answer"]) > 1) != q["multi"] or not q["answer"]: raise Err(f"{q['id']}: 正解の数と multi が合わない")
        if len(set(q["choices"])) != len(q["choices"]): raise Err(f"{q['id']}: 同じ選択肢がある")
    if len({q["id"] for q in qs}) != len(qs): raise Err("問題の番号が重なっている")
    return qs


def parse_try(lines):
    t = {"steps": []}
    for l in lines:
        if not l.strip(): continue
        m = re.match(r"step (claude|term|hand|eye): (.+)$", l)
        k = re.match(r"(min|get|see|solo|ans|ask): (.+)$", l)
        if m: t["steps"].append({"w": m[1], "t": inline(m[2])})
        elif l.startswith(">"):
            s = t["steps"][-1]; s["c"] = (s["c"] + "\n" if "c" in s else "") + l[1:].removeprefix(" ")
        elif k: t[k[1]] = int(k[2]) if k[1] == "min" else inline(k[2])
        else: raise Err("try: 読めない行: " + l)
    miss = [k for k in ("min", "get", "steps", "see", "solo", "ans", "ask") if not t.get(k)]
    if miss: raise Err("try: 足りない: " + " ".join(miss))
    return {k: t[k] for k in ("min", "get", "steps", "see", "solo", "ans", "ask")}


def plain(h):
    h = re.sub(r"<svg.*?</svg>|<span class=\"(?:yomi|who|h2n|code-lang)\"[^>]*>.*?</span>|<button.*?</button>", "", h, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def build(path):
    lid, head, goals, body, quiz, tri = parse(path)
    h, toc, figs = body_html(lid, body)
    qs = parse_quiz(lid, quiz)
    h = add_yomi(h, lid) + f'\n<div class="quiz-mount" data-quiz="{",".join(q["id"] for q in qs)}"></div>\n'
    text = plain(h)
    if "recap" not in h: raise Err("まとめ（:::recap）がない")
    lesson = {"id": lid, "belt": lid[0], "ready": True, "title": head["title"], "minutes": max(4, round(len(text) / 330)), "summary": head["summary"], "goals": goals,
              "html": h, "toc": toc, "labs": [], "figures": len(figs), "quizIds": [q["id"] for q in qs], "text": text, "chars": len(text)}
    return lesson, qs, parse_try(tri), figs


def main():
    only = sys.argv[1:]
    D = json.loads((ROOT / "data.json").read_text("utf-8"))
    M = json.loads((ROOT / "missions.json").read_text("utf-8"))
    bad = 0
    for lid in D["order"]:
        p = SRC / "lessons" / f"{lid}.txt"
        if (only and lid not in only) or not p.exists(): continue
        try: lesson, qs, tri, _ = build(p)
        except Err as e: print(f"{lid}: {e}"); bad = 1; continue
        D["lessons"][lid] = lesson
        for k in [k for k, q in D["quizzes"].items() if q["lesson"] == lid]: del D["quizzes"][k]
        D["quizzes"].update({q["id"]: q for q in qs}); M["tries"][lid] = tri
    if bad: sys.exit(1)
    order = {l: i for i, l in enumerate(D["order"])}
    D["quizzes"] = dict(sorted(D["quizzes"].items(), key=lambda x: (order[x[1]["lesson"]], int(x[0].split("-")[1]))))
    D["builtAt"] = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    (ROOT / "data.json").write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")), "utf-8")
    (ROOT / "missions.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), "utf-8")
    print("ok", len(D["quizzes"]), "問")


if __name__ == "__main__":
    main()
