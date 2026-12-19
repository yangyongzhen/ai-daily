#!/usr/bin/env python3
"""把 data/*.json 渲染为纯静态站点（首页、往期、每日页、关于页、RSS、Sitemap）。"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape as xml_escape
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PUBLIC_DIR = ROOT / "public"
ASSETS_DIR = ROOT / "assets"
CONFIG_PATH = ROOT / "config" / "sources.json"
BLOG_DIR = ROOT / "content" / "blog"
TZ = ZoneInfo(os.environ.get("TZ", "Asia/Shanghai"))
WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def site_url() -> str:
    value = (os.environ.get("SITE_URL") or "").strip() or "https://yourname.github.io/ai-daily/"
    return value.rstrip("/") + "/"


def e(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def safe_url(url: object) -> str:
    value = "" if url is None else str(url).strip()
    try:
        parsed = urlparse(value)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return value
    except ValueError:
        pass
    return "#"


def parse_iso(value: object) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def date_parts(date_str: str) -> dict:
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return {
        "year": dt.strftime("%Y"),
        "month": dt.strftime("%m"),
        "day": dt.strftime("%d"),
        "monthday": dt.strftime("%m.%d"),
        "weekday": WEEKDAYS[dt.weekday()],
        "cn": f"{dt.year} 年 {dt.month} 月 {dt.day} 日",
    }


def relative_time(published_at: object, generated_at: object) -> str:
    published = parse_iso(published_at)
    base = parse_iso(generated_at)
    if not published or not base:
        return ""
    hours = max(0.0, (base - published).total_seconds() / 3600.0)
    if hours < 1:
        return "刚刚"
    if hours < 24:
        return f"{int(hours)} 小时前"
    return f"{int(hours // 24)} 天前"


def reading_minutes(digest: dict) -> int:
    chars = 0
    for item in digest.get("items", []):
        chars += len(item.get("title", "")) + len(item.get("summary", "")) + len(item.get("why", ""))
    return max(2, (chars + 549) // 550)


def load_digests() -> list[dict]:
    digests: list[dict] = []
    if not DATA_DIR.exists():
        return digests
    for path in sorted(DATA_DIR.glob("*.json")):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", path.name):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 跳过无法解析的数据文件 {path.name}: {exc}", flush=True)
            continue
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("date", ""))):
            continue
        digests.append(data)
    digests.sort(key=lambda item: item.get("date", ""), reverse=True)
    return digests


def head_html(
    *,
    title: str,
    desc: str,
    prefix: str,
    canonical_path: str,
    og_type: str = "website",
    jsonld: dict | None = None,
) -> str:
    canonical = site_url() + canonical_path.lstrip("/")
    parts = [
        "<!doctype html>",
        '<html lang="zh-CN">',
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f"  <title>{e(title)}</title>",
        f'  <meta name="description" content="{e(desc)}">',
        '  <meta name="theme-color" content="#f4f1e8" media="(prefers-color-scheme: light)">',
        '  <meta name="theme-color" content="#111512" media="(prefers-color-scheme: dark)">',
        f'  <meta property="og:type" content="{e(og_type)}">',
        f'  <meta property="og:title" content="{e(title)}">',
        f'  <meta property="og:description" content="{e(desc)}">',
        f'  <meta property="og:url" content="{e(canonical)}">',
        '  <meta property="og:site_name" content="AI 日刊">',
        '  <meta name="twitter:card" content="summary">',
        f'  <link rel="canonical" href="{e(canonical)}">',
        f'  <link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg">',
        f'  <link rel="alternate" type="application/rss+xml" title="AI 日刊 RSS" href="{prefix}feed.xml">',
        f'  <link rel="stylesheet" href="{prefix}assets/style.css">',
        f'  <script src="{prefix}assets/app.js" defer></script>',
    ]
    if jsonld:
        payload = json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")
        parts.append(f'  <script type="application/ld+json">{payload}</script>')
    parts.extend(["</head>", ""])
    return "\n".join(parts)


def header_html(prefix: str, active: str) -> str:
    def nav_link(key: str, href: str, label: str) -> str:
        cls = ' class="is-active"' if key == active else ""
        return f'<a href="{prefix}{href}"{cls}>{label}</a>'

    return f"""<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{prefix}index.html" aria-label="AI 日刊首页">
      <span class="brand-mark" aria-hidden="true">AI</span>
      <span class="brand-name">AI 日刊<small>DAILY AI DIGEST</small></span>
    </a>
    <nav class="site-nav" aria-label="主导航">
      {nav_link("home", "index.html", "首页")}
      {nav_link("archive", "archive/index.html", "往期")}
      {nav_link("blog", "blog/index.html", "文章")}
      {nav_link("about", "about.html", "关于")}
    </nav>
    <a class="rss-link" href="{prefix}feed.xml">RSS <span aria-hidden="true">↗</span></a>
  </div>
</header>"""


def footer_html(prefix: str) -> str:
    return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-brand">
      <span class="brand-mark small" aria-hidden="true">AI</span>
      <div>
        <strong>AI 日刊</strong>
        <p>每天 5 分钟，读懂 AI、开源与科技圈的新变化。</p>
      </div>
    </div>
    <div class="footer-meta">
      <p>内容来自公开 RSS / API / 论文接口，版权归原作者所有，原文链接均已保留。</p>
      <p>AI 与自动规则可能存在疏漏或误判，请以原始来源为准。</p>
      <div class="footer-links">
        <a href="{prefix}index.html">首页</a>
        <a href="{prefix}archive/index.html">往期</a>
        <a href="{prefix}blog/index.html">文章</a>
        <a href="{prefix}about.html">关于</a>
        <a href="{prefix}feed.xml">RSS</a>
      </div>
    </div>
  </div>
</footer>"""


def hero_html(digest: dict, is_home: bool) -> str:
    parts = date_parts(digest["date"])
    stats = digest.get("stats") or {}
    is_ai = stats.get("mode") == "ai"
    mode_badge = (
        '<span class="mode-badge is-ai">AI 编辑</span>'
        if is_ai
        else '<span class="mode-badge">规则筛选</span>'
    )
    if is_home:
        kicker = f'<span class="pulse" aria-hidden="true"></span>每日自动更新 · {parts["cn"]} {parts["weekday"]}'
        title = "今天，AI 与科技圈<br>发生了什么？"
    else:
        kicker = f"往期日报 · {parts['cn']} {parts['weekday']}"
        title = f"{parts['month']} 月 {parts['day']} 日，<br>AI 与科技圈发生了什么？"
    keywords = digest.get("keywords") or []
    keyword_html = "".join(f'<span class="keyword">#{e(word)}</span>' for word in keywords[:5])
    return f"""<section class="hero">
  <div class="hero-date" aria-hidden="true">
    <span class="hero-year">{parts["year"]}</span>
    <span class="hero-day">{parts["monthday"]}</span>
    <span class="hero-weekday">{parts["weekday"]}</span>
  </div>
  <div class="hero-copy">
    <div class="kicker">{kicker}</div>
    <h1>{title}</h1>
    <p class="hero-intro">{e(digest.get("intro", ""))}</p>
    <div class="keyword-row" aria-label="今日关键词">{keyword_html}</div>
    <div class="hero-meta">
      <span><strong>{len(digest.get("items", []))}</strong> 条精选</span>
      <span><strong>{e(stats.get("sources_ok", "-"))}</strong> 个信息源</span>
      <span>约 {reading_minutes(digest)} 分钟</span>
      {mode_badge}
    </div>
  </div>
</section>"""


def editor_note_html(digest: dict) -> str:
    note = (digest.get("editor_note") or "").strip()
    if not note:
        return ""
    return (
        '<aside class="editor-note">'
        '<span class="editor-note-label">编辑手记</span>'
        f"<p>{e(note)}</p>"
        "</aside>"
    )


def tags_html(item: dict, limit: int = 3) -> str:
    category = item.get("category") or "动态"
    tags = [str(tag) for tag in (item.get("tags") or []) if tag and str(tag) != category]
    return "".join(f'<span class="story-tag">{e(tag)}</span>' for tag in tags[:limit])


def meta_time_html(item: dict, digest: dict) -> str:
    bits = [e(item.get("source", ""))]
    when = relative_time(item.get("published_at"), digest.get("generated_at"))
    if when:
        bits.append(e(when))
    return '<span class="source-line">' + " · ".join(bits) + "</span>"


def featured_html(item: dict, digest: dict) -> str:
    url = safe_url(item.get("url"))
    why = (item.get("why") or "").strip()
    why_html = (
        '<div class="why-box">'
        '<span class="why-label">为什么值得看</span>'
        f"<p>{e(why)}</p>"
        "</div>"
        if why
        else ""
    )
    return f"""<article class="featured story-card" id="story-1" data-story-cat="{e(item.get("category", "动态"))}">
  <div class="story-top">
    <span class="story-num">01</span>
    <span class="cat-tag">{e(item.get("category", "动态"))}</span>
    {tags_html(item)}
  </div>
  <h2 class="featured-title"><a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(item.get("title", ""))}</a></h2>
  <p class="featured-summary">{e(item.get("summary", ""))}</p>
  {why_html}
  <div class="story-footer">
    {meta_time_html(item, digest)}
    <a class="read-link" href="{e(url)}" target="_blank" rel="noopener noreferrer">阅读原文 <span aria-hidden="true">↗</span></a>
  </div>
</article>"""


def story_item_html(item: dict, index: int, digest: dict) -> str:
    url = safe_url(item.get("url"))
    why = (item.get("why") or "").strip()
    why_html = (
        f'<p class="why-line"><span>为什么值得看</span>{e(why)}</p>' if why else ""
    )
    return f"""<article class="story-item" id="story-{index}" data-story-cat="{e(item.get("category", "动态"))}">
  <div class="story-index" aria-hidden="true">{index:02d}</div>
  <div class="story-main">
    <div class="story-meta">
      <span class="cat-tag">{e(item.get("category", "动态"))}</span>
      {tags_html(item)}
      {meta_time_html(item, digest)}
    </div>
    <h3><a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(item.get("title", ""))}</a></h3>
    <p class="story-summary">{e(item.get("summary", ""))}</p>
    {why_html}
    <div class="story-footer">
      <a class="read-link" href="{e(url)}" target="_blank" rel="noopener noreferrer">阅读原文 <span aria-hidden="true">↗</span></a>
    </div>
  </div>
</article>"""


def stories_html(digest: dict) -> str:
    items = digest.get("items") or []
    if not items:
        return '<p class="empty">本期暂无内容。</p>'
    categories: list[str] = []
    for item in items:
        category = item.get("category") or "动态"
        if category not in categories:
            categories.append(category)
    filter_buttons = '<button class="filter-chip is-active" type="button" data-filter="全部" aria-pressed="true">全部</button>' + "".join(
        f'<button class="filter-chip" type="button" data-filter="{e(category)}" aria-pressed="false">{e(category)}</button>'
        for category in categories
    )
    featured = featured_html(items[0], digest)
    rest = "".join(
        story_item_html(item, index + 2, digest) for index, item in enumerate(items[1:])
    )
    rest_html = f'<div class="story-list">{rest}</div>' if rest else ""
    return f"""<div class="section-head">
  <div>
    <span class="kicker">CURATED FOR YOU</span>
    <h2>今日精选</h2>
  </div>
  <div class="filters" role="group" aria-label="按分类筛选">
    {filter_buttons}
    <span class="filter-count" id="filter-count">共 {len(items)} 条</span>
  </div>
</div>
{featured}
{rest_html}"""


def mode_note_html(digest: dict) -> str:
    stats = digest.get("stats") or {}
    if stats.get("mode") == "ai":
        return (
            '<p class="mode-note">本期由 AI 编辑整理标题、摘要与推荐语，'
            "原文来源与链接均已保留。AI 可能出错，请以原文为准。</p>"
        )
    return (
        '<p class="mode-note">本期为规则筛选模式：标题与摘要来自公开信息源。'
        "配置 LLM_API_KEY 后，将自动生成中文标题、摘要与编辑推荐。</p>"
    )


def sidebar_html(digest: dict, prefix: str) -> str:
    items = digest.get("items") or []
    toc = "".join(
        f'<li><a href="#story-{index + 1}">'
        f'<span class="toc-num">{index + 1:02d}</span>'
        f'<span class="toc-title">{e(item.get("title", ""))}</span>'
        "</a></li>"
        for index, item in enumerate(items)
    )
    keywords = "".join(
        f'<span class="keyword small">#{e(word)}</span>'
        for word in (digest.get("keywords") or [])[:5]
    )
    return f"""<aside class="sidebar" aria-label="本期速览与订阅">
  <section class="side-card">
    <div class="side-head">
      <h2>本期速览</h2>
      <span>{len(items)} 条</span>
    </div>
    <ol class="toc">{toc}</ol>
  </section>
  <section class="side-card">
    <div class="kicker">KEYWORDS</div>
    <h2>今日关键词</h2>
    <div class="keyword-row">{keywords}</div>
  </section>
  <section class="side-card side-dark">
    <div class="kicker">HOW IT WORKS</div>
    <h2>AI 如何编辑这份日报？</h2>
    <p>采集公开信息源 → 规则去重与热度排序 → AI 筛选并改写中文摘要 → 生成静态页面与 RSS。</p>
    <a class="text-link light" href="{prefix}about.html">了解编辑原则与来源 →</a>
  </section>
  <section class="side-card">
    <h2>订阅与分享</h2>
    <p class="side-desc">通过任意 RSS 阅读器订阅每日更新，或把本期分享给朋友。</p>
    <div class="side-actions">
      <a class="btn btn-primary" href="{prefix}feed.xml">RSS 订阅</a>
      <button class="btn btn-ghost" type="button" data-copy-link>分享本期</button>
    </div>
    <a class="text-link archive-link" href="{prefix}archive/index.html">查看全部往期 →</a>
  </section>
</aside>"""


def issue_nav_html(digests: list[dict], index: int, prefix: str) -> str:
    previous = digests[index + 1] if index + 1 < len(digests) else None
    next_issue = digests[index - 1] if index > 0 else None
    older = (
        f'<a href="{prefix}posts/{e(previous["date"])}.html">← 上一期</a>'
        if previous
        else "<span>已是最早一期</span>"
    )
    newer = (
        f'<a href="{prefix}posts/{e(next_issue["date"])}.html">下一期 →</a>'
        if next_issue
        else "<span>已是最新一期</span>"
    )
    return (
        '<nav class="issue-nav" aria-label="往期切换">'
        f"{older}"
        f'<a href="{prefix}archive/index.html">全部往期</a>'
        f"{newer}"
        "</nav>"
    )


def render_home(digests: list[dict]) -> str:
    latest = digests[0]
    prefix = ""
    title = f"AI 日刊 · {latest['date']}｜今日 AI 与科技精选"
    desc = str(latest.get("intro") or "每天自动整理 AI、开源与科技领域值得关注的公开信息。")[:150]
    jsonld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "AI 日刊",
        "url": site_url(),
        "description": "每天自动整理 AI、开源与科技领域值得关注的公开信息。",
        "inLanguage": "zh-CN",
    }
    head = head_html(
        title=title,
        desc=desc,
        prefix=prefix,
        canonical_path="index.html",
        jsonld=jsonld,
    )
    return f"""{head}<body>
{header_html(prefix, "home")}
<main class="wrap" id="main">
{hero_html(latest, True)}
{editor_note_html(latest)}
<div class="content-grid">
  <div class="main-col">
    {stories_html(latest)}
    {mode_note_html(latest)}
    {issue_nav_html(digests, 0, prefix)}
  </div>
  {sidebar_html(latest, prefix)}
</div>
</main>
{footer_html(prefix)}
</body>
</html>
"""


def render_day_page(digest: dict, digests: list[dict]) -> str:
    date_str = digest["date"]
    prefix = "../"
    index = next((i for i, item in enumerate(digests) if item["date"] == date_str), 0)
    title = f"{date_str} · 今日 AI 与科技精选｜AI 日刊"
    desc = str(digest.get("intro") or "")[:150]
    base = site_url()
    jsonld = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": f"{date_str} AI 与科技精选",
        "url": f"{base}posts/{date_str}.html",
        "numberOfItems": len(digest.get("items") or []),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": pos,
                "url": safe_url(item.get("url")),
                "name": str(item.get("title") or ""),
            }
            for pos, item in enumerate((digest.get("items") or [])[:10], start=1)
        ],
    }
    head = head_html(
        title=title,
        desc=desc,
        prefix=prefix,
        canonical_path=f"posts/{date_str}.html",
        og_type="article",
        jsonld=jsonld,
    )
    return f"""{head}<body>
{header_html(prefix, "archive")}
<main class="wrap" id="main">
{hero_html(digest, False)}
{editor_note_html(digest)}
<div class="content-grid">
  <div class="main-col">
    {stories_html(digest)}
    {mode_note_html(digest)}
    {issue_nav_html(digests, index, prefix)}
  </div>
  {sidebar_html(digest, prefix)}
</div>
</main>
{footer_html(prefix)}
</body>
</html>
"""


def render_archive(digests: list[dict]) -> str:
    prefix = "../"
    head = head_html(
        title="往期日报｜AI 日刊",
        desc="AI 日刊全部往期内容，每天整理 AI、开源与科技领域值得关注的公开信息。",
        prefix=prefix,
        canonical_path="archive/index.html",
    )
    cards: list[str] = []
    for digest in digests:
        parts = date_parts(digest["date"])
        items = digest.get("items") or []
        stats = digest.get("stats") or {}
        mode_text = "AI 编辑" if stats.get("mode") == "ai" else "规则筛选"
        date_str = e(digest["date"])
        titles = "".join(
            f'<li><a href="../posts/{date_str}.html#story-{index + 1}">{e(item.get("title", ""))}</a></li>'
            for index, item in enumerate(items[:3])
        )
        titles_html = f'<ul class="archive-titles">{titles}</ul>' if titles else ""
        cards.append(
            f"""<article class="archive-card">
  <div class="archive-date" aria-hidden="true">
    <strong>{parts["day"]}</strong>
    <span>{parts["year"]}.{parts["month"]} · {parts["weekday"]}</span>
  </div>
  <div class="archive-body">
    <div class="archive-meta"><span>{len(items)} 条精选</span><span>{e(mode_text)}</span><span>{e(digest["date"])}</span></div>
    <h2><a href="../posts/{date_str}.html">{date_str} · AI 与科技精选</a></h2>
    <p>{e(digest.get("intro", ""))}</p>
    {titles_html}
    <a class="text-link" href="../posts/{date_str}.html">阅读本期 →</a>
  </div>
</article>"""
        )
    listing = "".join(cards) if cards else '<p class="empty">还没有往期内容。</p>'
    return f"""{head}<body>
{header_html(prefix, "archive")}
<main class="wrap" id="main">
  <section class="page-hero">
    <div class="kicker">ARCHIVE</div>
    <h1>往期日报</h1>
    <p>每一期都保留完整精选与原文链接，按日期倒序排列。</p>
  </section>
  <div class="archive-list">{listing}</div>
</main>
{footer_html(prefix)}
</body>
</html>
"""


def source_names() -> list[tuple[str, str]]:
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []
    names = []
    for source in config.get("sources", []):
        if source.get("enabled", True):
            names.append((str(source.get("name", "")), str(source.get("category", ""))))
    return names


def render_about() -> str:
    prefix = ""
    head = head_html(
        title="关于 AI 日刊｜编辑原则、来源与 AI 使用说明",
        desc="了解 AI 日刊如何从公开信息源采集内容、筛选排序、使用 AI 整理，以及隐私、版权与免责声明。",
        prefix=prefix,
        canonical_path="about.html",
    )
    sources = source_names()
    source_html = "".join(
        f'<li><strong>{e(name)}</strong><span>{e(category)}</span></li>' for name, category in sources
    )
    sources_block = (
        f'<ul class="source-list">{source_html}</ul>'
        if source_html
        else "<p>当前信息源配置可在 <code>config/sources.json</code> 中查看。</p>"
    )
    return f"""{head}<body>
{header_html(prefix, "about")}
<main class="wrap about-page" id="main">
  <section class="page-hero">
    <div class="kicker">ABOUT THIS SITE</div>
    <h1>关于 AI 日刊</h1>
    <p>一个由程序每天自动维护的静态资讯站：从公开来源发现值得读的内容，用 AI 帮忙整理，再让人决定是否点开原文。</p>
  </section>
  <div class="about-grid">
    <article class="step-card"><span>01</span><h3>采集</h3><p>读取公开 RSS、Hacker News API、GitHub API 与 arXiv 接口，不抓取需要登录的内容。</p></article>
    <article class="step-card"><span>02</span><h3>筛选</h3><p>按时效、来源权重、热度指标和关键词相关性排序，去重并控制单一来源占比。</p></article>
    <article class="step-card"><span>03</span><h3>AI 整理</h3><p>可选接入 OpenAI 兼容的大模型接口，筛出重点并生成中文标题、摘要与推荐语。</p></article>
    <article class="step-card"><span>04</span><h3>发布</h3><p>渲染为静态首页、往期存档、RSS 与 Sitemap，由 GitHub Actions 定时部署到 GitHub Pages。</p></article>
  </div>
  <div class="prose">
    <h2>编辑原则</h2>
    <ul>
      <li><strong>保留来源：</strong>每条内容都保留原始链接，摘要只用于帮助判断是否值得阅读，不转载全文。</li>
      <li><strong>不编造事实：</strong>AI 摘要采用“只能依据给定材料”的提示约束；信息不足时宁可写得简略。</li>
      <li><strong>可降级：</strong>未配置 AI 密钥或模型调用失败时，自动回退到规则筛选模式，站点仍照常更新。</li>
      <li><strong>不做个性化追踪：</strong>本站是纯静态页面，不设置登录、评论或第三方统计脚本。</li>
    </ul>
    <div class="callout"><strong>AI 透明度：</strong>页面会标记“AI 编辑”或“规则筛选”模式。标题、摘要和推荐语可能由 AI 生成，也可能存在错误、过时或遗漏，请始终以原始来源为准。</div>
    <h2>信息来源</h2>
    <p>以下为当前配置的公开来源。你可以修改 <code>config/sources.json</code> 增删来源、调整权重或关闭某个源：</p>
    {sources_block}
    <h2>版权与反馈</h2>
    <p>文章来源与图片等版权归原作者或原发布机构所有。本站仅展示标题、简短摘要和指向原文的链接。若你是权利人或当事人，认为某条摘要不准确或希望移除，请通过项目仓库提交 Issue，我们会尽快处理。</p>
    <h2>订阅方式</h2>
    <p>把 <a class="inline-link" href="{prefix}feed.xml">RSS 地址</a> 添加到任意 RSS 阅读器即可每日接收更新。本站不收集邮箱，也不发送营销邮件。</p>
  </div>
</main>
{footer_html(prefix)}
</body>
</html>
"""


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^\ufeff?---\s*\n(.*?)\n---[ \t]*(?:\n|$)", text, flags=re.S)
    if not match:
        return {}, text
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            meta[key] = value
    return meta, text[match.end():].lstrip("\n")


def parse_tags(raw: str) -> list[str]:
    value = (raw or "").strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    parts = [part.strip().strip("'\"") for part in re.split(r"[,，、;；]", value)]
    return [part for part in parts if part][:8]


def render_inline_markdown(text: str) -> str:
    escaped = e(text)
    code_spans: list[str] = []

    def stash_code(match: re.Match) -> str:
        code_spans.append(match.group(1))
        return f"\x00CODE{len(code_spans) - 1}\x00"

    escaped = re.sub(r"`([^`]+)`", stash_code, escaped)

    def render_link(match: re.Match) -> str:
        label = match.group(1)
        raw_url = html.unescape(match.group(2))
        url = safe_url(raw_url)
        if url == "#":
            return label
        return (
            f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">'
            f"{label}</a>"
        )

    escaped = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", render_link, escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    for idx, span in enumerate(code_spans):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", f"<code>{span}</code>")
    return escaped


def render_markdown(markdown_text: str) -> str:
    lines = markdown_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[str] = []
    i = 0
    total = len(lines)
    while i < total:
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < total and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < total:
                i += 1
            blocks.append(f"<pre><code>{e(chr(10).join(code_lines))}</code></pre>")
            continue
        if stripped in ("---", "***", "___"):
            blocks.append("<hr>")
            i += 1
            continue
        heading = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading:
            level = len(heading.group(1))
            blocks.append(f"<h{level}>{render_inline_markdown(heading.group(2).strip())}</h{level}>")
            i += 1
            continue
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < total and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            content = "<br>".join(render_inline_markdown(line) for line in quote_lines if line)
            blocks.append(f"<blockquote><p>{content}</p></blockquote>")
            continue
        if re.match(r"^[-*]\s+", stripped):
            list_items: list[str] = []
            while i < total and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                list_items.append(f"<li>{render_inline_markdown(item_text)}</li>")
                i += 1
            blocks.append("<ul>" + "".join(list_items) + "</ul>")
            continue
        if re.match(r"^\d+[.)]\s+", stripped):
            ordered_items: list[str] = []
            while i < total and re.match(r"^\d+[.)]\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+[.)]\s+", "", lines[i].strip())
                ordered_items.append(f"<li>{render_inline_markdown(item_text)}</li>")
                i += 1
            blocks.append("<ol>" + "".join(ordered_items) + "</ol>")
            continue
        paragraph = [stripped]
        i += 1
        while i < total:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", ">", "```"))
                or nxt in ("---", "***", "___")
                or re.match(r"^[-*]\s+", nxt)
                or re.match(r"^\d+[.)]\s+", nxt)
            ):
                break
            paragraph.append(nxt)
            i += 1
        blocks.append(f"<p>{render_inline_markdown(' '.join(paragraph))}</p>")
    return "\n".join(blocks)


def load_blog_posts() -> list[dict]:
    posts: list[dict] = []
    if not BLOG_DIR.exists():
        return posts
    for path in sorted(BLOG_DIR.glob("*.md")):
        try:
            raw = path.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 跳过无法读取的文章 {path.name}: {exc}", flush=True)
            continue
        meta, body_md = parse_front_matter(raw)
        date_value = meta.get("date", "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_value):
            date_value = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d")
        title = meta.get("title", "").strip() or path.stem
        description = (meta.get("description") or meta.get("desc") or "").strip()
        body_html = render_markdown(body_md)
        plain = re.sub(r"<[^>]+>", "", body_html)
        minutes = max(2, (len(plain) + 449) // 450)
        posts.append(
            {
                "slug": path.stem,
                "title": title,
                "date": date_value,
                "description": description,
                "tags": parse_tags(meta.get("tags", "")),
                "body_html": body_html,
                "minutes": minutes,
                "path": f"blog/{path.stem}.html",
            }
        )
    posts.sort(key=lambda item: (item["date"], item["slug"]), reverse=True)
    return posts


def render_blog_index(posts: list[dict]) -> str:
    prefix = "../"
    head = head_html(
        title="项目博文｜AI 日刊",
        desc="记录 AI 日刊的设计、实现与自动更新实践，也介绍如何把它变成自己的垂直资讯日报。",
        prefix=prefix,
        canonical_path="blog/index.html",
    )
    cards: list[str] = []
    for post in posts:
        tags = "".join(f'<span class="blog-tag">{e(tag)}</span>' for tag in post["tags"][:5])
        cards.append(
            f"""<article class="blog-card">
  <div class="blog-meta"><span>{e(post["date"])}</span>{tags}</div>
  <h2><a href="{e(post["slug"])}.html">{e(post["title"])}</a></h2>
  <p>{e(post["description"])}</p>
  <a class="text-link" href="{e(post["slug"])}.html">阅读全文 →</a>
</article>"""
        )
    listing = "".join(cards) if cards else '<p class="empty">还没有发布博文。</p>'
    return f"""{head}<body>
{header_html(prefix, "blog")}
<main class="wrap" id="main">
  <section class="page-hero">
    <div class="kicker">BLOG</div>
    <h1>项目博文</h1>
    <p>记录 AI 日刊的设计、实现与自动更新实践。</p>
  </section>
  <div class="blog-list">{listing}</div>
</main>
{footer_html(prefix)}
</body>
</html>
"""


def render_blog_article(post: dict) -> str:
    prefix = "../"
    base = site_url()
    canonical = f"{base}{post['path']}"
    jsonld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": post["description"],
        "datePublished": post["date"],
        "dateModified": post["date"],
        "inLanguage": "zh-CN",
        "url": canonical,
        "mainEntityOfPage": canonical,
        "author": {"@type": "Organization", "name": "AI 日刊"},
        "publisher": {"@type": "Organization", "name": "AI 日刊"},
        "isPartOf": {
            "@type": "Blog",
            "name": "AI 日刊项目博文",
            "url": f"{base}blog/index.html",
        },
    }
    head = head_html(
        title=f"{post['title']}｜AI 日刊",
        desc=post["description"] or post["title"],
        prefix=prefix,
        canonical_path=post["path"],
        og_type="article",
        jsonld=jsonld,
    )
    tags = "".join(f'<span class="story-tag">{e(tag)}</span>' for tag in post["tags"][:5])
    return f"""{head}<body>
{header_html(prefix, "blog")}
<main class="wrap" id="main">
  <article class="blog-article">
    <header class="article-hero">
      <a class="back-link" href="index.html">← 全部文章</a>
      <div class="article-meta"><span>BLOG</span><span>{e(post["date"])}</span><span>约 {post["minutes"]} 分钟阅读</span></div>
      <h1>{e(post["title"])}</h1>
      <p class="article-desc">{e(post["description"])}</p>
      <div class="article-tags">{tags}</div>
    </header>
    <div class="article-body">{post["body_html"]}</div>
    <aside class="article-cta">
      <div class="kicker">DAILY AI DIGEST</div>
      <h2>每天 5 分钟，读懂 AI 与开源圈</h2>
      <p>访问 AI 日刊，获取每天自动更新的 AI、开源与科技精选。</p>
      <div class="side-actions">
        <a class="btn btn-primary" href="../index.html">阅读最新一期 <span aria-hidden="true">→</span></a>
        <a class="btn btn-ghost" href="../feed.xml">RSS 订阅</a>
        <button class="btn btn-ghost" type="button" data-copy-link>分享本文</button>
      </div>
    </aside>
    <nav class="issue-nav" aria-label="文章导航">
      <a href="index.html">← 全部文章</a>
      <a href="../index.html">返回 AI 日刊首页 →</a>
    </nav>
  </article>
</main>
{footer_html(prefix)}
</body>
</html>
"""


def render_feed(digests: list[dict]) -> str:
    base = site_url()
    latest = digests[0]
    build_dt = parse_iso(latest.get("generated_at")) or datetime.now(timezone.utc)
    items_xml: list[str] = []
    for digest in digests[:30]:
        date_str = digest["date"]
        link = f"{base}posts/{date_str}.html"
        pub_dt = parse_iso(digest.get("generated_at")) or build_dt
        titles = "\n".join(f"· {item.get('title', '')}" for item in (digest.get("items") or [])[:5])
        description = f"{digest.get('intro', '')}\n\n{titles}"
        items_xml.append(
            "    <item>\n"
            f"      <title>{xml_escape(f'{date_str} · 今日 AI 与科技精选')}</title>\n"
            f"      <link>{xml_escape(link)}</link>\n"
            f'      <guid isPermaLink="true">{xml_escape(link)}</guid>\n'
            f"      <pubDate>{format_datetime(pub_dt.astimezone(timezone.utc), usegmt=True)}</pubDate>\n"
            f"      <description>{xml_escape(description)}</description>\n"
            "    </item>"
        )
    items_block = "\n".join(items_xml)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>AI 日刊</title>
    <link>{xml_escape(base)}</link>
    <description>每天自动整理 AI、开源与科技领域值得关注的公开信息。</description>
    <language>zh-CN</language>
    <lastBuildDate>{format_datetime(build_dt.astimezone(timezone.utc), usegmt=True)}</lastBuildDate>
    <atom:link xmlns:atom="http://www.w3.org/2005/Atom" href="{xml_escape(base)}feed.xml" rel="self" type="application/rss+xml"/>
{items_block}
  </channel>
</rss>
"""


def render_sitemap(digests: list[dict], posts: list[dict] | None = None) -> str:
    base = site_url()
    posts = posts or []
    urls: list[tuple[str, str]] = [
        (base, digests[0]["date"]),
        (f"{base}archive/index.html", digests[0]["date"]),
        (f"{base}blog/index.html", posts[0]["date"] if posts else digests[0]["date"]),
        (f"{base}about.html", digests[0]["date"]),
    ]
    for post in posts:
        urls.append((f"{base}{post['path']}", post["date"]))
    for digest in digests:
        urls.append((f"{base}posts/{digest['date']}.html", digest["date"]))
    body = "\n".join(
        f'  <url><loc>{xml_escape(loc)}</loc><lastmod>{xml_escape(lastmod)}</lastmod></url>'
        for loc, lastmod in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n"
    )


def write_text(relative_path: str, content: str) -> None:
    target = PUBLIC_DIR / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def build_all() -> list[dict]:
    digests = load_digests()
    if not digests:
        raise SystemExit("data/ 下没有日报数据，请先运行 scripts/fetch_news.py")

    if PUBLIC_DIR.exists():
        shutil.rmtree(PUBLIC_DIR)
    PUBLIC_DIR.mkdir(parents=True)
    (PUBLIC_DIR / "posts").mkdir(parents=True)
    (PUBLIC_DIR / "archive").mkdir(parents=True)

    if ASSETS_DIR.exists():
        shutil.copytree(ASSETS_DIR, PUBLIC_DIR / "assets", dirs_exist_ok=True)
    else:
        print("[warn] assets/ 目录不存在，页面将缺少样式", flush=True)

    write_text("index.html", render_home(digests))
    for digest in digests:
        write_text(f"posts/{digest['date']}.html", render_day_page(digest, digests))
    write_text("archive/index.html", render_archive(digests))
    posts = load_blog_posts()
    write_text("blog/index.html", render_blog_index(posts))
    for post in posts:
        write_text(post["path"], render_blog_article(post))
    write_text("about.html", render_about())
    write_text("feed.xml", render_feed(digests))
    write_text("sitemap.xml", render_sitemap(digests, posts))
    write_text(
        "robots.txt",
        f"User-agent: *\nAllow: /\nSitemap: {site_url()}sitemap.xml\n",
    )
    write_text(".nojekyll", "")

    print(
        f"[ok] 已生成静态站点：{len(digests)} 期日报、{len(posts)} 篇博文，"
        f"首页 + 每日页 + 往期页 + 博客页 + 关于页 + RSS/Sitemap",
        flush=True,
    )
    return digests


if __name__ == "__main__":
    build_all()
