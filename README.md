# dotabyss-translation-zh_Hans

《ドットアビスX》AbyssMod 简体中文（`zh_Hans`）翻译资源，社区译文的合并整理版。

- 剧情 1,480 话 / 66,000+ 条对照
- UI 文本 17,154 条、人名 772 条
- MasterData 154 张表 / 20,315 条（插件映射的 127 张全覆盖）
- 同时提供 `static/` 整包与 `m_*` 逐表两套形态，**两条插件路线都能读**

本仓库只包含文本资源，不含任何游戏本体文件。

> **许可**：`tools/`、`.github/` 的代码是 MIT（[`LICENSE`](LICENSE)）；`translations/` 的译文
> **不由本仓库授权**——上游几家都没有声明许可，默认「保留所有权利」，本仓库只署名、不收费、
> 可下架。详见 [`NOTICE.md`](NOTICE.md)。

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
  fix_vocab.py                   繁体字 / 港台用词收敛
  ui_fit.py                      短标签宽度保护（个别 key 保留原文）
  check_markup.py                花括号 / 颜色标签 / 占位符体检
  repair_dialog.py               修标题简介错位与错位的花括号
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
python tools/sync_upstream.py --overwrite --only Blackchocola  # 定向用某一上游覆盖（慎用）
python tools/fix_vocab.py --root .       # 繁体字 / 港台用词收敛
python tools/ui_fit.py --root .          # 短标签宽度保护（见下）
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
- 合并完必须重算 manifest，否则哈希与文件对不上（`--verify` 会报 `problems`）；
- 导入后跑一次 `tools/fix_vocab.py`，把上游带进来的繁体字（`阿德爾海德`、`砲塔`、`標題`）
  和港台用词（`透过`、`机率`、`登入`）收敛成大陆写法；`m_ng_words` 跳过（它的"译文"
  就是日文关键词本身，`static` 里的同一张表也跳过）；
- 同一个脚本还用 `KEY_OVERRIDES` 钉住几个 key 的用词：有个上游把 `絆` 译成「好感度」，
  仓库其余 45 条都是「羁绊」，这 11 条以表为准。用 key 而不是词表，是因为正文里的
  「好感」是另一个词。`python tools/fix_vocab.py --root . --check` 供 CI 校验。

当前的三个上游：`b294`（剧情/UI 主体）、`Blackchocola`（人名与 MasterData）、
`ztztfdsf`（Android 版整合 mod，MasterData 覆盖最全）。`ztztfdsf` 的基础译文是繁体中文
译本经 OpenCC t2s 转的，字符转了但部分用词仍是港台习惯，所以导入时做一次词表收敛
（`机率→概率`、`透过→通过`、`登入→登录`，见脚本里 `fixes`）。它的剧情正文不导入：
话数与本地一致、且存在把两行日文并进一个 key 的对齐问题。

### 短标签：宁可不翻，也不让它折行

有些标签画在一个按下日文原串量好的框里，文字比框宽时 Unity 会自己折行。`Lv` 大约
1 em，`等级` 是 2 em，于是编队界面的等级标签折成「等」「级」两行，这一行里的等级数字
也被挤得放不下三位数，跟着一起折。

`tools/ui_fit.py` 用一张短表管住这类 key：表里的 key 译文固定等于原文。

```bash
python tools/ui_fit.py --root .            # 应用规则
python tools/ui_fit.py --root . --check    # CI 守卫，被改回译文就报错
python tools/ui_fit.py --root . --report   # 列出其它疑似超宽的短串（只提示，不改）
```

`羁绊Lv`、`同步Lv`、`玩家Lv` 这些本来就含 Latin 的串不受影响，也不在表里。要加一条，
在 `KEEP_ORIGINAL` 里写一行即可；不确定哪些短串可疑时先跑 `--report`，它把译文宽度
接近原文两倍的条目列出来，再人工判断。

### 落地到游戏里查残留

插件有个收集器（`Collector/CollectText`，默认开着），把游戏里没匹配到译文的原文
按类别写进 `BepInEx/plugins/AbyssMod/dump/*_raw.json`。正常玩一遍，这些文件就是
"还漏了什么"的清单；和 `translations/` 对一遍，只留真缺的（启动早期抓到的多是误报）。

`tools/check_markup.py` 是这个清单的上游保险：花括号、`{[槽位]}`、`<color>` 是否
配对，占位符有没有被译丢。译文里把 `{0}` 写成实际数字（`01天08小时32分`）也会被它
抓出来，这类句子进游戏只会显示那一次的值。

`tools/absorb_dump.py` 直接吃这份清单：认识形状的（`「<标题>」<br>を再生します。…`、
抽卡确认框、`Rank4 普通 <道具>`、`<日期>に解放` 等）自动补译，捕获到的部分原样保留；
形状未知的打印出来等人工翻，含假名的半成品一律不写入。

```bash
python tools/absorb_dump.py --root . \
    --dump "F:\...\dotabyss_x_cl\BepInEx\plugins\AbyssMod\dump"
python tools/fix_vocab.py --root .        # 新补的句子也过一遍用词收敛
python tools/build_manifest.py --root .
```

插件匹配整串，但它的模板匹配会把数字换成 `{0}`、`{1}` 再查一次表。所以"固定句框 + 变量"
这类拼接可以预生成：`「诺瓦露的鼓舞」の最大Lvが10に上昇！` 规范化成
`「诺瓦露的鼓舞」の最大Lvが{0}に上昇！`，数字怎么变都能命中。变量是"已经译好的名字"时
（`热波之灾厄に出撃します。`），按名字表逐行各生成一条即可，名字分别取自
`m_character_abilities` 和 `m_disaster_bosses`；日期 `{0}年{1}月{2}日{3}:{4}に解放`、
活动期间 `{0}/{1}/{2} ～ {3}/{4}/{5} {6}:{7}まで` 各一条覆盖全部时间。
`tools/gen_composed_templates.py` 负责这些，跑在 CI 里，新角色、新能力、新灾厄上线时
不用再等 dump。

句框里既有自由文本又没数字的覆盖不了：`「<标题>」<br>を再生します。よろしいですか？`
里标题一变，规范化后的键就跟着变，所以这类只能靠 `absorb_dump.py` 一条条补，或者等插件
支持占位匹配。

周期性活动的解锁提示（`「シュリ模擬戦 Lv65」が解放されました`）是**故意不补**的：每期换角色、
换等级，名字一次性，补下去填不完，而且每条字符串只会出现一次。这类留在 dump 里当噪音即可；
真正会反复出现的（剧情回放确认、能力上限、灾厄出击）都在上面两条覆盖范围内。

### 插件打不到的表

插件内置的 `master_mapping.json` 只覆盖 128 张 MasterData 表，本仓库翻了 154 张。
差出来的 26 张正好是支线界面用的（`MSideStoryStages`、`MSideStoryTopCharacters`、
`MNovelSideStories`、活动/训练关卡、 coaching 提示），所以光有译文也不会显示。
`tools/mirror_unpatched.py` 把这些表的行镜像进 `ui_texts`，而 `ui_texts` 是插件对
任意界面文字都会套用的表，等于绕过打表限制。已在 `manifest.yml`、`sync.yml` 里各跑一次。

### 会不会把已有译文改坏？

**不会。** 三个上游更新节奏各不相同，但写路径只有三条，且都是"合并"而不是"覆盖"：

| 写什么 | 规则 |
|---|---|
| `novels/<话>/`、各扁平表、`m_*` | 逐 key 合并，**本地已有的 key 一律不动**；上游删掉/改名的 key 也不会删本地 |
| 空值 / 纯空白 | 直接丢弃，不会用空串覆盖已有译文 |
| `static/`、`manifest/`、`novels_*_all` | 纯派生，每次从 `m_*` 与源重算，不承载手工内容 |
| `.sync-state.json` | 上游 manifest 拉取失败时**不写**，避免把增量基线清空 |

三点保护性设计：

1. `--overwrite` 必须同时给 `--only <上游名>`，否则直接报错退出——不存在"一次性用所有上游
   覆盖全部译文"的用法，避免后跑的上游把前面的译文悄悄顶掉；
2. `tools/test_sync_safety.py` 把上面这些规则写成了断言，**每次 CI（含每周自动同步）都先跑它**，
   有任何一条被改动就红；
3. 实测：把 `.sync-state.json` 里的上游哈希全部毒化（强制重下重合并）、同时在 `m_items`、
   `ui_texts`、某话剧情里各手改一条译文，再跑一次全量同步 → 手改三条全部保留，
   **0 个文件发生变化**。

代价也要说清楚：因为"本地永远优先"，**上游之后的修正不会自动跟进来**（只会补新增条目）。
要吸收某个上游的新译文，就定向覆盖它，先预览再执行：

```bash
python tools/sync_upstream.py --dry-run --overwrite --only Blackchocola   # 看会改多少条
python tools/sync_upstream.py --overwrite --only Blackchocola            # 真的覆盖
git diff --stat && git diff -- translations/ | head                     # 逐条看，不满意就 git checkout
```

上游优先级就等于脚本里 `SOURCES` 的顺序（`b294` → `Blackchocola` → `ztztfdsf`）：同一个 key
被多个上游同时提供时，**排在前面的赢**，且一旦赢过就固定下来，不会因为上游后更新而换人。

### 什么时候同步：等上游真的发布，不猜版本号

两条理由，都是实践里踩出来的：

1. **本机版本没用**。游戏是手动更新的，你更新得早不代表社区包跟上了——社区通常要隔几个小时才
   重新封包发 Release。那一刻去拉，多半还拿不到新译文，白跑一趟。
2. **版本号不可预测**。可能是 `1.18.1` 这种小修，可能是 `1.19.0` 正常迭代，也可能内容/UI 大改
   直接跳版（历史上出现过 `1.1.0` → `1.13.0`）。所以脚本里**没有任何版本大小比较**，只看
   "变没变"。

检测的是上游的**发布动作**本身：

| 指纹 | 来源 |
|---|---|
| 汉化包 | `https://api.ntr.best/modding/android/mod/dotabyss` 的 `file_md5`（[release.ntr.best/mod/dotabyss](https://release.ntr.best/mod/dotabyss) 页面渲染的就是这份 JSON）+ `version` 只作展示 |
| 每个译文仓库 | 各自 `translations/` 路径下最新提交的 SHA（GitHub API）+ `manifest/zh_Hans.json` 的 sha256 |

```bash
python tools/check_upstream.py            # 有没有新发布（退出码 0 无 / 2 有 / 1 探测失败）
python tools/check_upstream.py --report   # + 只对变化的上游跑一次吸收预览
python tools/check_upstream.py --accept   # 同步/确认完之后推进基线
```

`--report` 的输出举例（只统计、不写文件）：

```
  ztztfdsf       新增 0 条 / 会覆盖 75 条
```

基线存在 `.upstream-state.json`。CI 里的 `upstream-watch` 每 6 小时探一次：**只有真的出现新发布
才会开 issue**（每个发布一个 issue，标题带指纹，同一个发布重复检测不会刷屏），**从不改译文、
也不自动推进基线**——否则这条提醒会被自己消掉。

> 注意这两件事是分工的：每周的 `sync-upstream` 已经把**新增**条目自动收进来了；`upstream-watch`
> 提醒的是"该看一眼要不要定向吸收"（即覆盖已有译文的那些差异）。
>
> GitHub 会在公开仓库连续 60 天没有提交后自动停用定时任务（会发邮件）。收到这类邮件时在
> Actions 页重新启用即可，也可以随时在本地手动跑一次 `check_upstream.py`。

### 发布后玩家侧要做什么

### 发布后玩家侧要做什么

**重启游戏即可，不需要清缓存。** 原因是插件每次启动都会：

1. 重新 GET `manifest/zh_Hans.json`（`names` / `ui_texts` 因缓存哈希口径差异本来就会重下）；
2. `AbyssStaticFix` 每次启动重新下载 `static/zh_Hans.json`；
3. `AbyssNovelBundle` 用 manifest 里的 MD5 校验本地分包，不一致就重下（jsDelivr 有缓存时，
   校验不过会自动回退 raw，所以不会卡在旧版本）。

只有当**换了 CDN 地址**或目录结构大改时，才需要手动删一次
`BepInEx/plugins/AbyssMod/cache/translations`。

## 6. 来源、许可与版权

**代码与译文分开看**（详见 [`NOTICE.md`](NOTICE.md)）：

- `tools/`、`.github/` 的代码与脚本：**MIT**，见 [`LICENSE`](LICENSE)；
- `translations/` 的译文数据：**本仓库不授权**。它属于各上游作者和游戏权利方，MIT 不覆盖它。

译文合并自以下社区项目，仅供个人游戏本地化使用：

- [anosu/AbyssMod](https://github.com/anosu/AbyssMod) —— 插件与原始翻译框架（本仓库不含其二进制）
- [b2941582329-lab/dotabyss-translation](https://github.com/b2941582329-lab/dotabyss-translation) —— 剧情、UI 文本主体，以及 `replacements/` 下 8 张按钮改图
- [Blackchocola/dotabyss-translation-zh_Hans](https://github.com/Blackchocola/dotabyss-translation-zh_Hans) —— 人名、MasterData 表、标题/描述/能力文本
- [ztztfdsf/dotabyss-x-mod](https://github.com/ztztfdsf/dotabyss-x-mod) —— MasterData 全表主体（其基础译文源自 [0BlueYan0/dotabyss-translation-zh_Hant](https://github.com/0BlueYan0/dotabyss-translation-zh_Hant) 经 OpenCC 转简）
- [liuyuns2/Dot-abyess-Lienchu-version](https://github.com/liuyuns2/Dot-abyess-Lienchu-version) / [s88037zz/dotabyss-translation](https://github.com/s88037zz/dotabyss-translation) —— 结构与参考（未复制文本）

**许可状态提醒**：以上译文仓库目前都**没有 `LICENSE` 文件、README 里也没有任何授权声明**，
按默认规则属于「保留所有权利」。所以本仓库对外只做**署名 + 非商业 + 可下架**，不宣称拥有这些
译文的授权。游戏文本与美术的权利属于 © EXNOA LLC / FANZAGAMES。

如原作者希望调整署名或下架内容，请开 issue，见 [`NOTICE.md`](NOTICE.md) §4。
