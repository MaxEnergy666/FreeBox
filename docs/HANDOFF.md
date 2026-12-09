# FreeBox 交接

更新于 2026-12-09。工作区为 `D:\Desktop\FreeBox`，主分支为 `main`，GitHub 仓库为 `MaxEnergy666/FreeBox`。以当前文件和 Git 状态为准。 [仓库](https://github.com/MaxEnergy666/FreeBox)

## 先读这些文件

- [开发约定](../AGENTS.md) 规定每轮的开发、验收和提交方式。
- [PRD](PRD.md) 是功能范围、优先级和验收标准的原始依据。
- [路线图](ROADMAP.md) 和 [进度记录](PROGRESS.md) 记录已完成事项和下一步。
- [架构](ARCHITECTURE.md) 和 [第三方声明](../THIRD_PARTY_NOTICES.md) 记录重要选型和分发条件。

产品必须免费、开源、离线。文件不上传，原件和已有输出默认保留。Windows 完整包要自带运行组件。文档转换要禁止宏执行和外部链接更新。已有授权允许同步代码及文档到上述仓库。每轮验收后写清提交、推送并核对仓库记录。

## 当前交接点

下一项是**调整桌面前端内容**，具体页面、文案和布局以用户在新对话提供的要求为准。当前界面基线是 `8ed52b7` 的桌面改版，清理和验收记录截至 `c4a060e`。这轮整理交接，桌面界面沿用该基线。 [界面改版](PROGRESS.md#2026-12-09--桌面界面改版) · [交接复查](PROGRESS.md#2026-12-09--前端调整交接)

要直接查看当前界面，双击 `D:\Desktop\FreeBox\.work\ui-refresh\candidate-final\dist\FreeBox\FreeBox.exe`。从源码查看修改效果，可在项目根目录用现有环境运行 `.\.work\first-release\compat-venv\Scripts\python.exe -m freebox`。README 的[首页截图](images/v0.2.3-refresh-home.png)可用于改版前后对照。

## 已有功能与验收

当前版本为开发预览 `0.2.3`，已进入首发前集中验收。首页原型中的 11 张首发工具卡片均已实现，PDF 拆分与提取共用一个入口。图片格式转换和尺寸调整继续随首发提供。最新候选包加入默认保存位置、键盘搜索和缩放下的滚动。音频转文字安排在首发后。 [首发范围](PRD.md#30-首发范围) · [首发前实测](PROGRESS.md#2026-12-07--识别兼容修复与整包复验)

| 版本 | 已实现和实测 |
|---|---|
| 0.2.0 | Word 转 PDF 和 PDF 合并。干净 Windows 11 沙盒断网验收便携版与安装版，两种包的输出逐页比对通过。 |
| 0.2.1 | PDF 拆分和提取。Windows 11 断网沙盒验证两种包、结果顺序与卸载。 |
| 0.2.2 | 图片格式转换和尺寸调整。82 项测试通过，断网沙盒由便携版实测格式转换、安装版实测批量缩放和卸载。 |
| 0.2.3 | 图片压缩。96 项测试通过。便携版在断网沙盒测试质量模式和批量异常，安装版测试 100 KB 目标，保留尺寸时显示未达目标，允许缩小后生成可打开的 99,596 字节图片。卸载通过。 |
| 0.2.3 之后（新预览包） | 二维码生成。108 项测试通过。源码窗口导出中文、英文和带参数网址 PNG，OpenCV 独立扫码逐字一致；中文空格路径、空白与超长输入和同名保护通过。新预览包的断网沙盒中再次由便携版生成，独立扫码核对一致。 [实测](PROGRESS.md#2026-12-06--二维码生成) |
| 0.2.3 之后（新预览包） | Excel 转 CSV。118 项测试通过。真实窗口导出多工作表 CSV，中文空格路径、特殊字符、公式缓存说明、损坏文件和同名保护通过。重建便携版与安装版；断网沙盒验证二维码、Excel、Word、PDF 合并和图片转换，安装版启动、安装位置和卸载通过。 [实测](PROGRESS.md#2026-12-06--excel-转-csv-与断网沙盒验收) |
| 0.2.3 之后（新预览包） | 批量重命名。136 项测试通过。最终便携版和安装版分开在断网沙盒验证前缀、后缀、编号、替换、预览、取消和执行中的同名保护，共复核 28 份文件。安装与卸载通过。本机确认小窗侧栏可滚动。 [实测](PROGRESS.md#2026-12-06--批量重命名与断网沙盒验收) |
| 0.2.3 之后（新预览包） | PDF 压缩。148 项测试通过。两种最终预览包在 Windows 11 断网沙盒共复核八份输出，覆盖三档压缩、可选文字、签名值、密码保护、损坏、同名保护和取消。安装与卸载通过。 [实测](PROGRESS.md#2026-12-07--pdf-压缩与断网沙盒验收) |
| 0.2.3 之后（新预览包） | 证件照裁剪。161 项测试通过。两种包在 Windows 11 断网沙盒共复核六份 JPG，逐一检查像素尺寸、底色、文件大小和原件保留。异常与取消通过，安装和卸载保留导出文件。 [实测](PROGRESS.md#2026-12-07--证件照裁剪与断网沙盒验收) |
| 0.2.3 之后（新预览包） | 图片转文字。169 项测试通过。两种包各在干净 Windows 11 沙盒断网首用，复核了中英文文字及行序、复制、TXT 保存、同名保护、空白、损坏与取消。安装版卸载后保留导出文件。 [实测](PROGRESS.md#2026-12-07--图片转文字与断网沙盒验收) |
| 0.2.3 之后（新预览包） | 图片去背景。174 项测试通过。两种包均通过干净 Windows 11 断网首用，核对四份人物及物品透明 PNG、原尺寸、同名保护、失败提示、取消和卸载。 [实测](PROGRESS.md#2026-12-07--图片去背景与断网沙盒验收) |

0.2.3 两种原包已在同一个干净 Windows 11 断网沙盒内集中验收当时已实现的七项操作。两种包各导出 21 份可重新打开的文件，均验证了异常输入、中文空格路径、同名保护与取消。安装版为当前用户安装，卸载通过。 [集中验收记录](PROGRESS.md)

Windows 11 另用普通账户复验 0.2.2 升级 0.2.3、0.2.3 全新安装和卸载，保留安装位置、桌面快捷方式选项及用户文件。含自动宏和外部链接的四份 Word 样张验证了转换默认不执行宏和不更新外部链接。测试副本触发了 Windows 的未知发布者提示。 [专项复验记录](PROGRESS.md#2026-12-06--首发前专项复验)

Windows 10 Enterprise 22H2 x64 在干净断网系统验收了两种 0.2.3 修复包，七项工具各跑一遍，共核对 42 份新文件和 46 页 PDF。便携包完整解压后正常启动。安装版卸载后保留了验证文件。独立测试盘验证了空间不足时的提示、清理和重试。 [Windows 10 实测](PROGRESS.md#2026-12-06--windows-10-断网集中验收)

开发机是 Windows 11 Pro 23H2 x64。用户已启用 Windows 沙盒并重启，实测沙盒为 Windows 11 Enterprise 22H2 x64。以带 `<Networking>Disable</Networking>` 的配置启动，每次只映射测试所需的合成样张和包，以及独立的验收目录。以前的逐项验收范围见[进度记录](PROGRESS.md)。

## 本机复验和构建

在同一台电脑用 CodeBuddy IDE 的「打开文件夹」选择 `D:\Desktop\FreeBox`，打开项目对话并粘贴本文末尾的接续提示。这样可以使用当前工作区里已有的 `.venv`、LibreOffice、Tesseract、图片去背景模型、安装包和本机验收记录。另行克隆时，按 README 准备 Python 3.12、随包组件和安装包构建工具。 [CodeBuddy 快速开始](https://www.codebuddy.ai/docs/zh/ide/Getting-Started/Quickstart) · [构建说明](../README.md#从源码开发)

```powershell
git status --short --branch
git log -5 --oneline
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts/build_windows.py --installer
```

改版本号后，先按 README 重新安装本项目，再构建。构建后的本机交付位于 `dist`，包括 `FreeBox-Setup-x64.exe`、`FreeBox-Portable-x64.zip` 和 `SHA256SUMS.txt`。0.2.3 原包的实际校验值如下。

| 文件 | SHA-256 |
|---|---|
| 安装包 | `3a5abe5ad072e58a869c76919624b3b046d65bda7cc1afe9a6b8f2bc0902ab31` |
| 便携包 | `8cb249b33541806b9714671db31f7533606b2296399011ee14ab713fc2520050` |

包含二维码生成和 Excel 转 CSV 的 0.2.3 预览包继续保留在 `dist`。更早的 0.2.3 原包已按用户批准的清理删除，历史校验值仍保留在上方表格。

| 文件 | SHA-256 |
|---|---|
| 安装包 | `9a3079763c05cf479cfa3a8d7522629d2c6ac9536078ed7d312f25129e699932` |
| 便携包 | `9e9e7074959ac462404735f54200b024505ab36407211f795b52758712c5599d` |

本机按用户批准清理历史大文件后的记录见 `.work/cleanup-approved-20261206.txt`。保留了当前包、所有 evidence/attempt、源码、构建环境和许可证材料；历史虚拟机、旧完整构建、重复包副本和构建中间目录已删除。

补齐第三方声明后的 0.2.3 历史复验包已按用户批准的清理删除。两种复验包当时在断网 Windows 11 沙盒中打开，核对了 16 份声明和许可证，安装版卸载通过。结论和校验值保留在 `.work/release-qa/evidence/notice-build-verified.json`。

保存权限修复后的 0.2.3 历史包已按用户批准的清理删除，校验值见 `.work/release-qa/evidence/storage-final-build-verified.json`。Windows 11 的实际操作、启动及卸载记录在 `.work/release-qa/evidence/win11-storage-final/`。

Windows 10 复验记录在 `.work/release-qa/evidence/win10-22h2-resume-whpx/`，两种包的输出比对记录在 `.work/release-qa/evidence/win10-22h2-verified/`。原虚拟机、测试盘镜像和测试系统 ISO 已按用户批准的清理删除；结论、截图和导出文件仍在 evidence 中。

各轮实测的脚本、配置和 evidence 保留在 `.work/sandbox-v020` 至 `.work/sandbox-v023` 及 `.work/p0-v023`，其中重复的安装包与便携包副本已按用户批准的清理删除；需要复跑时可用保留的脚本重新准备 payload。图片压缩专项的沙盒证据在 `.work/sandbox-v023/evidence`，本机合成样张及界面检查在 `.work/第五轮 验收`。这些本机材料、用户输入和密钥不进入 Git。

P0 集中验收留在 `.work/p0-v023/attempt-03/`。优先看 `verification.json`、`events.jsonl` 和两种包各自的截图和导出文件。复验可以用 `.work/p0-v023/prepare_stress.py` 和 `prepare.py` 准备样张与断网配置，给 `prepare.py` 传入新的验收目录名。沙盒完成后用 `verify.py` 和同一个目录名重新核对输出。

首发前专项复验留在 `.work/release-qa/evidence/`。用 `win11-upgrade-03/upgrade-events.jsonl` 检查安装，`win11-word-01/word-verified.json` 对照 Word 输出，`win11-warning-04/screen-5.png` 查看下载标记触发的提示。对应源码归档位于 `.work/release-qa/downloads/`。

图片工具复用 `src/freebox/ui/pages/image.py` 的文件列表、后台批处理和保存方式。图片压缩的处理代码在 `src/freebox/tools/image/compression.py`，压缩设置界面在 `src/freebox/ui/pages/compression.py`。对应测试为 `tests/test_image_compression.py` 与 `tests/test_compression_window.py`。

二维码生成的核心代码在 `src/freebox/tools/text/qrcode.py`，预览、保存和后台任务界面在 `src/freebox/ui/pages/qrcode.py`。真实窗口流程和独立扫码材料在 `.work/qrcode-acceptance/`。本机验收额外安装了 OpenCV，应用运行只依赖 `qrcode==8.2` 及其已有的 colorama 传递依赖。

Excel 转 CSV 的核心代码在 `src/freebox/tools/file/excel_to_csv.py`，工作表选择与后台导出界面在 `src/freebox/ui/pages/excel_to_csv.py`。应用依赖 `openpyxl==3.1.5` 及传递依赖 `et-xmlfile==2.0.0`。本机窗口材料在 `.work/excel-acceptance/`；断网沙盒汇总、便携版结果与安装版记录在 `.work/excel-sandbox/verification.json`、`.work/excel-sandbox/attempt-02/` 和 `.work/excel-sandbox-installed/attempt-04/`。OpenCV 只用于本机验收。当前完整包随图片去背景功能附带 NumPy。 [第三方声明](../THIRD_PARTY_NOTICES.md)

批量重命名的文件检查和改名操作在 `src/freebox/tools/file/rename.py`，预览和确认界面在 `src/freebox/ui/pages/rename.py`。该轮两种包已清理，校验值保留在 `.work/rename-sandbox/final-packages/dist/SHA256SUMS.txt`。

重命名验收汇总在 `.work/rename-sandbox/final-verification.json`，便携版材料在 `attempt-05`，安装版材料在 `attempt-08`。上述本机验收目录包括运行日志、截图和逐份核对过的测试文件。 [验收范围](PROGRESS.md#2026-12-06--批量重命名与断网沙盒验收)

PDF 压缩逻辑在 `src/freebox/tools/pdf/compression.py`，窗口在 `src/freebox/ui/pages/pdf_compression.py`。该轮专项包已清理，可用下文的最新候选包复验。 [PDF 压缩专项](PROGRESS.md#2026-12-07--pdf-压缩与断网沙盒验收)

PDF 压缩轮的便携包 SHA-256 为 `f39773b82c450d8b588b17d68282376086bb66a09203833c79619f5843cb6d83`，安装包为 `4fa71c5002f3227c7a12fa770c3ec95f386d26141b8532bf84deec85d7a52bb3`。同一工作区的 `.work/pdf-compression/verification.json` 汇总两种包的实测和校验。

证件照裁剪的处理逻辑在 `src/freebox/tools/image/id_photo.py`，预览与调整界面在 `src/freebox/ui/pages/id_photo.py`。该轮专项包已清理，可用下文的最新候选包复验。 [证件照专项](PROGRESS.md#2026-12-07--证件照裁剪与断网沙盒验收)

证件照裁剪轮的便携包 SHA-256 为 `8cbc77b7556972b07f090c61466287d15f146d3adfb8b73b24367aa2ea971db6`，安装包为 `5b250bcaf6c70975eff173cb38144c8b2f58aa2e5a717fe701747f0eb746c5f2`。验收汇总在 `.work/id-photo/verification.json`，该目录下的 `attempt-portable`、`attempt-installed` 保留可复查的截图和结果。

图片转文字的处理逻辑在 `src/freebox/tools/image/ocr.py`，界面在 `src/freebox/ui/pages/ocr.py`。该轮专项包已清理。当前识别组件和语言模型通过 `scripts/prepare_tesseract.py` 准备，保存在 `.work/TesseractBest/`。 [图片转文字专项](PROGRESS.md#2026-12-07--图片转文字与断网沙盒验收)

图片转文字轮的验收汇总在 `.work/ocr/verification.json`。便携包 SHA-256 为 `0a0d7c8a4ba4578c1a5e3a67813cb889667cc9788f8fdca667475acd18e859ed`，安装包为 `13879d090dca1dbcaff8a9f42ea2e087b8a53495baa2128e244eefe6c3a82feb`。对应截图、日志与文本分别保留在 `.work/ocr/attempt-portable-final/` 和 `.work/ocr/attempt-installed-final/`。

图片去背景的处理逻辑在 `src/freebox/tools/image/background.py`，界面在 `src/freebox/ui/pages/background.py`。模型由 `scripts/prepare_background_model.py` 准备，保存在 `.work/BiRefNet/`。该轮专项包已清理，验收汇总、截图、日志和 PNG 仍可查阅。 [图片去背景专项](PROGRESS.md#2026-12-07--图片去背景与断网沙盒验收)

图片去背景验收汇总在 `.work/background/final-verification.json`。最终便携包 SHA-256 为 `7e4e554e37c0ccf0dddf194e57045e8b42c9e388788ec779dc4e4ea28152fee8`，安装包为 `7e11069de0c8c898313baf0f3175bb6c8ca0f28f92e11c35f722f3ac3846bcd8`。窗口截图、日志和 PNG 分别存放在 `attempt-birefnet-portable/`、`attempt-birefnet-installed-active/`。较早的对照和重试记录一并保留。

最新 0.2.3 界面预览位于 `.work/ui-refresh/candidate-final/dist/`。可运行其中的 `FreeBox/FreeBox.exe`，也可以使用同目录的安装包或完整解压便携包。上一批完整候选包位于 `.work/first-release/ocr-unicode-candidate/dist/`，两处均有校验文件。原始断网验收记录在 `.work/first-release/`。 [新界面实测](PROGRESS.md#2026-12-09--桌面界面改版) · [上一批整包验收](PROGRESS.md#2026-12-07--识别兼容修复与整包复验)

2026-12-09 按用户批准的范围，清理了旧 Windows 10 模拟环境、根目录 `dist` 的旧安装包和便携包，以及若干早期构建产物。保留当时的验收日志、截图、输出、校验文件和源码副本。32 份旧沙盒配置依赖已清理的包，若需重跑，应先按历史源码重新构建对应测试包。 [清理记录](PROGRESS.md#2026-12-09--清理本机空间并保留复验入口)

新版沙盒配置在 `.work/ui-refresh/offline-ui-confirm.wsb`。上一批完整功能和普通账户升级的对照配置分别为 `.work/first-release/win11-full-ocr-unicode-final.wsb` 与 `.work/first-release/win11-standard-ocr-unicode-final.wsb`。续测前复制配置，把写入位置改到新的验收目录。

本机本轮独立构建和测试环境为 `.work/first-release/compat-venv/`。从原开发环境接续构建时，按 README 重新安装本项目的当前依赖。 [构建说明](../README.md#从源码开发)

上一批候选包的校验记录是 `.work/first-release/ocr-unicode-verification.json`。该批包的缩放、设置和键盘导出证据在 `win11-full-ocr-unicode-final/`，普通账户安装、升级和卸载记录在 `win11-standard-ocr-unicode-final/`。早期运行目录保留原始失败现场，整包复验状态见进度记录。

## 文档一致性检查

2026-12-09 按新版界面更新 README 的七张配图，保留此前断网实测截图和原始记录。 [本轮实测](PROGRESS.md#2026-12-09--桌面界面改版)

2026-12-08 复核仓库跟踪的 Markdown 文档。README 的七张界面配图均来自最新包断网实测，包含 Windows 10 图片转文字，以及 Windows 11 首页、设置、图片去背景、图片压缩、PDF 合并和 Word 转 PDF。旧包、旧截图和本机验收材料保留。接续时核对工作区与远端 `main`。

## 下一轮

后续验收使用本机和 Windows 11 断网沙盒。按用户决定停止 Windows 10 复验，历史实测仍按原版本记录。

1. 按新对话中的要求调整界面内容。首页、导航和搜索在 [main_window.py](../src/freebox/ui/main_window.py)，各工具页和设置在 [pages](../src/freebox/ui/pages)，共用样式在 [freebox.qss](../src/freebox/ui/styles/freebox.qss)，控件和图标分别在 [widgets.py](../src/freebox/ui/widgets.py) 与 [icons.py](../src/freebox/ui/icons.py)。各工具的标题、简介和搜索别名由对应 [工具模块](../src/freebox/tools) 中的 `ToolInfo` 声明提供。 [PRD 第 5 章](PRD.md#5-用户体验设计)
2. 界面调整后，在本机打开实际窗口，核对改动涉及的文字、导航和操作。检查宽窄窗口、搜索、键盘操作及设置保留。界面变化所涉及的 README 截图在实测后更新。当前可运行 `.work/ui-refresh/capture.py` 做快速回归，提供新的输出目录并传入 `quick`，让旧截图、设置和样张仍可作为对照。 [已验证的基线](PROGRESS.md#2026-12-09--前端调整交接)
3. 界面调整后继续整包验收。用 Windows 11 断网沙盒复验安装、卸载、搜索和 13 项工具，补测普通账户安装、升级、设置保留及损坏和加密 Word 的逐条错误提示。本机继续检查真实系统缩放切换和跨屏移动。 [上一批整包实测](PROGRESS.md#2026-12-07--识别兼容修复与整包复验)
4. 确认微软运行库分发许可和对应源码下载。推进 GitHub 自动构建、下载入口及发布说明。正式地址上线后实测真实下载的 Windows 提示，正式发布需获得用户授权。 [产品需求](PRD.md)

## 可复制到新对话

```text
请在 D:\Desktop\FreeBox 接续 FreeBox。本轮先调整桌面前端内容，具体页面、文案和布局以我在这个对话中提供的说明和截图为准。

先读 AGENTS.md、docs/HANDOFF.md、docs/PRD.md、docs/ROADMAP.md、docs/PROGRESS.md 和 docs/ARCHITECTURE.md，核对当前工作区、Git 状态、工具和验收记录。保留现有文件、未提交改动和 .work 下的本机验收材料。当前是 0.2.3 开发预览，保留 13 项已有工具。音频转文字放在首发后。软件保持免费、开源、离线，原件和已有输出默认保留。

先打开 .work\ui-refresh\candidate-final\dist\FreeBox\FreeBox.exe 看当前界面，按交接文档定位相关页面。修改后在本机打开实际窗口复测，核对宽窄窗口、搜索、键盘操作和受影响的工具流程。保留 Windows 11 断网沙盒验收，Windows 10 已停止追加测试。验收后更新进度、路线图和 README 中受影响的内容与实测截图，写清提交说明，推送到 MaxEnergy666/FreeBox 并核对远端提交。正式发布前先取得我的授权。每次回复开头说明当前待办，用中文直接汇报实测结果和剩余事项。
```
