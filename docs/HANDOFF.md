# FreeBox 交接

更新于 2026-12-06。工作区为 `D:\Desktop\FreeBox`，主分支为 `main`，GitHub 仓库为 `MaxEnergy666/FreeBox`。以当前文件和 Git 状态为准。 [仓库](https://github.com/MaxEnergy666/FreeBox)

## 先读这些文件

- [开发约定](../AGENTS.md) 规定每轮的开发、验收和提交方式。
- [PRD](PRD.md) 是功能范围、优先级和验收标准的原始依据。
- [路线图](ROADMAP.md) 和 [进度记录](PROGRESS.md) 记录已完成事项和下一步。
- [架构](ARCHITECTURE.md) 和 [第三方声明](../THIRD_PARTY_NOTICES.md) 记录重要选型和分发条件。

产品必须免费、开源、离线。文件不上传，原件和已有输出默认保留。Windows 完整包要自带运行组件。文档转换要禁止宏执行和外部链接更新。已有授权允许同步代码及文档到上述仓库。每轮验收后写清提交、推送并核对仓库记录。

## 已有功能与验收

| 版本 | 已实现和实测 |
|---|---|
| 0.2.0 | Word 转 PDF 和 PDF 合并。干净 Windows 11 沙盒断网验收便携版与安装版，两种包的输出逐页比对通过。 |
| 0.2.1 | PDF 拆分和提取。Windows 11 断网沙盒验证两种包、结果顺序与卸载。 |
| 0.2.2 | 图片格式转换和尺寸调整。82 项测试通过，断网沙盒由便携版实测格式转换、安装版实测批量缩放和卸载。 |
| 0.2.3 | 图片压缩。96 项测试通过。便携版在断网沙盒测试质量模式和批量异常，安装版测试 100 KB 目标，保留尺寸时显示未达目标，允许缩小后生成可打开的 99,596 字节图片。卸载通过。 |

开发机是 Windows 11 Pro 23H2 x64。用户已启用 Windows 沙盒并重启，实测沙盒为 Windows 11 Enterprise 22H2 x64。以带 `<Networking>Disable</Networking>` 的配置启动，每次只映射测试所需的合成样张和包，以及独立的验收目录。以前的逐项验收范围见[进度记录](PROGRESS.md)。

## 本机复验和构建

项目的 Python 3.12 虚拟环境在 `.venv`。已准备的 LibreOffice 和安装包构建工具在 `.work`。接手先确认它们仍可用。必要时按 [README](../README.md) 准备。本机文件权限可能限制测试读取已提取的 LibreOffice。遇到此情况用正常本机权限运行对应测试。

```powershell
git status --short --branch
git log -5 --oneline
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts/build_windows.py --installer
```

改版本号后，先按 README 重新安装本项目，再构建。构建后的本机交付位于 `dist`，包括 `FreeBox-Setup-x64.exe`、`FreeBox-Portable-x64.zip` 和 `SHA256SUMS.txt`。0.2.3 的实际校验值如下。

| 文件 | SHA-256 |
|---|---|
| 安装包 | `3a5abe5ad072e58a869c76919624b3b046d65bda7cc1afe9a6b8f2bc0902ab31` |
| 便携包 | `8cb249b33541806b9714671db31f7533606b2296399011ee14ab713fc2520050` |

各轮实测的包和证据保存在 `.work/sandbox-v020` 至 `.work/sandbox-v023` 的 `payload` 与验收目录内。最新沙盒的证据在 `.work/sandbox-v023/evidence`，本机合成样张及界面检查在 `.work/第五轮 验收`。这些本机材料、安装包、用户输入和密钥不进入 Git。

图片工具复用 `src/freebox/ui/pages/image.py` 的文件列表、后台批处理和保存方式。图片压缩的处理代码在 `src/freebox/tools/image/compression.py`，压缩设置界面在 `src/freebox/ui/pages/compression.py`。对应测试为 `tests/test_image_compression.py` 与 `tests/test_compression_window.py`。

## 下一轮

1. 按路线图做全部 P0 工具的集中验收。使用同一批 Windows 包，测试正常文件、异常文件、中文空格路径、取消、同名输出、重新打开及离线运行。
2. 补测干净 Windows 10 x64、普通权限的升级与卸载、设置保留，以及 Word 含宏和外部链接文档。核对 Windows 签名提示和第三方分发材料。按 PRD 保持开箱即用。
3. 按 PRD 第 7、8 节推进首发准备，包括 GitHub 自动构建、下载入口和发布说明。发布前更新兼容性与已知问题。 [产品需求](PRD.md)

## 可粘贴到新对话

> 请在 `D:\Desktop\FreeBox` 接续。先读 `AGENTS.md`、`docs/HANDOFF.md`、`docs/PRD.md`、`docs/ROADMAP.md` 和 `docs/PROGRESS.md`，核对工作区、Git 状态、实际可用工具和已验收的包，再按路线图推进 P0 集中验收。保留现有文件和改动。每轮验收后更新进度，写清提交说明，推送到 `MaxEnergy666/FreeBox` 并核对远端提交。向我用中文直接汇报实际结果和待验证项。
