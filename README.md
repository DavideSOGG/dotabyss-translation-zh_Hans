# dotabyss-translation-zh_Hans

《ドットアビスX》AbyssMod 简体中文（`zh_Hans`）翻译资源，社区译文的合并整理版。

- 剧情 1,480 话 / 65,000+ 条对照
- UI 文本 16,310 条、人名 758 条
- MasterData 149 张表（插件映射的 127 张全覆盖）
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

## 5. 来源与致谢

译文合并自以下社区项目，仅供个人游戏本地化使用：

- [anosu/AbyssMod](https://github.com/anosu/AbyssMod) —— 插件与原始翻译框架
- [b2941582329-lab/dotabyss-translation](https://github.com/b2941582329-lab/dotabyss-translation) —— 剧情、UI 文本主体
- [Blackchocola/dotabyss-translation-zh_Hans](https://github.com/Blackchocola/dotabyss-translation-zh_Hans) —— 人名、MasterData 表、标题/描述/能力文本
- [liuyuns2/Dot-abyess-Lienchu-version](https://github.com/liuyuns2/Dot-abyess-Lienchu-version) / [s88037zz/dotabyss-translation](https://github.com/s88037zz/dotabyss-translation) —— 结构与参考

如原作者希望调整署名或下架内容，请开 issue。
