<div align="center">

# photo-darkroom

**面向跨 Agent 的端到端摄影工作流 Skill：涵盖选片、视觉参考对齐、无损 RAW 显影、胶片模拟与像素级质量验收。**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Spec: Agent Skills](https://img.shields.io/badge/Spec-agentskills.io-4c8bf5.svg)](https://agentskills.io)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](https://www.python.org/)

[English](./README.md) | **简体中文**

</div>

---

`photo-darkroom` 遵循开放的 [Agent Skills (`agentskills.io`)](https://agentskills.io) 规范，适用于 **Antigravity**、**Claude Code**、**OpenAI Codex**、**Cursor** 以及任何支持 `SKILL.md` 的代理工具。

## 工作流概览

用户可以完整跑通三阶段闭环，也可以直接跳入任意阶段。低风险步骤会自动推进，仅在高影响创意决策点（确认入围原片、开放风格/明显裁切、重度精修或最终签收）暂停请用户拍板。

```mermaid
flowchart LR
    A["阶段 1：选图 (Curate)<br/>EXIF 扫描 / 联系表 / 1:1 合焦"] --> G1{"确认入围"}
    G1 --> B["阶段 2a：对齐 (Align)<br/>水平预检 + 参考图 / A-B 小样"]
    B --> G2{"开放风格或<br/>裁切确认"}
    G2 --> C["阶段 2b：修图 (Grade)<br/>无损 RAW 显影 + 精修"]
    C --> D["阶段 3：审核 (Review)<br/>Before/After + 5 项质检（按需盲审）"]
    D --> G3{"签收与交付"}
```

## 实拍对比展示

以下 8 组均为相机 RAW（`.NEF`）原片直出与使用 `photo-darkroom` 无损调色精修后的成片对比：

<p align="center">
  <img src="./assets/before-after-showcase.jpg" alt="Photo Darkroom 原片与精修前后对比展示" width="100%" />
</p>

## 核心特性

- **原片不可变与真正无损**：绝不覆盖相机原文件；保留真正可二次编辑的配方（`.xmp`、Darktable 历史记录/样式或 Photoshop 原生调整图层与蒙版）。禁止伪分层栅格差值 PSD、禁止精修期破坏性 `flatten()`、禁止静默安装依赖包。
- **视觉对齐与几何核验**：先读取实际光照物理，重度调色前核验水平/垂直构图（`sheet --mode level` 辅助测算近水平线），默认保留原生画幅比例，并可灵活通过 2–3 个真实参考图或原片 A/B 快速试调小样对齐方向。
- **本地工具优先与弹性编排**：自动复用已安装的专业软件——Lightroom Classic、Capture One、Darktable、Photoshop，或在需要复杂局部精修时采用 Darktable 显影 + Photoshop 精修交接；脚本化 Python/OpenCV 像素处理仅在用户明确同意时兜底。
- **自适应胶片模拟**：优先复用已安装的胶片模块、`.dtstyle`/`.xmp` 预设或 `.cube` 3D LUT（如 Darktable `spektrafilm` 或 Photoshop `Color Lookup`），并以干净数码基线做对照校准。
- **像素级质检与按需盲审**：结合 `1:1` Before/After 清晰度与暗部偏色核验、5 项像素检查，支持对重点大片/重度精修按需启用干净上下文盲审，并提供 `5×20` 作品集批审打分。
- **只读 Skill + 外置双层配置**：本机工具环境（`tools.md`）与个人审美档案（`taste.md`）均保存在 `SKILL.md` 之外，确保 `git pull` 升级零冲突。
- **确定性辅助脚本**：提供零依赖元数据/XMP 脚本（`photo_meta.py`）和可选的视觉核验/交付脚本（`photo_kit.py`）。

## 快速上手

完成[安装](#安装方式)后，可在 Agent 中直接用自然语言调用：

- **完整流程**：“帮我筛选 `./raws`，给入围照片找电影/胶片调色参考，无损修图并在导出前做一次盲审。”
- **仅选片**：“扫描 `./shoot` 生成联系表，对连拍胜出候选做 `1:1` 清晰度核验，帮我列出 S/A 级保留片。”
- **仅修图对齐**：“先测一下 `DSC_0042.NEF` 的水平倾角，结合它的黄昏光线找 3 个参考方向，等我拍板后再开始调色。”
- **仅审核/打分**：“对照原始 RAW 对 `./exports` 做 5 项盲审；或者用 `5×20` 标准给整个成片文件夹打分排序。”

## 安装方式

建议在本地保留唯一一份主仓库（如 `D:\project\photo-darkroom` 或 `~/projects/photo-darkroom`），再按**项目级**或**全局级**创建链接，方便统一同步更新。

### 项目级（推荐，适合独立修图工作区）

链接到 `<workspace>/.agents/skills/photo-darkroom`，仅在该工作区内激活：

**Windows — CMD（使用 `/J` 无需管理员权限）：**

```cmd
mkdir "D:\photo-studio\.agents\skills"
mklink /J "D:\photo-studio\.agents\skills\photo-darkroom" "D:\project\photo-darkroom"
```

**Windows — PowerShell（使用 `Junction` 无需管理员权限）：**

```powershell
New-Item -ItemType Directory -Force "D:\photo-studio\.agents\skills" | Out-Null
New-Item -ItemType Junction -Path "D:\photo-studio\.agents\skills\photo-darkroom" -Target "D:\project\photo-darkroom"
```

**macOS / Linux：**

```bash
mkdir -p ~/photo-studio/.agents/skills
ln -s ~/projects/photo-darkroom ~/photo-studio/.agents/skills/photo-darkroom
```

### 全局级

**Windows — CMD：**

```cmd
mkdir "%USERPROFILE%\.gemini\config\skills" "%USERPROFILE%\.claude\skills" "%USERPROFILE%\.codex\skills"
mklink /J "%USERPROFILE%\.gemini\config\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.claude\skills\photo-darkroom" "D:\project\photo-darkroom"
mklink /J "%USERPROFILE%\.codex\skills\photo-darkroom" "D:\project\photo-darkroom"
```

**Windows — PowerShell：**

```powershell
foreach ($dir in @("$env:USERPROFILE\.gemini\config\skills", "$env:USERPROFILE\.claude\skills", "$env:USERPROFILE\.codex\skills")) {
    New-Item -ItemType Directory -Force $dir | Out-Null
    New-Item -ItemType Junction -Path "$dir\photo-darkroom" -Target "D:\project\photo-darkroom"
}
```

**macOS / Linux：**

```bash
ln -s ~/projects/photo-darkroom ~/.gemini/config/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.claude/skills/photo-darkroom
ln -s ~/projects/photo-darkroom ~/.codex/skills/photo-darkroom
```

## 仓库结构

```text
photo-darkroom/
├── README.md                       # 默认说明文档（英文）
├── README.zh-CN.md                 # 中文说明文档（简体中文）
├── SKILL.md                        # 只读三阶段编排与硬不变量
├── LICENSE                         # MIT 许可证
├── .gitattributes                  # 跨平台统一 LF 换行符
├── assets/
│   └── before-after-showcase.jpg   # 实拍 RAW 与精修前后对比宣传图
├── references/                     # 按阶段按需加载的参考规范
│   ├── curation-taste.md           # 题材自适应选片标准与 5x20 评分
│   ├── reference-sources.md        # 视觉对齐策略与精选开放参考源
│   ├── tool-backends.md            # 主流后端避坑点、胶片模拟与去杂物边界
│   └── config.md                   # 外置 tools.md / taste.md 规则与模板
├── scripts/
│   ├── _raw_common.py              # 共享纯标准库 TIFF/EXIF 解析与常量
│   ├── photo_meta.py               # 纯标准库 EXIF 扫描、安全收集与 XMP 读写合并
│   └── photo_kit.py                # 预览提取、1:1 检查、联系表/对比/网格/水平仪与交付
└── tests/
    └── test_scripts.py             # 端到端 CLI 回归测试集（unittest）
```

## 持久化配置（`tools.md` 与 `taste.md`）

`SKILL.md` 始终保持只读。本地配置与单张临时产物存放在外部双层目录中：

```text
~/.config/photo-darkroom/     # 全局用户默认配置（全局安装）
├── tools.md                  # 编辑器/MCP、胶片/去杂物工具、搜索路径与目录
└── taste.md                  # 硬性避雷、默认偏好、题材笔记与黄金锚点

<workspace>/.photo-darkroom/  # 项目级安装或客户覆盖层
├── tools.md
├── taste.md
└── _work/<stem>/             # 自动清理的单张中间产物目录
```

加载顺序为：先加载全局配置，再由项目级文件覆盖对应条目。

## 可选辅助脚本

辅助脚本需 **Python 3.9+**，请始终相对于 `<skill_dir>/scripts/` 路径调用。

### `scripts/photo_meta.py`（零第三方依赖）

```bash
# 扫描 EXIF 元数据、RAW/JPG 配对、连拍分组与场景聚类
python scripts/photo_meta.py scan ./raws --burst-sec 3 --scene-min 15

# 安全复制入选原片（及同名 .xmp），绝不修改原文件
python scripts/photo_meta.py collect --src ./raws --out ./selected --names DSC_001,DSC_002 --prefer-raw

# 读取或无损合并写入 Adobe .xmp 分级与 CRS 参数
python scripts/photo_meta.py xmp write ./selected/DSC_001.NEF --tier S --exposure +0.3
python scripts/photo_meta.py xmp read ./selected
```

### `scripts/photo_kit.py`

`preview` 仅依赖 Python 标准库（支持 `.NEF`、`.ARW`、`.CR2`、`.DNG` 等 TIFF 结构 RAW）；`inspect`、`sheet` 和 `deliver` 需安装 `Pillow`（以及用于快速锐度、倾角估算与分位数统计的 `numpy`）。

```bash
# 从 RAW 中提取内嵌相机 JPEG 预览图
python scripts/photo_kit.py preview ./raws --out ./_previews --max-size 1600

# 生成 1:1 清晰度、曝光、暗部偏色及 Before/After 核验卡（请传入全分辨率/RAW）
python scripts/photo_kit.py inspect ./exports/IMG_001.jpg --out ./_inspect --compare ./raws/IMG_001.NEF

# 生成联系表、2x2 情绪板拼图、10% 裁切网格或水平倾角辅助线
python scripts/photo_kit.py sheet ./_previews --out ./_work/contact.jpg --mode contact --cols 4
python scripts/photo_kit.py sheet orig.jpg ref1.jpg ref2.jpg ref3.jpg --out ./_work/moodboard.jpg --mode compare --cols 2
python scripts/photo_kit.py sheet hero.jpg --out ./_work/grid.jpg --mode grid
python scripts/photo_kit.py sheet hero.NEF --out ./_work/level.jpg --mode level

# 导出色彩管理 sRGB、剔除 GPS 且附带 QA 统计的交付成片（quality >= 95 自动 4:4:4）
python scripts/photo_kit.py deliver ./exports --out ./delivery --max-size 2048 --max-mb 5 --sharpen
```

任意子命令均可运行 `--help` 查看完整参数说明。

## 环境要求与兼容性

| 组件 | 要求 |
| :--- | :--- |
| Agent 宿主 | 任意支持 `SKILL.md` 的代理（Antigravity、Claude Code、Codex、Cursor 等） |
| 修图后端 | Photoshop、Lightroom Classic、Capture One、Darktable 或独立 SpektraFilm |
| `photo_meta.py` | Python 3.9+（仅标准库） |
| `photo_kit.py` | Python 3.9+；`inspect`、`sheet`、`deliver` 需要 `Pillow` 与 `numpy` |

## 参与贡献

欢迎提交 Issue 与 Pull Request。请保持 `LF` 换行符（由 `.gitattributes` 统一约束），不要向 `SKILL.md` 写入本机路径或个人审美规则，并在修改脚本后运行 `python -m unittest discover -s tests` 完成回归验证。

## 许可证

本项目基于 [MIT 许可证](./LICENSE) 开源。
