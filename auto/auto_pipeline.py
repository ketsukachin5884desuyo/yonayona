#!/usr/bin/env python3
"""夜な夜な速報 自動記事パイプライン（トークン最小化）。

Muse(エージェント)が読むのは judge_packet.txt（数KB）だけ。
収集後の選定・整形・検証・挿入は全部このスクリプトが行う。

使い方:
  # 1) スレ本文テキスト(pdftotext -raw)から下書きと判定パケットを作る
  python3 auto_pipeline.py draft thread.txt --board avideo2 --dat 1792386283 \
      --title "スレタイ" --cat av --board-name AV女優板 --out work/
  # 2) 外部AI/エージェントの判定JSONを受けて最終化（excerpt等を埋める）
  python3 auto_pipeline.py finalize work/draft.json --verdict work/verdict.json
  # 3) index.htmlへ挿入（検証込み、失敗したら何もしない）
  python3 auto_pipeline.py insert work/article.json --index ../index.html

verdict.json 形式（さくらAI/Gemini/Muse共通・これだけ返せばよい）:
  {"safe": true, "excerpt": "80字程度の紹介文", "drop": [レス番号...],
   "works_query": ["女優名や作品名", ...]}
"""
import argparse, difflib, json, os, re, sys
sys.path.insert(0, os.path.expanduser(
    "~/workspace/goals/new-adult-site-with-m006/hidden_files"))
from parse_thread import parse  # noqa: E402

URL_RE = re.compile(r"https?://|www\.|\.com\b|\.net\b|\.jp\b", re.I)
ALLOWED_URL = re.compile(r"(bbspink\.com|5ch\.|dmm\.co\.jp|fanza)", re.I)
REF = re.compile(r">>(\d{1,4})(?!\d)")
# 本文先頭に混入した元日時+ID（曜日括弧内に空白が入るPDF抽出形式を含む）
HEAD_RE = re.compile(
    r"^(\d{4}/\d{2}/\d{2})\(\s*(.)\)\s*(\d{2}:\d{2}):\d{2}(?:\.\d+)?"
    r"\s*ID:([A-Za-z0-9+/=]+)")
# 主題として出たら即除外する語（安全フィルター第一段。最終判定は外部AI/エージェント）
# 2026-12-23 FC2凍結対応で拡張：ガイドライン禁止カテゴリ
# （準強姦・強制・抵抗・汚物・獣姦・近親相姦・児童ポルノ）に触れ得る語と、
# fc2fix/fc2fix2で実際に除去した関連作品・レスの語を機械的に弾く。
# 本文・スレタイ・紹介文・関連作品タイトルの全てに適用する（insertで最終検証）。
HARD = ["小学生", "中学生", "高校生", "未成年", "児童", "幼女", "ロリコン",
        "ロリ顔", "幼ビジュ", "性処理おもちゃ",
        "レイプ", "強姦", "準強姦", "凌辱", "陵辱", "凌●", "触手",
        "盗撮", "痴漢", "獣姦", "無修正", "海賊版", "売春", "援助交配",
        "公然猥褻", "家畜", "調教", "縄人形", "孕ませ",
        "鬼父", "義姉", "義父", "綾姉", "近親相姦"]
SOFT = ["ロリ", "JK", "JC", "JS", "近親", "母子", "父子", "兄妹", "姉弟",
        "妹", "姉", "抵抗", "強制", "屈服", "ドM", "汚物"]
IMAGES = ["img-neon-city", "img-window-silhouette", "img-silk-rose",
          "img-bedroom-lamp", "img-wine-roses", "img-shoulder", "img-heels",
          "img-bath-steam", "img-hands", "img-candle", "img-mirror-selfie"]
CAT_IMG = {"av": 5, "manga": 0, "fuzoku": 6, "taiken": 2}


def safety_flags(text):
    return {"hard": [w for w in HARD if w in text],
            "soft": [w for w in SOFT if w in text]}


def clean_res(res):
    out = []
    for r in res:
        body = r["body"].strip()
        if r.get("date"):
            dm = re.match(r"(\d{4}/\d{2}/\d{2})\(\s*(.)\)\s*(\d{2}:\d{2})", r["date"])
            if dm:
                r["date"] = f"{dm.group(1)}({dm.group(2)}) {dm.group(3)}"
        hm = HEAD_RE.match(body)
        if hm:
            # 元日時・IDは本文から外してヘッダー用フィールドへ移す
            r.setdefault("date", f"{hm.group(1)}({hm.group(2)}) {hm.group(3)}")
            if not r.get("id"):
                r["id"] = hm.group(4)
            body = body[hm.end():].strip()
        if len(body) < 4:
            continue
        if URL_RE.search(body) and not ALLOWED_URL.search(body):
            continue
        # URLの断片・SNSハンドルだけのレスは落とす
        if re.search(r"[?&]?[a-z]=[A-Za-z0-9_\-]{8,}", body):
            continue
        if re.search(r"@[A-Za-z0-9_]{4,}", body):
            continue
        if safety_flags(body)["hard"]:
            continue
        out.append({**r, "body": body})
    return out


def score(r, ref_count):
    body = r["body"]
    s = ref_count.get(r["num"], 0) * 10
    s += min(len(body), 400) / 40
    if body.endswith(("？", "?")):
        s -= 3
    if "ありがとう" in body or "解決" in body:
        s += 2
    return s


def select(res, target=30):
    ref_count = {}
    for r in res:
        for n in REF.findall(r["body"]):
            ref_count[int(n)] = ref_count.get(int(n), 0) + 1
    by_num = {r["num"]: r for r in res}
    picked = {}
    if 1 in by_num:
        picked[1] = by_num[1]
    # 時間軸を均等に割って各区間の高スコアを拾う（起承転結の代わり）
    body_res = [r for r in res if r["num"] != 1]
    buckets = max(target - 1, 1)
    for i in range(buckets):
        chunk = body_res[i * len(body_res) // buckets:(i + 1) * len(body_res) // buckets]
        if not chunk:
            continue
        # 区間内の次点まで見て、重複で落ちたら補充する
        for cand in sorted(chunk, key=lambda r: score(r, ref_count), reverse=True):
            if any(difflib.SequenceMatcher(None, cand["body"][:120], p["body"][:120]).ratio() > 0.75
                   for p in picked.values()):
                continue
            picked[cand["num"]] = cand
            break
    # アンカー先が無いレスは落とす（>>N の相手が記事内に無いもの）
    changed = True
    while changed:
        changed = False
        for n in list(picked):
            if n == 1:
                continue
            refs = [int(x) for x in REF.findall(picked[n]["body"])]
            if refs and not any(x in picked for x in refs):
                del picked[n]
                changed = True
    ordered = [picked[n] for n in sorted(picked)]
    # 〆は質問で終わらない
    while len(ordered) > 15 and ordered[-1]["body"].rstrip().endswith(("？", "?")):
        ordered.pop()
    return ordered, ref_count


def preprocess(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        line = re.sub(r"\(\s+([月火水木金土日])\)", r"(\1)", line)
        # 日付+ID行を parse_thread が読める形に正規化（小数秒を落とす）
        line = re.sub(r"^(\d{4}/\d{2}/\d{2}\(.\)\s?\d{2}:\d{2}:\d{2})\.\d+\s+ID:(\S+)$",
                      lambda m: m.group(1).replace(") ", ")") + " ID:" + m.group(2), line)
        # -raw抽出では日付だけの行になる: "2026/11/07(土) 21:19:53.76"
        line = re.sub(r"^(\d{4}/\d{2}/\d{2}\(.\)\s?\d{2}:\d{2}:\d{2})\.\d+$",
                      lambda m: m.group(1).replace(") ", ")"), line)
        out.append(line)
    return "\n".join(out)


def cmd_draft(a):
    text = preprocess(open(a.txt, encoding="utf-8").read())
    res = clean_res(parse(text))
    if len(res) < 40:
        print(json.dumps({"ok": False, "reason": f"有効レス不足 {len(res)}"}))
        return 1
    title_flags = safety_flags(a.title)
    if title_flags["hard"]:
        # スレタイ自体が禁止語を含む候補は判定に回さず即除外（トークン節約）
        print(json.dumps({"ok": False, "reason": f"スレタイ安全語 {title_flags['hard']}"},
                         ensure_ascii=False))
        return 1
    ordered, ref_count = select(res)
    if len(ordered) < 15:
        print(json.dumps({"ok": False, "reason": f"選定不足 {len(ordered)}"}))
        return 1
    os.makedirs(a.out, exist_ok=True)
    draft = {"board": a.board, "dat": a.dat, "title": a.title, "cat": a.cat,
             "board_name": a.board_name, "total_res": len(res),
             "topic": {"n": ordered[0]["num"], "body": ordered[0]["body"],
                       **({"date": ordered[0]["date"]} if ordered[0].get("date") else {}),
                       **({"id": ordered[0]["id"]} if ordered[0].get("id") else {})},
             "comments": [{"n": r["num"], "body": r["body"],
                           **({"date": r["date"]} if r.get("date") else {}),
                           **({"id": r["id"]} if r.get("id") else {})}
                          for r in ordered[1:]]}
    json.dump(draft, open(os.path.join(a.out, "draft.json"), "w"),
              ensure_ascii=False, indent=1)
    # 判定パケット：外部AI/エージェントが読むのはこれだけ（本文は頭120字）
    lines = [f"スレタイ: {a.title}", f"板: {a.board_name} カテゴリ: {a.cat}",
             f"タイトル安全フラグ: {title_flags}",
             "判定して verdict.json を返してください:",
             '{"safe": bool, "excerpt": "紹介文80字", "drop": [落とすレス番号],'
             ' "works_query": ["DMMで探す女優名/作品名 最大3"]}',
             "safe=false の条件: 未成年・非合意・海賊版が主題、FC2禁止カテゴリ"
             "（準強姦・強制・抵抗・汚物・獣姦・近親相姦・児童ポルノ）に触れる、"
             "または紹介文が書けないほど薄い。works_queryの作品タイトルに"
             "近親・強制・児童示唆の語が入りそうなら、その候補は出さない。",
             "", "選定レス（番号: 頭120字）:"]
    for r in ordered:
        lines.append(f"{r['num']}: {r['body'][:120]}")
    packet = "\n".join(lines)
    open(os.path.join(a.out, "judge_packet.txt"), "w").write(packet)
    print(json.dumps({"ok": True, "picked": len(ordered),
                      "packet_chars": len(packet),
                      "title_flags": title_flags}, ensure_ascii=False))
    return 0


def cmd_finalize(a):
    draft = json.load(open(a.draft))
    verdict = json.load(open(a.verdict))
    if not verdict.get("safe"):
        print(json.dumps({"ok": False, "reason": "判定で不安全"}))
        return 1
    drop = set(verdict.get("drop", []))
    draft["comments"] = [c for c in draft["comments"] if c["n"] not in drop]
    if draft["topic"]["n"] in drop and draft["comments"]:
        # お題が落とされたら先頭コメントをお題に繰り上げる
        draft["topic"] = draft["comments"].pop(0)
    if len(draft["comments"]) < 14:
        print(json.dumps({"ok": False, "reason": "落としすぎ"}))
        return 1
    excerpt = verdict.get("excerpt", "")[:160]
    if safety_flags(excerpt)["hard"]:
        print(json.dumps({"ok": False, "reason": "紹介文に安全語"}, ensure_ascii=False))
        return 1
    draft["excerpt"] = excerpt
    draft["works_query"] = verdict.get("works_query", [])[:3]
    out = os.path.join(os.path.dirname(a.draft), "article.json")
    json.dump(draft, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"ok": True, "comments": len(draft["comments"]),
                      "works_query": draft["works_query"]}, ensure_ascii=False))
    return 0


def js_str(s):
    return json.dumps(s, ensure_ascii=False)


def render(article, new_id, date_str, works):
    img = IMAGES[(CAT_IMG.get(article["cat"], 0) + new_id) % len(IMAGES)]
    lines = ["{",
             f'id: {new_id}, cat: {js_str(article["cat"])}, img: "assets/{img}.jpg",',
             f'title: {js_str(article["title"])},',
             f'excerpt: {js_str(article["excerpt"])},',
             f'date: {js_str(date_str)}, views: 0, board: {js_str(article["board_name"])}, '
             f'thread: {js_str(article["title"])},',
             f'source: "https://mercury.bbspink.com/test/read.cgi/'
             f'{article["board"]}/{article["dat"]}/",']
    if works:
        lines.append('worksTitle: "関連作品",')
        lines.append("works: [")
        for w in works[:3]:
            lines.append("{ title: %s, price: %s, img: %s, url: %s }," % (
                js_str(w["title"]), js_str(w["price"]),
                js_str(w["img"]), js_str(w["url"])))
        lines.append("],")
    t = article["topic"]
    t_extra = "".join(f', {k}: {js_str(t[k])}' for k in ("date", "id") if t.get(k))
    lines.append(f'topic: {{ n: {t["n"]}{t_extra}, body: {js_str(t["body"])} }},')
    lines.append("comments: [")
    for c in article["comments"]:
        id_part = "".join(f', {k}: {js_str(c[k])}' for k in ("date", "id") if c.get(k))
        lines.append(f'{{ n: {c["n"]}{id_part}, body: {js_str(c["body"])} }},')
    lines.append("],")
    lines.append("},")
    return "\n".join(lines) + "\n"


def cmd_insert(a):
    article = json.load(open(a.article))
    works = json.load(open(a.works)) if a.works else []
    html = open(a.index, encoding="utf-8").read()
    ids = [int(x) for x in re.findall(r"^id: (\d+),", html, re.M)]
    if article["dat"] in html:
        print(json.dumps({"ok": False, "reason": "dat重複"}))
        return 1
    # 検証：URL残り・安全語・件数。本文だけでなくスレタイ・紹介文・
    # 関連作品タイトルも検査する（2026-12-23 FC2凍結の主因候補が関連作品のため）。
    # 関連作品が弾かれたら、その作品を外して再実行すること（無理に貼らない）。
    for label, text in [("スレタイ", article["title"]),
                        ("紹介文", article.get("excerpt", ""))]:
        hit = safety_flags(text)["hard"]
        if hit:
            print(json.dumps({"ok": False, "reason": f"{label}に安全語 {hit}"},
                             ensure_ascii=False))
            return 1
    for w in works[:3]:
        hit = safety_flags(w.get("title", ""))["hard"]
        if hit:
            print(json.dumps({"ok": False,
                              "reason": f"関連作品タイトルに安全語 {hit}: {w.get('title','')}"},
                             ensure_ascii=False))
            return 1
    bodies = [article["topic"]["body"]] + [c["body"] for c in article["comments"]]
    for b in bodies:
        if URL_RE.search(b) and not ALLOWED_URL.search(b):
            print(json.dumps({"ok": False, "reason": "URL残り"}))
            return 1
        if safety_flags(b)["hard"]:
            print(json.dumps({"ok": False, "reason": "安全語混入"}))
            return 1
    if not (15 <= len(bodies) <= 31):
        print(json.dumps({"ok": False, "reason": f"件数 {len(bodies)}"}))
        return 1
    new_id = max(ids) + 1
    # ARTICLES配列の閉じ ]; は2つ目（1つ目は別配列）。id: 最大 の記事の後ろにある ]; を使う
    marker = html.rfind("\n];")
    if marker < 0:
        print(json.dumps({"ok": False, "reason": "挿入位置なし"}))
        return 1
    block = render(article, new_id, a.date, works)
    # 直前の記事がカンマなしで終わっていたら補う
    prev = html[:marker].rstrip()
    sep = ",\n" if prev.endswith("}") else ""
    new_html = prev + sep + block + html[marker + 1:]
    if new_html.count("var ARTICLES") != 1:
        print(json.dumps({"ok": False, "reason": "構造異常"}))
        return 1
    open(a.index, "w", encoding="utf-8").write(new_html)
    print(json.dumps({"ok": True, "new_id": new_id,
                      "articles": len(ids) + 1}, ensure_ascii=False))
    return 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draft")
    d.add_argument("txt"); d.add_argument("--board", required=True)
    d.add_argument("--dat", required=True); d.add_argument("--title", required=True)
    d.add_argument("--cat", required=True); d.add_argument("--board-name", required=True)
    d.add_argument("--out", required=True); d.set_defaults(fn=cmd_draft)
    f = sub.add_parser("finalize")
    f.add_argument("draft"); f.add_argument("--verdict", required=True)
    f.set_defaults(fn=cmd_finalize)
    i = sub.add_parser("insert")
    i.add_argument("article"); i.add_argument("--index", required=True)
    i.add_argument("--date", required=True); i.add_argument("--works")
    i.set_defaults(fn=cmd_insert)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
