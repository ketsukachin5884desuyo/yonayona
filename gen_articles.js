// index.html の ARTICLES から記事ごとの静的ページ article/{id}.html と sitemap.xml を生成する。
// 記事追加・更新のたびに実行し、生成物をデプロイする。
const fs = require("fs");
const vm = require("vm");
const html = fs.readFileSync("index.html", "utf8");

const style = html.match(/<style>([\s\S]*?)<\/style>/)[1];
const script = html.match(/<script>([\s\S]*?)<\/script>/g).pop().replace(/<\/?script>/g, "");
const dataStart = script.indexOf("var CATEGORIES");
const dataEnd = script.indexOf("var NEW_IDS");
const ctx = {};
vm.createContext(ctx);
vm.runInContext(script.slice(dataStart, dataEnd) + "\nthis.ARTICLES=ARTICLES; this.CATEGORIES=CATEGORIES; this.TAGS=TAGS;", ctx);
const ARTICLES = ctx.ARTICLES, CATEGORIES = ctx.CATEGORIES, TAGS = ctx.TAGS;
const catLabel = id => (CATEGORIES.find(c => c.id === id) || {}).label || id;

// 広告まわりのJS（バナーローテーション＋ネオン）を index.html からそのまま抜く
const adJs = script.slice(script.indexOf("/* ---------- 広告バナーのフェード切り替え"), script.indexOf("/* ---------- 初期描画"));
const bannerHtml = html.match(/<div class="ad-rotator">[\s\S]*?<\/div><\/div>/)[0].replace(/<\/div>$/, "");

const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
const resBody = t => esc(t).replace(/&gt;&gt;(\d+)/g, '<span class="anchor">&gt;&gt;$1</span>');
const BASE = "https://yonayona.x.fc2.com";

function worksHtml(a) {
  if (!a.works || !a.works.length) return "";
  return '<section class="works"><h2>' + esc(a.worksTitle || "関連作品") + ' <span class="pr-tag">PR</span></h2><div class="works-grid">' +
    a.works.map(w => '<a class="work-card" href="' + esc(w.url) + '" target="_blank" rel="sponsored noopener">' +
      (w.img ? '<img src="' + esc(w.img) + '" alt="" loading="lazy" />' : "") +
      '<span class="work-title">' + esc(w.title) + '</span><span class="work-price">' + esc(w.price) + "</span></a>").join("") +
    "</div></section>";
}

const inArticleAdHtml = '<div class="ad-banner ad-inarticle"><div class="ad-label">PR</div><div class="ad-rotator ad-rotator-inarticle">' +
  '<div class="ad-slide" data-expires="2027-01-22T09:59:00+09:00"><a href="https://al.fanza.co.jp/?lurl=https%3A%2F%2Fvideo%2Edmm%2Eco%2Ejp%2Ffeature%2Fhalf%2F&amp;af_id=erokatsucom-005&amp;ch=banner&amp;ch_id=2248_640_100" target="_blank" rel="sponsored noopener"><img src="/assets/banner-2248-640x100.gif" alt="年末年始50%OFFキャンペーン" width="640" height="100" loading="lazy" /></a></div>' +
  '<div class="ad-slide" data-expires="2027-01-04T11:59:00+09:00"><a href="https://al.fanza.co.jp/?lurl=https%3A%2F%2Fwww%2Edmm%2Eco%2Ejp%2Fdc%2Fdoujin%2F-%2Flist%2F%3D%2Farticle%3Dcampaign%2Fid%3D399507%2F&amp;af_id=erokatsucom-005&amp;ch=banner&amp;ch_id=2253_640_100" target="_blank" rel="sponsored noopener"><img src="/assets/banner-2253-640x100.jpg" alt="FANZA冬の同人祭 ゲーム300円キャンペーン第3弾" width="640" height="100" loading="lazy" /></a></div>' +
  "</div></div>";

function page(a, idx) {
  const url = BASE + "/article/" + a.id + ".html";
  const resTotal = a.comments.filter(c => !c.h).length;
  let resSeen = 0;
  const resHtml = a.comments.map((c, i) => {
    if (c.h) return '<div class="res-block-h">' + esc(c.h) + "</div>";
    resSeen++;
    const head = '<span class="res-num">' + (c.n || (i + 1)) + '</span><span class="res-name">' +
      (c.id ? "名無しさん" : (c.op ? "名無しさん＠スレ主" : "名無しさん＠夜の住人")) + "</span>" +
      (c.id ? '<span class="op-tag">ID: ' + esc(c.id) + "</span>" : (c.op ? '<span class="op-tag">スレ主</span>' : "")) +
      "<span>" + esc(c.date || a.date) + "</span>";
    const adAfter = (resSeen === 8 && resTotal > 8) || (resSeen === 16 && resTotal >= 20) ? inArticleAdHtml : "";
    return '<div class="res' + (c.op ? " op" : "") + '"><div class="res-head">' + head + '</div><div class="res-body">' + resBody(c.body) + "</div></div>" + adAfter;
  }).join("\n");
  const tags = (TAGS[a.id] || []).map(t => '<span class="tag-chip">#' + esc(t) + "</span>").join("");
  const prev = ARTICLES[idx - 1], next = ARTICLES[idx + 1];
  const rel = ARTICLES.filter(x => x.cat === a.cat && x.id !== a.id)
    .concat(ARTICLES.filter(x => x.cat !== a.cat && x.id !== a.id)).slice(0, 3);
  const img = a.img.startsWith("/") ? a.img : "/" + a.img;
  return `<!doctype html>
<html lang="ja">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <meta name="color-scheme" content="dark" />
    <meta name="google-site-verification" content="IcCvXO_fvWhMuTojBZlahEmau9COxQgmW9nXAkDXWiw" />
    <meta name="description" content="${esc(a.excerpt)}" />
    <link rel="canonical" href="${url}" />
    <meta property="og:title" content="${esc(a.title)}｜夜な夜な速報" />
    <meta property="og:description" content="${esc(a.excerpt)}" />
    <meta property="og:type" content="article" />
    <meta property="og:url" content="${url}" />
    <link rel="icon" href="data:," />
    <title>${esc(a.title)}｜夜な夜な速報</title>
    <link rel="alternate" type="application/rss+xml" title="夜な夜な速報 RSS（全カテゴリ）" href="/rss/index.xml" />
    <style>${style}</style>
  </head>
  <body>
    <div class="notice-bar">アダルトまとめサイト｜<b>18歳未満閲覧禁止</b></div>
    <header class="site-head">
      <div class="site-banner"><img src="/assets/yonayona-banner-final.jpg" alt="夜な夜な速報" /></div>
      <div class="wrap">
        <div class="head-top"><span>${esc(a.date)}</span><span class="age-tag">18歳未満閲覧禁止</span></div>
        <div class="head-main">
          <a class="logo" href="/">
            <span class="logo-name">夜な<span class="neon">夜な</span>速報</span>
            <span class="logo-sub">夜の話題まとめ — AV・風俗・体験談</span>
          </a>
        </div>
      </div>
    </header>
    <main class="wrap">
      <nav class="crumb" aria-label="パンくず"><a href="/">トップ</a><span class="crumb-sep">›</span><span>${esc(catLabel(a.cat))}</span><span class="crumb-sep">›</span><span class="crumb-cur">${esc(a.title)}</span></nav>
      <article class="article" id="articleBox">
        <div class="meta-row"><span class="cat-chip">${esc(catLabel(a.cat))}</span><span>${esc(a.date)}</span></div>
        <h1>${esc(a.title)}</h1>
        ${tags ? '<div class="tag-row">' + tags + "</div>" : ""}
        <div class="article-hero"><img src="${esc(img)}" alt="" /></div>
        <div class="thread-info">出典：5ch（BBSPINK） <b>${esc(a.board || "")}</b>『${esc(a.thread || "")}』${a.source ? '／元スレ：<a href="' + esc(a.source) + '">スレッドを見る</a>' : ""}</div>
        ${a.topic ? '<div class="article-topic"><span class="topic-label">お題</span>' + resBody(a.topic.body) + "</div>" : ""}
        <a class="neon-ad" href="#" target="_blank" rel="noopener sponsored"><span class="neon-pr">PR</span><span class="neon-scroll"><span class="neon-text"></span></span></a>
${resHtml}
        ${worksHtml(a)}
        <div class="ad-banner"><div class="ad-label">PR</div>${bannerHtml}</div>
        <section class="comments"><h2>コメント</h2>
        <p class="c-notice">誹謗中傷・脅迫・個人情報を含むコメントは、運営判断で削除します。自動で非表示になる場合もあります。</p>
        <div class="c-list" id="cList"><p class="c-notice">読み込み中…</p></div>
        <div class="c-form"><input id="cName" type="text" maxlength="20" placeholder="名前（任意・未入力なら名無しさん）" />
        <textarea id="cBody" maxlength="500" placeholder="コメントを書く（500文字以内）"></textarea>
        <button class="c-submit" id="cSubmit" type="button">コメントを投稿</button>
        <p class="c-msg" id="cMsg"></p></div></section>
      </article>
      <nav class="pn-nav">
        ${prev ? '<a class="pn-btn" href="/article/' + prev.id + '.html"><span class="dir">← 前の記事</span><span class="ttl">' + esc(prev.title) + "</span></a>" : "<span></span>"}
        ${next ? '<a class="pn-btn" href="/article/' + next.id + '.html"><span class="dir">次の記事 →</span><span class="ttl">' + esc(next.title) + "</span></a>" : "<span></span>"}
      </nav>
      <section><h2 class="section-title">関連記事</h2><div class="related-grid">
        ${rel.map(r => '<a class="rel-card" href="/article/' + r.id + '.html"><img src="' + esc(r.img.startsWith("/") ? r.img : "/" + r.img) + '" alt="" loading="lazy" /><div>' + esc(r.title) + "</div></a>").join("\n")}
      </div></section>
    </main>
    <footer class="site-foot">
      <div class="wrap foot-inner">
        <div class="foot-name">夜な夜な速報</div>
        <p>夜の話題を集めたアダルト向けまとめサイトです。掲載中の記事はすべて実在の掲示板スレッドをもとにしたもので、元スレへのリンクを明記しています。</p>
        <p>18歳未満の方は閲覧できません。各サービスの利用には、それぞれの利用規約と年齢条件が適用されます。</p>
        <div class="foot-links">
          <a href="/rss/index.xml">RSS（全カテゴリ）</a>
          <a href="/archive/">月別アーカイブ</a>
          <a href="/about.html">サイトについて</a>
          <a href="/privacy.html">プライバシーポリシー</a>
          <a href="/faq.html">FAQ</a>
        </div>
        <p>© 2026 夜な夜な速報</p>
        <div class="loki-ad loki-ad-pc"><script type="text/javascript">var adstir_vars={ver:"4.0",app_id:"MEDIA-e12ff85b",ad_spot:1,center:false};</script><script type="text/javascript" src="https://js.ad-stir.com/js/adstir.js"></script></div>
        <div class="loki-ad loki-ad-sp"><script type="text/javascript">var adstir_vars={ver:"4.0",app_id:"MEDIA-9b38d3a6",ad_spot:1,center:false};</script><script type="text/javascript" src="https://js.ad-stir.com/js/adstir.js"></script></div>
      </div>
    </footer>
    <button type="button" class="to-top" id="toTopBtn" aria-label="トップへ戻る">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5l7 7h-4v7h-6v-7H5z"/></svg><span>TOP</span>
    </button>
    <script>
      var ARTICLE_ID = ${a.id};
      var COMMENTS_API = "https://yonayona-comments.ketsukachin5884.workers.dev";
      function cEsc(s){return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
      function loadComments(){
        fetch(COMMENTS_API + "/api/comments?article=" + ARTICLE_ID).then(function(r){return r.json();}).then(function(j){
          var list = j.comments || [], box = document.getElementById("cList");
          box.innerHTML = list.length ? list.map(function(c){
            var d = new Date(c.created);
            var when = d.getFullYear()+"/"+(d.getMonth()+1)+"/"+d.getDate()+" "+("0"+d.getHours()).slice(-2)+":"+("0"+d.getMinutes()).slice(-2);
            return '<div class="c-item"><div class="c-head"><b>'+cEsc(c.name)+'</b><span>'+when+'</span></div><div class="c-body">'+cEsc(c.body)+'</div></div>';
          }).join("") : '<p class="c-notice">まだコメントはありません。最初のコメントをどうぞ。</p>';
        }).catch(function(){ document.getElementById("cList").innerHTML = '<p class="c-notice">コメントを読み込めませんでした。</p>'; });
      }
      document.getElementById("cSubmit").addEventListener("click", function(){
        var body = document.getElementById("cBody").value.trim(), msg = document.getElementById("cMsg");
        if (!body) { msg.textContent = "コメントを入力してください。"; return; }
        msg.textContent = "送信中…";
        fetch(COMMENTS_API + "/api/comments", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ article: ARTICLE_ID, name: document.getElementById("cName").value.trim(), body: body }) })
          .then(function(r){ return r.json().then(function(j){ return { status: r.status, j: j }; }); })
          .then(function(x){
            if (x.j.error) { msg.textContent = x.j.error; return; }
            msg.textContent = x.j.hidden ? "投稿しましたが、内容に問題があるため自動で非表示になりました。" : "投稿しました。";
            document.getElementById("cBody").value = ""; loadComments();
          }).catch(function(){ msg.textContent = "送信に失敗しました。"; });
      });
      loadComments();
      var toTopBtn = document.getElementById("toTopBtn");
      window.addEventListener("scroll", function(){
        var t = document.querySelector(".article-topic");
        var th = t ? t.getBoundingClientRect().bottom + window.scrollY - 80 : 500;
        toTopBtn.classList.toggle("show", window.scrollY > th);
      }, { passive: true });
      toTopBtn.addEventListener("click", function(){ window.scrollTo({ top: 0, behavior: "smooth" }); });
    </script>
    <script>${adJs}</script>
  </body>
</html>
`;
}

fs.mkdirSync("article", { recursive: true });
ARTICLES.forEach((a, i) => fs.writeFileSync("article/" + a.id + ".html", page(a, i)));

const urls = ["/", "/about.html", "/privacy.html", "/faq.html", "/archive/"]
  .concat(ARTICLES.map(a => "/article/" + a.id + ".html"));
const sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  urls.map(u => "  <url><loc>" + BASE + u + "</loc></url>").join("\n") + "\n</urlset>\n";
fs.writeFileSync("sitemap.xml", sitemap);
console.log("generated", ARTICLES.length, "article pages + sitemap", urls.length, "urls");
