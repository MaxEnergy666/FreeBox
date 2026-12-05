<img src="src/freebox/ui/assets/freebox.png" alt="FreeBox" width="72">

# FreeBox

**Simple, Free, Private.** 免费、开源的本地个人效率工具箱。

## Windows 预览版

在本机生成预览包后，从 `dist` 文件夹找到 **FreeBox-Portable-x64.zip**，完整解压后双击 **FreeBox.exe**。请保留解压目录中的其他文件。此预览版随包提供 Word 转换组件，使用时无需安装 Python、Office 或 LibreOffice。

首轮目标为 Windows 10/11 x64。实测系统、样本和正式发布前的待验收项见 [开发进度](docs/PROGRESS.md)。

![FreeBox 实际转换界面，批量处理 DOCX 与 DOC 后显示成功](docs/images/word-to-pdf.png)

[查看首页截图](docs/images/home.png)

## Word 转 PDF

1. 在首页打开 **Word 转 PDF**。
2. 选择或拖入一个或多个 DOC、DOCX 文件。可更改保存文件夹，默认使用原文件所在文件夹。
3. 点击 **开始转换**。选中完成的条目即可打开 PDF 或所在文件夹。

原 Word 文件会保留。已有同名 PDF 时会自动追加编号。复杂排版遇到缺失字体时，转换后可能略有差异。

处理在本机完成。FreeBox 无需登录，不上传文件，也不收集使用数据。

## 从源码开发

在 Windows x64 安装 Python 3.12 后，于项目根目录执行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe scripts/prepare_libreoffice.py
.\.venv\Scripts\python.exe -m freebox
```

使用同一环境执行检查和构建。

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts/build_windows.py
```

开发机已有 LibreOffice 时，源码运行也可以用 `FREEBOX_SOFFICE` 指向其 `soffice.com`。打包脚本仍使用已准备好的随包组件。

- `src/freebox` 保存应用界面和文件处理逻辑。
- `tests` 生成测试样张并验证实际转换。
- `scripts` 准备转换组件和生成预览包。
- `docs` 保存需求、实现决定、路线图和实测记录。

开始贡献前请读 [AGENTS.md](AGENTS.md) 和 [路线图](docs/ROADMAP.md)。项目代码采用 [MIT](LICENSE)，第三方组件见 [第三方声明](THIRD_PARTY_NOTICES.md)。
