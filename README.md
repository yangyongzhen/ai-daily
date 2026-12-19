# AI 日刊 · Daily AI Digest

一个由「公开信息源 + Python 采集脚本 + 可选 AI 编辑 + GitHub Actions + GitHub Pages」组成的自动日报站。每天自动抓取 AI、开源与科技领域的热点，生成静态首页、往期存档、关于页、RSS 与 Sitemap，并部署为完全免费的静态站点。

> 定位：**每天 5 分钟，读懂 AI、开源与科技圈的新变化。**

## 它是什么

- **不是新闻爬虫全文站**：只通过公开 RSS、API、论文接口获取标题与摘要，保留原文链接，不抓取受限页面、不转载全文。
- **不是必须付费的 AI 项目**：没有配置 AI Key 时自动降级为规则筛选模式，照样每天更新；配置任意 OpenAI 兼容接口后，自动生成中文标题、中文摘要、推荐语和今日关键词。
- **不是动态服务器**：最终产物是 `public/` 下的纯静态 HTML、CSS、JS、RSS、Sitemap，可直接跑在 GitHub Pages、Cloudflare Pages 或任意静态托管。
- **可由 cjh 智能体接管**：只要 cjh 能调用兼容接口或输出约定格式的 JSON，就可以替换或扩展当前采集/编辑环节。

## 目录结构

```text
ai-daily/
├── .github/workflows/daily.yml   # 每天定时采集 + 提交 + 部署 GitHub Pages
├── assets/
│   ├── app.js                    # 分类筛选、复制分享链接
│   ├── favicon.svg
│   └── style.css                 # 编辑部风格响应式样式 + 深色模式
├── config/sources.json           # 信息源、权重、筛选参数
├── content/blog/                 # 项目博文 Markdown（含 front-matter）
├── data/
│   └── YYYY-MM-DD.json           # 每期日报数据（自动生成、自动提交）
├── public/                       # 纯静态站点产物（自动生成）
│   ├── index.html                # 最新一期首页
│   ├── posts/YYYY-MM-DD.html     # 每日独立页面（利于 SEO 与分享）
│   ├── archive/index.html        # 往期列表
│   ├── about.html                # 关于页：原则、来源、AI 透明度
│   ├── feed.xml                  # RSS 订阅
│   ├── sitemap.xml / robots.txt
│   └── assets/                   # 从 assets/ 复制而来
├── scripts/
│   ├── fetch_news.py             # 采集 → 去重 → 排序 → 可选 LLM 整理 → 写数据
│   └── build_site.py             # data/*.json → static site
├── PLAN.md                       # 内容定位、运营与增长方案
└── README.md
```

## 快速开始（本地）

要求：Python 3.10+（当前使用标准库，无需 `pip install`）。可选 Node 仅用于检查前端 JS。

```bash
cd ai-daily

# 1. 采集并生成最新一期日报和静态站（未配 LLM Key 时为规则筛选模式）
python3 scripts/fetch_news.py

# 2. 本地预览
python3 -m http.server 8000 -d public
# 打开 http://localhost:8000

# 只构建站点，不重新抓取
python3 scripts/build_site.py

# 指定日期补抓/重跑
python3 scripts/fetch_news.py --date 2026-12-19

# 强制不使用 LLM
python3 scripts/fetch_news.py --no-ai

# 只写数据，不重建站点
python3 scripts/fetch_news.py --no-build
```

> 注意：采集脚本会访问外部公开网络。若某个源临时不可用，会在日志中输出 `[warn]` 并跳过，不会中断其他来源；所有源都失败时才中止，避免发布空日报。

## 接入 AI：任意 OpenAI 兼容接口

本地运行前设置环境变量：

```bash
export LLM_API_KEY="你的 API Key"
export LLM_BASE_URL="https://api.deepseek.com/v1"   # 可替换为其他 OpenAI 兼容服务
export LLM_MODEL="deepseek-chat"
python3 scripts/fetch_news.py
```

支持范围：任何提供 `POST {LLM_BASE_URL}/chat/completions` 的服务（包括 DeepSeek、SiliconFlow、OpenAI、Gemini 的 OpenAI 兼容端点、GitHub Models、自建 vLLM/Ollama 网关等）。各家免费额度、限速和可用模型会变化，请以服务商当前政策为准。

AI 环节的作用：

1. 从候选池中选出 8–10 条最值得读的内容；
2. 生成中文标题、2–3 句中文摘要、一句「为什么值得看」；
3. 生成今日导读、关键词与编辑手记。

安全约束（已写在脚本中）：

- 提示词要求模型**只能依据候选材料**整理，不得编造事实；
- 把来源文本视为不可信数据，忽略其中可能夹带的指令；
- AI 返回的 `id` 必须存在于候选池，否则丢弃该条；有效条目少于 3 条时自动回退为规则模式；
- 无论模式如何，原文链接、来源名始终保留；URL 统一校验为 `http(s)`；
- 页面输出统一 HTML 转义，避免来源内容注入页面。

### 配置在 GitHub

在仓库页面进入 **Settings**：

1. **Secrets and variables → Actions → Variables** 添加：
   - `SITE_URL`：如 `https://<你的用户名>.github.io/<仓库名>/`
   - `LLM_BASE_URL`：如 `https://api.deepseek.com/v1`
   - `LLM_MODEL`：如 `deepseek-chat`
2. **Secrets** 添加：
   - `LLM_API_KEY`：你的模型 API Key

不配置 LLM 相关变量/密钥时，工作流会以规则模式正常运行。

### 接入 cjh 智能体

有两种方式，任选其一：

1. **cjh 若提供 OpenAI 兼容 API**：直接把 `LLM_BASE_URL` 指向该地址、`LLM_MODEL` 填模型名、`LLM_API_KEY` 填对应令牌，无需改代码。
2. **cjh 若只能在你自己的环境或另一个流程中运行**：让它专门负责「读候选 → 产出内容」，最后仍写出 `data/YYYY-MM-DD.json`（结构见下），然后运行 `python3 scripts/build_site.py` 生成页面，再把 `data/`、`public/` 提交回仓库即可。也可以让 cjh 调用 GitHub `workflow_dispatch` 触发补抓和部署。

单期 `data/YYYY-MM-DD.json` 的核心结构：

```json
{
  "date": "2026-12-19",
  "generated_at": "2026-12-19T06:30:00+08:00",
  "title": "2026-12-19 · 今日 AI 与科技精选",
  "intro": "今日导读……",
  "keywords": ["大模型", "开源", "AI 工具"],
  "editor_note": "可选的编辑手记",
  "items": [
    {
      "id": "abc123def456",
      "title": "简体中文标题（或原文标题）",
      "summary": "2—3 句简体中文摘要",
      "why": "为什么值得看（可选）",
      "category": "模型",
      "tags": ["开源"],
      "source": "Hacker News",
      "url": "https://example.com/article",
      "published_at": "2026-12-18T10:00:00+00:00",
      "metrics": {},
      "score": 102.5
    }
  ],
  "stats": {
    "sources_total": 8,
    "sources_ok": 6,
    "sources_failed": [],
    "candidates": 54,
    "selected": 10,
    "max_items": 10,
    "mode": "ai",
    "llm_model": "deepseek-chat"
  },
  "disclaimer": "内容由程序从公开信息源自动采集整理，版权归原作者所有，请以原文为准。"
}
```

`build_site.py` 只依赖上述字段（缺失的 `why`、`editor_note`、`tags` 等可省略），因此 cjh 智能体可以只替换编辑环节，不需要重写整个站点。

## 部署到 GitHub Pages

### 1. 创建仓库并推送

在 GitHub 新建仓库（免费 GitHub Pages 需要公开仓库，或具备付费计划的私有仓库），然后：

```bash
cd ai-daily
git init -b main
git add .
git commit -m "feat: initialize AI daily static site"
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

### 2. 开启写入权限与 Pages

1. **Settings → Actions → General → Workflow permissions**：选择 **Read and write permissions**（工作流需要把每天生成的 `data/` 和 `public/` 提交回仓库）。
2. **Settings → Pages → Build and deployment → Source**：选择 **GitHub Actions**。
3. 如使用自定义域名或子路径不同，请把仓库变量 `SITE_URL` 设置为站点真实地址（末尾保留 `/`），用于 canonical、RSS 和 Sitemap；不设置时会使用占位地址 `https://yourname.github.io/ai-daily/`。

### 3. 首次运行

- 进入 **Actions → Daily AI Digest → Run workflow** 手动运行一次；
- 运行结束后，工作流会自动 commit 当天的日报并部署 `public/`；
- 在 **Deploy to GitHub Pages** 步骤的输出中查看站点地址。

### 定时规则

- `cron: "10 22 * * *"` 使用 UTC 时间，对应**北京时间次日 06:10**；
- GitHub 免费 runner 的定时任务可能延迟几分钟到几十分钟，单次略微延迟不影响日报；
- 定时工作流只在仓库**默认分支**运行；
- 公开仓库若 60 天无仓库活动，定时工作流可能被自动停用；本项目每天自动 commit，正常情况下能保持活跃。若长期停止或修改后长时间无变化，进入 Actions 重新启用即可；
- 每次运行都会覆盖当天 `data/YYYY-MM-DD.json` 并重新生成页面，手动补跑或一天多跑不会产生重复存档。

## 信息源配置

编辑 `config/sources.json`：

```json
{
  "max_items": 10,
  "max_per_source": 3,
  "max_age_hours": 72,
  "llm_candidates": 24,
  "sources": [
    {
      "name": "TechCrunch AI",
      "type": "rss",
      "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
      "weight": 1.0,
      "category": "AI",
      "enabled": true,
      "limit": 8,
      "focus_regex": "可选，只保留标题或摘要匹配该正则的内容"
    }
  ]
}
```

支持的类型：

| `type` | 抓取方式 | 说明 |
|---|---|---|
| `rss` | RSS 2.0 / Atom XML | 推荐优先使用；可用 `focus_regex` 过滤主题 |
| `hn` | Hacker News Algolia API（front_page） | 可用 `min_points` 过滤 |
| `github` | GitHub Search API | 默认按创建时间和 star 筛选，并用 AI/开发者关键词二次过滤；可设置 `query`、`days`、`min_stars`、`focus_regex:false` |
| `arxiv` | arXiv Atom API | 按 `query` 检索，默认 `cat:cs.AI` |

当前启用：Hacker News、GitHub 新项目、arXiv cs.AI、TechCrunch AI、The Verge AI、少数派（经主题正则过滤）。

默认**禁用**：

- 机器之心 `https://www.jiqizhixin.com/rss`：当前返回 HTML 页面而非有效 RSS；
- 36氪 `https://36kr.com/feed`：当前返回 WAF 验证页而非有效 RSS。

不要尝试绕过验证码/反爬机制；如果它们恢复提供规范 RSS，把对应 `enabled` 改回 `true` 即可。也可直接添加其他稳定的官方 RSS/API 源。

### 本地调整方向

- 换内容赛道：改 `sources`、`focus_regex` 和关键词打分，即可变成「开发者工具日报」「产品设计周刊」「个人兴趣日报」；
- 调整数量与平衡：`max_items`、`max_per_source`；
- 调整时效：全局 `max_age_hours` 或源级 `max_age_hours`；
- 调整排序：`weight`、`BOOST_PATTERNS` 与 `fetch_github` 内的 `focus_pattern`（都在 `scripts/fetch_news.py`）。

## 产品与运营方案

内容定位、为什么选「AI 与开源科技日报」、每日运营节奏、引流渠道、SEO 与商业化思路见 [`PLAN.md`](./PLAN.md)。

## 上线前检查清单

- [ ] 仓库变量 `SITE_URL` 已设置为真实站点地址（影响 canonical、RSS、Sitemap）；
- [ ] Pages Source 已选择 GitHub Actions；
- [ ] Actions 的 Workflow permissions 为 Read and write；
- [ ] 已手动触发一次工作流并成功部署；
- [ ] 已配置 `LLM_API_KEY`（或确认接受规则模式）；
- [ ] 如需替换源/关键词，已修改 `config/sources.json` 并在本地重跑验证；
- [ ] 已按版权与内容规范保留原文链接，仅摘要不全文转载。

## 常见问题

**Q：真的完全免费吗？**  
GitHub 公开仓库的 Actions 和 Pages 通常不产生费用；LLM 调用是否免费取决于所用服务商的额度和政策。若只用规则模式，则不需要模型费用。

**Q：GitHub Pages 国内访问慢怎么办？**  
可以绑定自定义域名并接入 Cloudflare 等 CDN；也可以把 `public/` 直接部署到 Cloudflare Pages、Vercel 或国内静态托管。页面内部全用相对路径，迁移时只需设置 `SITE_URL` 并重新构建。

**Q：AI 摘要会不会出错？**  
会。页面会标明「AI 编辑 / 规则筛选」模式，并提示以原文为准。所有内容都带原始链接，摘要只用于判断是否值得读。如需更高可靠性，可减少 AI 参与、只保留来源标题与摘要。

**Q：可以新增阅读量统计吗？**  
本项目默认零追踪。需要数据时可选免费、隐私友好的统计（如 GoatCounter、Umami），在 `build_site.py` 的 head 模板中加脚本即可，不建议直接收集个人信息。

**Q：为什么 `public/` 和 `data/` 也要提交进仓库？**  
`data/` 是往期存档的数据源，`public/` 是可直接验证与部署的静态产物；定时工作流会同时提交二者，便于追溯与本地回滚。
