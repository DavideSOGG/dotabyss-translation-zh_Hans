# dotabyss-translation-zh_Hans

《ドットアビスX》AbyssMod 简体中文（`zh_Hans`）翻译资源，社区译文的合并整理版。

- 剧情 1,480 话 / 66,000+ 条对照
- UI 文本 17,154 条、人名 772 条
- MasterData 154 张表 / 20,315 条（插件映射的 127 张全覆盖）
- 同时提供 `static/` 整包与 `m_*` 逐表两套形态，**两条插件路线都能读**

本仓库只包含文本资源，不含任何游戏本体文件。

---

## 1. 怎么用

把 `BepInEx/config/AbyssMod.cfg` 改成：

```ini
[Translation]
Enabled = true
CDN = https://raw.githubusercontent.com/DavideSOGG/dotabyss-translation-zh_Hans/refs/heads/main/translations
Language = zh_Hans
```

> 一定要用 `/refs/heads/main/`，不要写 `/main/`：插件的 CDN 路由只会把
> `/refs/heads/main/` 转成 jsDelivr 的 `@main`，否则会失去 jsDelivr 回退。

首次切换或换 CDN 后，删一次缓存：

```
BepInEx/plugins/AbyssMod/cache/translations
```

---

## 2. 两版插件、两条数据路线

| | liuyuns2 `AbyssMod 2.1.0_fix`（含 CdnRouter / StaticFix / NovelBundle） | s88037zz `AbyssMod` v1.2.0 |
|---|---|---|
| MasterData | 读 `static/<lang>.json` 整包 | 逐表读 `m_<表>/<lang>.json` |
| 剧情 | 读 `novels_<前缀>_all` 分包，逐话下载被拦掉 | 逐话读 `novels/<ID>/<lang>.json` |
| 下载校验 | 对 `names`/`static`/`ui_texts` 做**文件字节 MD5** 门禁 | 不做门禁，只用对象哈希判断缓存 |

本仓库两套都提供，所以两版插件都能用。

---

## 3. 目录结构

```
translations/
  manifest/zh_Hans.json          主清单（工具生成，勿手改）
  novels/<剧情ID>/zh_Hans.json   剧情：{"日文原文": "中文译文"}
  novels_{evs,hmn,hmr,mas,men}_all/zh_Hans.json   剧情分包（工具生成）
  names/zh_Hans.json             人名
  ui_texts/zh_Hans.json          UI 文本（按显示文本索引，扁平结构）
  titles/ descriptions/ ability_descriptions/zh_Hans.json
  static/zh_Hans.json            MasterData 整包（工具从 m_* 生成）
  m_<表>/zh_Hans.json            MasterData 逐表
  replacements/                  UI 图片替换
tools/
  build_manifest.py              重算清单 + 分包 + 校验
  build_m_from_static.py         从 static 派生 m_* 逐表
  flatten_ui_texts.py            把嵌套 ui_texts 拍平
```

---

## 4. 维护

```bash
# 改完 novels/ 或 ui_texts/ 等文本后
python tools/build_static_from_m.py . zh_Hans    # 改了 m_<表>/ 后需要（m_* 是权威，static 由它派生）
python tools/build_manifest.py --root .
python tools/build_manifest.py --root . --verify

# 检查清单是否过期
python tools/build_manifest.py --root . --check
```

哈希规则（与插件一致）：

- `names` / `static` / `ui_texts` / `titles` / `descriptions` / `ability_descriptions` /
  `novels_*_all`：**文件字节 MD5**（`AbyssCdnRouter` 下载后按字节校验）；
- `novels` 每一话、`m_<表>`：**对象哈希**（键排序后按 `key\0value\0` 喂 MD5，用于本地缓存比对）；
- 图片：文件字节 MD5。

字段形状：`names`/`ui_texts`/`novels` 等是扁平 `{"原文": "译文"}`；只有 `static` 是
`{"表名": {"子键": {"原文": "译文"}}}`。

---

## 5. 同步上游更新

内容来自上游仓库，上游更新后按下面任一方式同步即可，**不需要手工合 JSON**。

### 自动（推荐）

`.github/workflows/sync.yml` 每周一 03:00 UTC 自动跑一次：拉取上游 → 只补新增 → 重算
`static` / `manifest` / 分包 → 有变化才提交。也可以在仓库 **Actions → sync-upstream → Run workflow**
手动触发。变更是普通提交，随时可 `git revert`。

### 手动

```bash
python tools/sync_upstream.py            # 只补新增，本地已有译文不覆盖
python tools/sync_upstream.py --dry-run  # 只看会改什么
python tools/sync_upstream.py --overwrite  # 上游优先（慎用，会覆盖本地修正）
python tools/build_static_from_m.py . zh_Hans
python tools/build_manifest.py --root .
git add -A && git commit -m "sync: upstream" && git push
```

`tools/sync_upstream.py` 的规则：

- **只增不覆盖**：本仓库已有的 key 永远优先，本地手改不会被冲掉；
- 剧情按上游 manifest 的逐话哈希对比，只下载新增/变更的话（`.sync-state.json` 记录上次同步点，
  所以日常同步只拉增量，不会每次重下 1,480 话）；
- `m_*` 逐表同样按 key 合并；`static` 由 `m_*` 派生，不要手改；
- **形状自动适配**：`ui_texts` 以上游若发布成 `{节点路径: {原文: 译文}}`，会压平成插件要的
  扁平 `{原文: 译文}`（同一原文多路径打架时取出现次数最多的那条）；`static` 若发布成
  `{表: {字段: {原文: 译文}}}`，会按表压平进对应的 `m_*`；
- 合并完必须重算 manifest，否则哈希与文件对不上（`--verify` 会报 `problems`）。

当前的三个上游：`b294`（剧情/UI 主体）、`Blackchocola`（人名与 MasterData）、
`ztztfdsf`（Android 版整合 mod，MasterData 覆盖最全）。`ztztfdsf` 的基础译文是繁体中文
译本经 OpenCC t2s 转的，字符转了但部分用词仍是港台习惯，所以导入时做一次词表收敛
（`机率→概率`、`透过→通过`、`登入→登录`，见脚本里 `fixes`）。它的剧情正文不导入：
话数与本地一致、且存在把两行日文并进一个 key 的对齐问题。

### 发布后玩家侧要做什么

**重启游戏即可，不需要清缓存。** 原因是插件每次启动都会：

1. 重新 GET `manifest/zh_Hans.json`（`names` / `ui_texts` 因缓存哈希口径差异本来就会重下）；
2. `AbyssStaticFix` 每次启动重新下载 `static/zh_Hans.json`；
3. `AbyssNovelBundle` 用 manifest 里的 MD5 校验本地分包，不一致就重下（jsDelivr 有缓存时，
   校验不过会自动回退 raw，所以不会卡在旧版本）。

只有当**换了 CDN 地址**或目录结构大改时，才需要手动删一次
`BepInEx/plugins/AbyssMod/cache/translations`。

## 6. 来源与致谢

译文合并自以下社区项目，仅供个人游戏本地化使用：

- [anosu/AbyssMod](https://github.com/anosu/AbyssMod) —— 插件与原始翻译框架
- [b2941582329-lab/dotabyss-translation](https://github.com/b2941582329-lab/dotabyss-translation) —— 剧情、UI 文本主体
- [Blackchocola/dotabyss-translation-zh_Hans](https://github.com/Blackchocola/dotabyss-translation-zh_Hans) —— 人名、MasterData 表、标题/描述/能力文本
- [liuyuns2/Dot-abyess-Lienchu-version](https://github.com/liuyuns2/Dot-abyess-Lienchu-version) / [s88037zz/dotabyss-translation](https://github.com/s88037zz/dotabyss-translation) —— 结构与参考
- [ztztfdsf/dotabyss-x-mod](https://github.com/ztztfdsf/dotabyss-x-mod) —— MasterData 全表主体（其基础译文源自 [0BlueYan0/dotabyss-translation-zh_Hant](https://github.com/0BlueYan0/dotabyss-translation-zh_Hant) 经 OpenCC 转简）

如原作者希望调整署名或下架内容，请开 issue。
