#!/usr/bin/env python3
"""Generate article JS files for yonayona articles 29-36 (article 32 is vacant)."""
import re
import os

WORK = "/home/hatch/workspace/yonayona-work"
SELDIR = os.path.join(WORK, "articles_29-36")

def parse_thread(dat):
    txt = open(os.path.join(SELDIR, dat + ".clean.txt"), encoding="utf-8", errors="replace").read()
    parts = re.split(r"(?m)^(\d{4}) (.+)$", txt)
    d = {}
    for i in range(1, len(parts) - 1, 3):
        d[int(parts[i])] = parts[i + 2].rstrip("\n")
    return d

THREADS = {
    "1721577451": parse_thread("1721577451"),
    "1794839122": parse_thread("1794839122"),
    "1792782623": parse_thread("1792782623"),
    "1795367969": parse_thread("1795367969"),
    "1736077333": parse_thread("1736077333"),
    "1788273171": parse_thread("1788273171"),
    "1795847148": parse_thread("1795847148"),
}

NEW_SEG_START = re.compile(
    r"^(>>\d|https?://|ttps?://|www\.|※|■|○|・|【|前スレ|開催|出演者|会場|以下|"
    r"[０-９0-9]+[．、.]|１|２|３|４|５)"
)
# Endings that clearly continue to the next line (mid-phrase).
CONT_END = ("、", "なら", "たら", "れば", "ても", "て", "で", "の", "に", "を", "は", "が", "へ", "と", "も")
# Endings that normally finish a sentence (used for the long-line wrap check).
SENT_FINAL_RE = re.compile(
    r"(?:[。！？]|ね|よ|な|わ|ぞ|ぜ|さ|か|だ|だろう|でしょう|です|ます|た|ない|いる|ある|する|くる|いく|やん|やろ|ねん|けど|から|ので|のに|だろ|ください|お願いします|ほしい|欲しい|たい|わ|な|ぞ|ぜ|さ|か|だ|です|ます|た|ない|いる|ある|する|くる|いく|やん|やろ|ねん|けど|から|ので|のに|だろ|だろう|でしょう|ください|お願いします|ほしい|欲しい|たい)$"
)
URL_RE = re.compile(
    r"(https?://[A-Za-z0-9/?#\[\]@!$&'()*+,;=%._~-]+"
    r"|ttps?://[A-Za-z0-9/?#\[\]@!$&'()*+,;=%._~-]+"
    r"|www\.[A-Za-z0-9/?#\[\]@!$&'()*+,;=%._~-]+)"
)

def _is_url(cur):
    return bool(re.search(r"(https?://|ttps?://|www\.)", cur))

def _is_url_cont(s):
    if s.startswith(("http", "ttps", "www")):
        return False
    if NEW_SEG_START.match(s):
        return False
    if not re.match(r"^[0-9A-Za-z/._~%\-]", s):
        return False
    return ("/" in s) or ("." in s)

_EXT_TAIL = {".jp": "g", ".pn": "g", ".jpe": "g", ".gi": "f", ".mp": "4", ".htm": "l", ".web": "p"}

def _continues(cur, s):
    if _is_url(cur):
        for ext, ch in _EXT_TAIL.items():
            if cur.endswith(ext) and s.startswith(ch):
                return True
    if cur == "h" and s.startswith("ttps"):
        return True
    if cur.endswith("h") and s.startswith("ttps://"):
        return True
    if cur.endswith("ttps:") and s.startswith("//"):
        return True
    if _is_url(cur) and _is_url_cont(s):
        return True
    if _is_url(cur) and (cur.endswith(("?", "&", "=", "/")) or ("=" in s)):
        return True
    if cur.endswith(CONT_END):
        return True
    return False

def format_body(raw):
    lines = raw.split("\n")
    body_lines = []
    for ln in lines:
        if re.match(r"^\d{4}/\d{2}/\d{2}", ln):
            continue
        body_lines.append(ln.rstrip())
    while body_lines and not body_lines[0].strip():
        body_lines.pop(0)
    while body_lines and not body_lines[-1].strip():
        body_lines.pop()
    # Phase 1: join lines into segments (preserve PDF breaks, join clear continuations).
    segs = []
    cur = ""
    for ln in body_lines:
        s = ln.strip()
        if not s:
            if cur:
                segs.append(cur)
                cur = ""
            continue
        if not cur:
            cur = s
            continue
        if NEW_SEG_START.match(s):
            segs.append(cur)
            cur = s
        elif s.startswith(("でも", "だから", "それで", "そして", "しかし", "だけど", "ところで",
                           "ちなみに", "まあ", "いや", "あの", "この", "その", "かく", "もし",
                           "たとえば", "例えば", "実は", "本当は", "実際", "結局", "要するに",
                           "つまり", "すなわち", "なぜなら")):
            segs.append(cur)
            cur = s
        elif _continues(cur, s):
            cur += s
        else:
            segs.append(cur)
            cur = s
    if cur:
        segs.append(cur)
    # Phase 2: split segments at sentence ends, anchors, URLs.
    out = []
    for seg in segs:
        parts = re.split(r"(?<=[。！？])", seg)
        merged = []
        for p in parts:
            if p and re.fullmatch(r"[。！？]+", p) and merged:
                merged[-1] += p
            elif p:
                merged.append(p)
        for p in merged:
            for tok in re.split(r"(>>\d+)", p):
                if not tok:
                    continue
                for u in URL_RE.split(tok):
                    u = u.strip()
                    if u:
                        out.append(u)
    # Phase 3: join mid-word breaks (a segment ending mid-phrase followed by
    # a hiragana/katakana continuation) and lone bullets to the next segment.
    sent_start = ("でも", "だから", "それで", "そして", "しかし", "だけど", "ところで",
                  "ちなみに", "まあ", "いや", "あの", "この", "その", "かく", "もし",
                  "たとえば", "例えば", "実は", "本当は", "実際", "結局", "要するに",
                  "つまり", "すなわち", "なぜなら", "だって", "そう", "そんな", "こんな",
                  "あんな", "どんな", "どれ", "どの", "なに", "なんで", "どうして",
                  "いつ", "どこ", "だれ")
    sent_final = re.compile(
        r"(?:[。！？]|ね|よ|な|わ|ぞ|ぜ|さ|だ|だろう|でしょう|です|ます|た|ない|いる|ある|する|くる|いく|やん|やろ|ねん|けど|から|ので|のに|だろ|ください|お願いします|ほしい|欲しい|たい|w|ｗ|…|〜|」|』|）)$"
    )
    joined = []
    for seg in out:
        if not joined:
            joined.append(seg)
            continue
        prev = joined[-1]
        if prev in ("※", "■", "○", "・"):
            joined[-1] = prev + seg
            continue
        if seg.startswith(("ろしく", "みたいに", "みたいな")):
            joined[-1] = prev + seg
            continue
        if seg.startswith("うな") and prev.endswith("よ"):
            joined[-1] = prev + seg
            continue
        if seg.startswith(("ります", "ます", "かとしたら", "よね", "ね。")):
            joined[-1] = prev + seg
            continue
        if seg.startswith("い") and prev.endswith("くださ"):
            joined[-1] = prev + seg
            continue
        if seg.startswith("故") and prev.endswith("何"):
            joined[-1] = prev + seg
            continue
        if seg.startswith("り") and prev.endswith(("きた", "した", "なった", "った")):
            joined[-1] = prev + seg
            continue
        if seg.startswith("葉") and prev.endswith("言"):
            joined[-1] = prev + seg
            continue
        if sent_final.search(prev):
            joined.append(seg)
            continue
        if NEW_SEG_START.match(seg):
            joined.append(seg)
            continue
        if seg.startswith(sent_start):
            joined.append(seg)
            continue
        if re.match(r"^[ぁ-んァ-ン]", seg):
            joined[-1] = prev + seg
            continue
        joined.append(seg)
    return "\n".join(joined)

def js_escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")

def comment_js(n, body, op=None, cid=None):
    b = js_escape(body)
    if op:
        return '{ op: true, n: %d, id: "%s", body: "%s" }' % (n, cid, b)
    return '{ n: %d, body: "%s" }' % (n, b)

def article_js(a):
    th = THREADS[a["dat"]]
    topic_body = format_body(th[a["topic_n"]])
    lines = []
    lines.append("{")
    first = 'id: %d, cat: "%s", img: "%s",' % (a["id"], a["cat"], a["img"])
    if a.get("pickup"):
        first += " pickup: true,"
    lines.append(first)
    lines.append('title: "%s",' % js_escape(a["title"]))
    lines.append('excerpt: "%s",' % js_escape(a["excerpt"]))
    lines.append('date: "%s", views: 0, board: "%s", thread: "%s",' % (a["date"], a["board"], js_escape(a["thread"])))
    lines.append('source: "%s",' % a["source"])
    lines.append('topic: { n: %d, body: "%s" },' % (a["topic_n"], js_escape(topic_body)))
    lines.append("comments: [")
    for c in a["comments"]:
        n = c["n"]
        body = format_body(th[n])
        lines.append(comment_js(n, body, op=c.get("op"), cid=c.get("id")) + ",")
    if lines[-1].endswith(","):
        lines[-1] = lines[-1][:-1]
    lines.append("],")
    lines.append("},")
    return "\n".join(lines)

ARTICLES = [
    {
        "id": 29, "cat": "av", "img": "assets/img-mirror-selfie.jpg",
        "title": "miru",
        "excerpt": "AV女優miruのスレ。主演ドラマの話題から、VR作品の感想、新作のレビューまで、ファンの声が集まった。",
        "date": "2026/12/03 15:30", "board": "AV女優板", "thread": "miru",
        "source": "https://mercury.bbspink.com/test/read.cgi/avideo2/1721577451/",
        "dat": "1721577451", "topic_n": 1,
        "comments": [{"n": n} for n in
                     [2, 16, 27, 25, 21, 24, 10, 39, 320, 336, 348, 127, 356, 384, 367,
                      296, 304, 103, 104, 121, 289, 216, 334, 335, 226, 395, 775]],
        "shime": "775「miruちゃんって本物のSEXモンスターやん。ある意味カッコええな。」／395「薄い根拠で人を犯罪者呼ばわりすることは犯罪だとは思わないのか」／335「坂道ちゃん愛に逝くよ〜！」",
    },
    {
        "id": 30, "cat": "av", "img": "assets/img-hands.jpg",
        "title": "【動画専用】これ誰と聞けば教えてくれるスレ594",
        "excerpt": "動画の女優は誰？と聞けば教えてくれるスレ。次々に貼られる動画に、住人たちが女優名で答えていく。",
        "date": "2026/12/03 15:35", "board": "AV総合板", "thread": "【動画専用】これ誰と聞けば教えてくれるスレ594",
        "source": "https://mercury.bbspink.com/test/read.cgi/avideo/1794839122/",
        "dat": "1794839122", "topic_n": 1,
        "comments": [{"n": n} for n in
                     [3, 9, 22, 31, 55, 105, 166, 215, 173, 176, 180, 181, 249,
                      44, 45, 89, 90, 135, 136, 182, 188, 224, 226, 228, 271, 272]],
        "shime": "181「コレはいいオカズになるわ」／136「宍戸里帆の作品名」／90「神村美沙の作品名」",
    },
    {
        "id": 31, "cat": "av", "img": "assets/img-bedroom-lamp.jpg",
        "title": "【VRAV】バーチャルリアリティAV作品 12",
        "excerpt": "バーチャルリアリティAV作品のスレ。覆いかぶさり視点への不満、整形論争、新作VRのレビューまで、VR好きの本音が集まった。",
        "date": "2026/12/03 15:40", "board": "AV総合板", "thread": "【VRAV】バーチャルリアリティAV作品 12",
        "source": "https://mercury.bbspink.com/test/read.cgi/avideo/1792782623/",
        "dat": "1792782623", "topic_n": 1,
        "comments": [{"n": n} for n in
                     [3, 7, 21, 24, 28, 29, 337, 338, 253, 423, 538, 42, 68, 126, 141, 151,
                      222, 369, 412, 465, 505, 507, 195, 211, 281, 283, 36, 380, 169, 296]],
        "shime": "296「セトカンごめん、君よりスター性あるかもしれん！！」／222「この調子でどんどんVR出してくれ」／380「サンプルムービー公開しないのが多いけど」",
    },
    {
        "id": 33, "cat": "taiken", "img": "assets/img-silk-rose.jpg",
        "title": "人妻熟女と雑談266人目",
        "excerpt": "人妻・熟女との雑談スレ。綾子さんと正樹さんのやり取り、弥生さんの話、ソープで働くあやみさんの身の上話まで、夜の雑談が続いた。",
        "date": "2026/12/03 15:45", "board": "エロ会話・スレH板", "thread": "人妻熟女と雑談266人目",
        "source": "https://mercury.bbspink.com/test/read.cgi/sureh/1795367969/",
        "dat": "1795367969", "topic_n": 1,
        "comments": [{"n": n} for n in
                     [3, 4, 5, 7, 8, 13, 14, 17, 23, 42, 70, 73, 98, 111, 112, 125, 126, 127,
                      154, 155, 157, 158, 159, 160, 161, 162, 163, 165, 166, 168]],
        "shime": "168「名無しさんもいるのでまだここでいいですよ」／166「休みの日はデートしてます エッチも💦」／165「その常連さんのこと 実をいうと好きです」",
    },
    {
        "id": 34, "cat": "taiken", "img": "assets/img-heels.jpg",
        "title": "嫁とコスプレセックス13発目",
        "excerpt": "嫁とコスプレセックスする夫たちのスレ。メイド、ナース、CA、ヨガウェア……職業系からアニメまで、着せたい衣装の話で盛り上がった。",
        "date": "2026/12/03 15:50", "board": "夫婦生活板", "thread": "嫁とコスプレセックス13発目",
        "source": "https://mercury.bbspink.com/test/read.cgi/couple/1736077333/",
        "dat": "1736077333", "topic_n": 1,
        "comments": [{"n": n} for n in
                     [5, 98, 42, 263, 399, 555, 698, 59, 111, 116, 398, 165, 57, 144, 146,
                      183, 204, 251, 252, 326, 327, 328, 329, 655, 90, 448]],
        "shime": "448「ここは平和だね～」／655「これらを今年40の嫁に着せるってのがね。年齢とか関係ないよね。早く届け。」／252「お前が女装コスプレするのはどうだ」",
    },
    {
        "id": 35, "cat": "manga", "img": "assets/img-neon-city.jpg",
        "title": "新作エロアニメ情報スレ 第139巻",
        "excerpt": "新作エロアニメの情報スレ。生成AIアニメ、ふたなり論争、メガネ論争まで、住人の好みがぶつかり合った。",
        "date": "2026/12/03 15:55", "board": "エロアニメ等板", "thread": "新作エロアニメ情報スレ 第139巻",
        "source": "https://mercury.bbspink.com/test/read.cgi/eroanime/1788273171/",
        "dat": "1788273171", "topic_n": 1,
        "comments": [{"n": n} for n in
                     [14, 19, 71, 76, 43, 48, 50, 44, 51, 170, 176, 178, 179, 204, 240, 102,
                      242, 248, 255, 57, 306]],
        "shime": "306「おっさんにNTRは萎える」／57「排他的すぎてびっくりした 自分好みじゃなければ否定かいな」／204「どこから魔乳で、どこから奇乳なんだ定期」",
    },
    {
        "id": 36, "cat": "fuzoku", "img": "assets/img-bath-steam.jpg", "pickup": True,
        "title": "ソープ板・雑談スレッド Part40",
        "excerpt": "ソープ板の雑談スレ。店外オキニの話で盛り上がり、自慢か作り話かでひと悶着。初心者の質問からベテランの知恵まで集まった。",
        "date": "2026/12/03 16:00", "board": "ソープ板", "thread": "ソープ板・雑談スレッド Part40",
        "source": "https://phoebe.bbspink.com/test/read.cgi/soap/1795847148/",
        "dat": "1795847148", "topic_n": 2,
        "comments": [{"n": n} for n in
                     [3, 7, 17, 19, 22, 33, 38, 34, 39, 57, 65, 67, 69, 70, 73, 77, 93,
                      113, 116, 121, 135, 142, 164, 170, 185, 193, 212]],
        "shime": "212「自慢でもいいじゃん それも雑談でしょ 叩くのも自由だけど」／185「上手いこと転がされてる 一旦第2オキニ挟んでリセットしてくる」／193「少なくともメアドはこれからも風俗専門を使おうとそのとき自らの心に誓ったw」",
    },
]

OP36 = {57, 65, 69, 73, 93}
for a in ARTICLES:
    if a["id"] == 36:
        for c in a["comments"]:
            if c["n"] in OP36:
                c["op"] = True
                c["id"] = "xwkx0XHB"

def write_draft(path, header, arts):
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n")
        for a in arts:
            f.write(article_js(a) + "\n")
            f.write("// 〆候補（記事%d）：%s\n" % (a["id"], a["shime"]))

write_draft(os.path.join(WORK, "articles_29-32.js"), "// 記事29〜31 下書き（記事32は欠番）",
            [a for a in ARTICLES if a["id"] in (29, 30, 31)])
write_draft(os.path.join(WORK, "articles_33-36.js"), "// 記事33〜36 下書き",
            [a for a in ARTICLES if a["id"] in (33, 34, 35, 36)])

with open(os.path.join(SELDIR, "index_insert.txt"), "w", encoding="utf-8") as f:
    for a in ARTICLES:
        f.write(article_js(a) + "\n\n")

for a in ARTICLES:
    print("article %d: %d comments" % (a["id"], len(a["comments"])))
print("wrote articles_29-32.js, articles_33-36.js, index_insert.txt")
