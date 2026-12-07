# 风格清单格式（每个来源一份 tools/adapters/<来源>.json）

```json
{
  "source": "来源短名，如 opuscar",
  "styles": [
    {
      "id": "<来源短名>-<英文小写短横线 slug>",
      "name_cn": "中文名（≤12 字，好懂，如『玻璃质感产品』）",
      "name_en": "英文原名",
      "look_cn": "画面长什么样（≤60 字，具体：底色、材质、字体、镜头、节奏）",
      "uses": ["从下面固定用途里挑 1–4 个，最贴的放前面"],
      "method": "代码渲染 | 视频模型 | 数字人包装 | 混合",
      "pace": "慢 | 中 | 快",
      "can_avatar": true,
      "avatar_how_cn": "能放数字人时一句话说怎么放（画中画 / 半身抠像 / 新闻主播位…），不能就写空串",
      "ad_tip_cn": "做宣传广告或数字人片时怎么用这个风格（≤80 字，一两个具体点子）",
      "doc": "相对 sources/ 的路径：这个风格最主要的说明文档（STYLE.md / 提示词 md / README）",
      "files": ["相对 sources/ 的路径：做片要用的关键文件（代码入口、提示词、配置），最多 5 个"],
      "preview": {"type": "video | image | gif | none", "path": "相对 sources/ 的路径", "start": 0},
      "upstream_url": "这个风格在 GitHub 上的网址（具体到目录或文件）",
      "ad_count": "可选：运镜卡在公司运镜库真实广告片段里出现几次（看板「广告里最常用」排序用）",
      "preview_badge": "可选：预览不是成片时，卡片角上的提示字（如『借用同类运镜示例』），和 preview_note 一起写"
    }
  ]
}
```

固定用途（adapter 里可以先粗填，最终以 `tools/tags.json` 为准）：宣传广告、产品发布、品牌片、数字人口播、知识解说、数据新闻、社媒短片、MV音乐、游戏预告、片头片尾、艺术动画、纪录叙事；运镜类卡可填「运镜参考」只用来让脚本认出它是运镜。**新卡加进来后，照 `tools/分类规则.md` 在 `tools/tags.json` 给它定类型、细分、用途（0–2 个），`build_catalog.py` 会提示哪些卡没分类。**

规矩：
- 只写在仓库里真实看到的东西，路径必须真实存在（写完自己逐个 `ls` 核对）。
- `look_cn`、`ad_tip_cn` 用自己的话写，不要大段抄原文。
- `preview` 也可以写 `{"type": "card", "id": "<另一张卡号>"}`：直接借那张卡的预览（同一种运镜的开源示例），不另存文件。
- `kind`（画面风格 / 运镜 / 脚本结构）不用写，`build_catalog.py` 按来源和用途自动算。
- 预览优先用现成的 mp4（找代表性的一段，`start` 写从第几秒开始好看），没有就用 jpg/png/gif，都没有写 `none`。
- 文件用 UTF-8，`ensure_ascii=False`，最后用 `python -I -c "import json;json.load(open(r'<路径>',encoding='utf-8'))"` 验证能读。
