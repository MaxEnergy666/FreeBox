<img src="src/freebox/ui/assets/freebox.png" alt="FreeBox" width="72">

# FreeBox

**Simple, Free, Private.** 免费、开源的本地个人效率工具箱。

## Windows 预览版

在本机生成预览包后，可从 `dist` 文件夹选择安装版或便携版。

- **FreeBox-Setup-x64.exe**。双击后按提示安装。支持选择安装路径和添加桌面快捷方式，可在 Windows 的已安装应用中卸载。
- **FreeBox-Portable-x64.zip**。完整解压后双击 **FreeBox.exe**。请保留解压目录中的其他文件。

两个版本都包含 Word 转 PDF、PDF 合并、PDF 拆分与提取、图片压缩、格式转换和尺寸调整，自带所需运行组件。

已在干净的 Windows 10 22H2 和 Windows 11 22H2 x64 环境断网验证七项工具。 [开发进度](docs/PROGRESS.md)

预览安装包尚未签名。Windows 11 在模拟网络下载后显示“无法验证发布者”。 [实测记录](docs/PROGRESS.md)

![FreeBox PDF 合并界面，按列表顺序合并两个文件后显示三页](docs/images/pdf-merge.png)

[首轮首页](docs/images/home.png) · [Word 转 PDF 实测截图](docs/images/word-to-pdf.png)

## 图片压缩

1. 选择或拖入一批静态图片。默认保存为可保留透明区域的 WebP，也可为不透明图片选择 JPG。
2. 在**质量模式**拖动滑块，或在**目标大小**选择 100 KB、200 KB、500 KB、1 MB、2 MB 或自定义大小。默认保留像素尺寸，勾选**允许缩小分辨率**后可在需要时等比缩小。
3. 点击**开始压缩**。查看每张图的原始大小、输出大小、体积减少比例和前后尺寸。无法减小体积或达到目标时，选中该行查看原因。

原图和已有结果会保留。压缩结果默认保存在原图旁边，也可选择其他保存位置。

## 图片格式转换和尺寸调整

- **图片格式转换**。选择或拖入一批 JPG、JPEG、PNG、WebP 或 BMP，选择输出格式后开始转换。JPG 和 WebP 可调质量，转为 JPG 或 BMP 时可选透明区域的底色。PNG 和 WebP 保留透明区域。
- **图片尺寸调整**。可指定宽高、按百分比缩放，或限制最大宽高。默认保持比例，填写两边会让图片完整放进指定尺寸。最大尺寸模式会保留已经符合限制的图片尺寸。

图片工具支持单帧图片。原件和已有输出会保留，默认保存到各原图所在的文件夹，也可自选统一的保存位置。选中完成的条目即可打开图片或所在文件夹。

## PDF 合并

1. 打开 **PDF 合并**，拖入或选择两个以上的 PDF。
2. 查看每份文件的大小和页数，拖动文件或点 **上移**、**下移** 来调整合并顺序。可选文件名和保存位置。
3. 点击 **开始合并**，打开生成的 PDF 或所在文件夹。

默认保存到列表中第一份 PDF 所在的文件夹。同名输出会追加编号。遇到损坏或有打开密码的文件，选中条目可查看原因。

## PDF 拆分与提取

1. 打开 **PDF 拆分与提取**，拖入或选择一份 PDF。
2. 选择每页一份、每份固定页数、按指定范围拆分，或提取到一份 PDF。
3. 按范围拆分时，`1-3,5` 会把第 1 至 3 页和第 5 页分别保存。提取时，`5,1-3` 会依次将第 5、1、2、3 页写入一份 PDF。
4. 点击 **开始拆分** 或 **开始提取**，完成后打开结果所在文件夹。

默认保存到原 PDF 所在的文件夹。拆分结果放入单独的文件夹，提取结果保存为一份新 PDF。同名结果会追加编号，原文件会保留。

## Word 转 PDF

1. 在首页打开 **Word 转 PDF**。
2. 选择或拖入一个或多个 DOC、DOCX 文件。可更改保存文件夹，默认使用原文件所在文件夹。
3. 点击 **开始转换**。选中完成的条目即可打开 PDF 或所在文件夹。

原 Word 文件会保留。已有同名 PDF 时会自动追加编号。转换时关闭宏和外部链接更新。只通过外部链接引用、且文件中没有缓存的图片可能无法显示。复杂排版遇到缺失字体时，转换后可能略有差异。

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
.\.venv\Scripts\python.exe scripts/prepare_inno_setup.py
.\.venv\Scripts\python.exe scripts/build_windows.py --installer
```

开发机已有 LibreOffice 时，源码运行也可以用 `FREEBOX_SOFFICE` 指向其 `soffice.com`。打包脚本仍使用已准备好的随包组件。

- `src/freebox` 保存应用界面和文件处理逻辑。
- `tests` 生成测试样张并验证实际转换。
- `scripts` 准备转换组件与安装包编译工具，生成预览包和校验文件。
- `docs` 保存需求、实现决定、路线图和实测记录。

开始贡献前请读 [AGENTS.md](AGENTS.md) 和 [路线图](docs/ROADMAP.md)。项目代码采用 [MIT](LICENSE)，第三方组件见 [第三方声明](THIRD_PARTY_NOTICES.md)。
