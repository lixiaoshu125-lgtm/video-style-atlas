# 视频风格图鉴（video-style-atlas）

**在线看：https://lixiaoshu125-lgtm.github.io/video-style-atlas/**（公开版，推送到 main 后由 `.github/workflows/pages.yml` 自动打包发布，约 1 分钟生效）

把网上开源、可靠的视频风格整合成一个**看板 + AI 插件**：做宣传广告、产品发布片、数字人视频时，先在看板上看预览挑风格，再跟 AI 说卡号，AI 通过插件读到这个风格的完整做法，按你的主题出片。

思路来自 [得鹿梦鱼「梦鱼图鉴」](https://www.youtube.com/watch?v=D22NyBhQS-4)（2026-12-03 看）：第一步做本地可视化看板（每张卡有循环预览，背后是完整的导演笔记），第二步打包成 MCP 插件装进 AI 客户端。

## 收了哪些（`sources.json`）

| 来源 | 星数 | 有什么 | 许可 |
|---|---|---|---|
| [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar) | 25k | 99 种代码做片风格（含玻璃产品、发布会、新闻包装、HUD…） | 文档 CC BY-NC 4.0（自己和合作方做片可用，含商业片）；演示片 CC BY 4.0；代码 MIT |
| [花叔 huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion) | 8.2k | 36 种艺术风格 + 9 种解说语法（含讲解员口播），共 45 条 | MIT |
| [HyperFrames 官方模板库](https://github.com/heygen-com/hyperframes/tree/main/registry) | 97k | 191 个画面块（产品展示、玻璃 / 着色器背景、代码动效、人名条、转场合集…，同系列变体合成一张卡）+ 238 个动效零件（字幕样式、光标、高亮、转场、数字跳动…），都有官方预览 | Apache-2.0 |
| [html-video](https://github.com/nexu-io/html-video) | 5k | 23 套 HTML 视频模板（产品宣传、数据、社媒） | Apache-2.0 |
| [mg-styles-15](https://github.com/Vincentwei1021/mg-styles-15) | 4.4k | 15 种 MG 动效风格 | MIT |
| [digital-human-koubo](https://github.com/andyhuo520/digital-human-koubo) | 2.3k | 5 种中文数字人口播剪辑风格 + 48 个包装组件（按类合成 7 条），共 13 条 | MIT |
| [hyperframes-launches](https://github.com/heygen-com/hyperframes-launches) | 744 | 20 支 HeyGen 真实产品发布片工程 | Apache-2.0 |
| [Seedance 2.5 运镜库](https://github.com/sirioberati/ai-filmmaking-camera-control-seedance-2-5) | 459 | 137 种电影运镜 + 参考小视频 | MIT |
| [Seedance 2.5 提示词精选](https://github.com/AtlasCloudAI/awesome-seedance-2.5-prompts-skills) | 281 | README 精选的 150 条 Seedance 提示词（50 条有示例视频） | CC BY 4.0 |
| [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | 27k | 124 张产品宣传片镜头配方卡（界面动效为主），只收了库里没有的 11 张动效零件（标题降格、扫描线标注、详情卡自建、主题切换等）；预览片不在 git 里，见 `sources.json` 的 note | Apache-2.0（配方卡是作者自己的实现；作者用 Remotion 渲染，我们照配方用 HyperFrames 做） |
| 自家做的动效零件（`tools/own_parts/`） | — | 库里缺、我们用 HyperFrames 自己写的。2026-12-15 第一批 7 张：苹果发布片式的干净大字卡（黑底一句一屏、白底关键词上色、参数大数字、参数格子汇总、三行逐行点亮、字跟产品特写换、干净落版）。预览是示意，没在片子里用过。2026-12-18 加第 8 张「大字从产品背后升起」（Python + numpy + Pillow 的最小代码，自家 Heatstone 片里用过） | 自己写的 |
| 自家片里定下来的样子（`tools/own_films/`） | — | 我们自己做过、用户看过整条的练手片里，被定下来的画面样子（卡号 `ownfilm-*`）：整片长什么样（夜里暖灯照桌面、亮房间大色块、纸搭小城、换色平底软件广告、河边实拍感小喜剧、窗光照进家里、黑界面配微距特写）、字怎么出（细宋体压特写、底部一句短字、词组蹦出末词变色、实物旁边出大名字）、界面小动效（通知拦硬币、叠起的日历、按钮特写、两短条并一长条、墙上人影）。2026-12-28 第一批 16 张，预览是成片里切的 5 秒，产品和名字都是虚构的；样本都只有 1 条片。**作用有限**：不是经典范本，也不是能直接拿来拼的零件，只供看个样子 | 自己做的 |
| [公司广告运镜库](https://vivago-camera-moves.vercel.app/)（老板做的内部站） | — | 广告里最常用的 19 种运镜：广告里拿来干什么、情绪、怎么认、提示词套用句、在 78 个真实广告片段里出现几次、Higgsfield 预设对照。预览借用 Seedance 运镜库同种运镜的示例（品牌广告片段不收）；「界面放大」是我们做的示意动画 | 公司内部资料 |
| [公司 launch 脚本结构](https://launchvideo-clone.vercel.app/#/script-templates)（AIwatch launch 视频库） | — | 从约 8000 条 AI 产品 launch 视频归纳的 6 种发布片脚本结构（分段表、30/60/90 秒版、代表样片链接）。预览是我们做的结构示意动画 | 公司内部资料 |

合计 **835 张**（2026-12-31；重复的 2 张并进了主卡，见 `tools/merge.json`；运镜 157 张已归[运镜库](https://github.com/lixiaoshu125-lgtm/camera-move-library)，旧卡号见 `归运镜库.json`），分四类：**画面风格** 254（整片长什么样）、**提示词例子** 150（一条条开源提示词，不是风格，点名才出）、**脚本结构** 6（片子分几段、每段干什么）、**动效零件** 425（字幕、人名条、转场、背景这类能叠在任何画面上的小元素）；每类下面再分细分，每张卡只挂 0–2 个最主要的用途，标准见 `tools/分类规则.md`。**每张卡写明「自家用过没有」**（2026-12-28 加）：994 张里自家片用过的 36 张、自家做了没用过的 8 张、做片记录里提到过但没核的 19 张，其余 931 张是开源或内部整理的、自家没试过。看板卡片上有标签、左栏能筛，插件搜索结果每条第一格就是它。数在 `tools/used.json`（`tools/scan_used.py` 从本机做片记录里数出来，只写数，不写片名和用户的话）。看板左栏按类型、细分筛，「广告里最常用」排序把广告里出现最多的运镜排前面，详情里 ← → 翻卡、按 / 键搜索。挑选标准：星数高或官方出品、许可证写清楚、每种风格有成片预览或完整说明。没收的和原因也写在 `sources.json`（含 2026-12-06 看过的四个公司内部站里没收的部分：IOSF 视频评估站、AI 艺术家作品池、launch 库的逐条视频、运镜库的品牌广告片段）。

**来源仓库不放进本仓库**（`sources/` 不提交）：本仓库只放我们自己写的中文目录、预览小片和插件，用的时候按 `sources.json` 拉到本机，插件从本机读原文。这样也守住 Opuscar 文档「不再分发」的许可。

## 第一次用（新电脑）

```powershell
cd C:\Users\langh\repos\video-style-atlas
python -I -X utf8 tools/fetch_sources.py      # 拉来源仓库（约 4 GB），再从两个公司内部站取数据生成 sources/adcam、sources/launchtpl
python -I -X utf8 tools/build_catalog.py      # 合目录、补预览
claude mcp add --scope user video-style-atlas -- python -I -X utf8 C:\Users\langh\repos\video-style-atlas\mcp\server.py
```

看板：`python -I -X utf8 tools/serve.py`，浏览器开 `http://127.0.0.1:8770/site/index.html`。

## 怎么用

1. **我挑你做**：看板里看中一张卡，跟 AI 说「用风格图鉴里的 `opuscar-glass-product` 给我们的耳机做一条 15 秒广告」。
2. **你挑我看**：把主题或脚本丢给 AI：「去风格图鉴挑 3 个合适的，列卡名和理由」，回看板看预览拍板。
3. **混着用**：「A 的文字 + B 的配色 + C 的动效」，或前半段 A、后半段 B。

插件有 4 个工具：`search_styles`（按主题 / 用途 / 能不能放数字人搜）、`get_style`（取完整做法和风格文档原文）、`mix_styles`（混搭）、`list_facets`（有哪些分类）。AI 端的用法写在 [给AI用.md](给AI用.md)。

## 目录

| 什么 | 在哪 |
|---|---|
| 来源清单 | `sources.json` |
| 每个来源整理成的风格清单（中文，我们写的） | `tools/adapters/<来源>.json`，格式见 `tools/adapters/SCHEMA.md` |
| 总目录（插件读） | `catalog.json`（`tools/build_catalog.py` 生成） |
| 看板 | `site/index.html`，数据 `site/catalog.js`，预览 `site/media/` |
| 插件 | `mcp/server.py`（只用 Python 标准库，不用装包） |
| 没有示例视频的提示词卡的示意图 | `tools/gen_prompt_stills.py`：Runware 上的 Seedream 5.5，每张 0.02 美元；看板上标「AI 示意图」。2026-12-04 生了 100 张（含重生 13 张拼格 / 横倒的），共 2.28 美元 |
| 网页工程的预览（HyperFrames / html-video） | `tools/render_html_previews.py`：本机 Chrome 逐帧截图，不花钱；单文件模板从头截，长工程挑变化最多的 6 秒 |
| 公司内部站整理成本地文档 | `tools/internal_sources.py`：取运镜库 `data.json` 和 launch 库 `script_templates.json`，生成 `sources/adcam/*.md`、`sources/launchtpl/*.md`（站更新了重跑一次） |
| 自家片里定下来的样子 | 源文件 `tools/own_films/<卡名>/`（风格.md + preview.mp4）；加一张：备好草稿文件夹跑 `tools/add_own_film.py`（开头有说明，会先查客户名、真人名这类不能公开的字），再跑 `build_catalog.py` |
| 每张卡自家用过没有 | `tools/used.json`；重数一遍跑 `tools/scan_used.py`（要本机有做片仓库），手写的那句在 `note` 里 |
| 我们自己做的示意动画预览 | `tools/render_own_previews.py`：`tools/own_previews/` 里的网页（脚本结构时间条、虚构界面的界面放大），逐帧截图，不花钱 |

## 加一个来源

1. 在 `sources.json` 加一条（仓库、星数、许可、署名），跑 `fetch_sources.py`。不是 GitHub 仓库的（如公司内部站）标 `"internal": true`，在 `internal_sources.py` 里加取数据的函数。
2. 照 `tools/adapters/SCHEMA.md` 写 `tools/adapters/<来源>.json`（可以派子代理读仓库整理）。
3. 跑 `build_catalog.py`（会检查路径、补预览）；上游只有网页工程没有成片的，再跑 `render_html_previews.py`；刷新看板看一眼，提交推送。

## 给别人看

直接发上面的在线网址（GitHub Pages）。要传 Vercel 的话：运行 `python -I -X utf8 tools/pack_site.py`，得到 `dist/video-style-atlas-site/`（和同名 .zip）：纯静态、`index.html` 在根目录，直接传 Vercel（Framework 选 Other，不用构建）。公开版不带 `sources/` 原文（Opuscar 文档不允许再分发），详情里的「展开风格文档原文」会隐藏；也不带有 Clawd 形象的那支预览。部署后网址默认公开，里面有公司内部资料整理的卡，只给团队看要在 Vercel 打开 Deployment Protection。

## 用风格做片的规矩

- 只学风格的做法，构图、角色、文案按自己的主题重新设计，不照搬演示片内容；成片里不放上游的品牌、角色（如 Opuscar 片里的 Clawd）和第三方商标。
- 先出静图或 3–4 秒小样，认可再做整条。
- 用视频模型（Seedance 等，要花钱）的风格，先报哪几段、多少钱，等同意再出。
