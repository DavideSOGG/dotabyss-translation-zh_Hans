# 来源、版权与下架政策

本仓库是《ドットアビスX》AbyssMod 简体中文（`zh_Hans`）**译文的合并镜像**，不含游戏本体、
不含插件二进制。仓库里的译文来自下面这些社区项目，按钮替换图来自 `b294`，其余文本与美术的
原始权利属于游戏权利方。

## 1. 各来源的许可状态（2026-12 核对）

逐个查过：这些仓库**都没有 `LICENSE` 文件，README 里也没有任何授权/许可声明**。按著作权法，
没有明确许可即默认「保留所有权利（All rights reserved）」。因此本仓库**不能、也没有**对这些
译文再授权。

| 项目 | 用在本仓库的哪部分 | 许可状态 |
|---|---|---|
| [b2941582329-lab/dotabyss-translation](https://github.com/b2941582329-lab/dotabyss-translation) | 剧情正文主体、`ui_texts` 主体、人名、部分 `m_*` / `static`；`translations/replacements/` 下 8 张按钮图（与本仓库逐字节相同） | 无 LICENSE、无声明 |
| [Blackchocola/dotabyss-translation-zh_Hans](https://github.com/Blackchocola/dotabyss-translation-zh_Hans) | 人名、`m_*` MasterData 表、`titles` / `descriptions` / `ability_descriptions` | 无 LICENSE、无声明 |
| [ztztfdsf/dotabyss-x-mod](https://github.com/ztztfdsf/dotabyss-x-mod) | `m_*` 表的大幅增补（+5 张表 / +9,721 条）、`ui_texts` 增补、人名增补；其基础译文来自繁中镜像经 OpenCC 转简 | 无 LICENSE、无声明 |
| [0BlueYan0/dotabyss-translation-zh_Hant](https://github.com/0BlueYan0/dotabyss-translation-zh_Hant) | 经由 `ztztfdsf` 间接使用（繁体底本） | 无 LICENSE、无声明 |
| [liuyuns2/Dot-abyess-Lienchu-version](https://github.com/liuyuns2/Dot-abyess-Lienchu-version)、[s88037zz/dotabyss-translation](https://github.com/s88037zz/dotabyss-translation) | **仅参考目录结构与哈希口径**，未复制其文本 | 无 LICENSE、无声明 |
| [s88037zz/AbyssMod](https://github.com/s88037zz/AbyssMod) | 仅阅读其加载逻辑以确认数据形状，**未复制代码** | MIT（`Copyright (c) 2026 Jitsu`，基于 anosu/AbyssMod v1.0.4） |
| [anosu/AbyssMod](https://github.com/anosu/AbyssMod) | 原始插件与原始汉化的鼻祖，本仓库不含其任何二进制 | 未声明 |
| 游戏本体文本与美术 | 译文是对日文原文的演绎；按钮图是对游戏 UI 图的改图；日文原文作为查表键保留 | © EXNOA LLC / FANZAGAMES |

## 2. 本仓库自己给出的许可

- `tools/`、`.github/` 下的**代码和脚本**：MIT，见 [`LICENSE`](LICENSE)。
- `translations/` 下的**译文数据**：**不由本仓库授权**。它仍然属于上面各项目的作者以及游戏权利
  方；要再分发或商用，请直接联系原作者与权利方。
- `translations/replacements/*.png`：游戏 UI 美术的汉化改图，同样属于游戏权利方。

### 插件（不在本仓库内）

翻译插件本体由 Jitsu 开发，代码以 **MIT** 发布（`Copyright (c) 2026 Jitsu`，源自
[anosu/AbyssMod](https://github.com/anosu/AbyssMod) v1.0.4；当前社群源码见
[s88037zz/AbyssMod](https://github.com/s88037zz/AbyssMod)）。本仓库**不含、也不分发**任何插件
二进制，玩家自行从插件作者的发布处获取。

> MIT 对再分发只有一个实质要求：随包附带版权声明与许可全文（允许修改、允许闭源分发，但不允许
> 抹掉声明）。所以如果基于它打了补丁（如 `2.1.0_fix` 这类修正版）再发布给别人，包里应当带上
> Jitsu 的 MIT 声明——那是**封包发布方**的义务；仅自己使用、不对外分发则没有这个要求。

## 3. 使用范围

本项目**非官方、非商业**：不收费、无广告、无引流、不含付费内容，仅供个人把游戏界面换成中文
的本地化用途。请通过正版渠道获取游戏本体。

## 4. 异议与下架

任何作者或权利方如果认为本仓库的收录方式有问题（署名方式、收录范围、或希望整体下架），
直接在本仓库开 issue 说明即可。确认后会：

1. 删除对应来源的内容（或整仓下架）；
2. 同步重算 `manifest` / `static` / 剧情分包，保证剩下的数据仍然可用；
3. 在提交信息与本文档里记录处理结果。

## 5. 为什么采用「合并镜像」而不是直接指向上游

插件的 CDN 只能有一个地址，而三家上游各自覆盖不同部分（b294 的剧情、Blackchocola 的
MasterData、ztztfdsf 的全表增补），且都没有提供合并版。本仓库做的就是把它们按插件的格式合成
一份、并记录每条的来源与差异（见 README §5 的同步规则）。如果任何上游愿意直接提供合并版，
本仓库可以退化成一个纯指针。
