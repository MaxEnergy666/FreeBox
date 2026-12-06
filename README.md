<img src="src/freebox/ui/assets/freebox.png" alt="FreeBox" width="72">

# FreeBox

**Simple, Free, Private.** 免费、开源的本地个人效率工具箱。

![FreeBox 0.2.3 首页，显示搜索框和当前可用工具](docs/images/v0.2.3-home.png)

## 获取 Windows 预览版

当前开发预览为 **0.2.3**，首个正式版正在开发。现阶段可在本机生成预览包，从 `dist` 选择安装版或便携版。本轮预览包已加入二维码生成和 Excel 转 CSV；正式安装包将通过 GitHub Releases 提供。 [本机构建](#从源码开发) · [GitHub Releases](https://github.com/MaxEnergy666/FreeBox/releases)

- **FreeBox-Setup-x64.exe**。双击后按提示安装。支持选择安装路径和添加桌面快捷方式，可在 Windows 的已安装应用中卸载。
- **FreeBox-Portable-x64.zip**。完整解压后双击 **FreeBox.exe**。请保留解压目录中的其他文件。

两个版本均可使用 Word 转 PDF、PDF 合并、PDF 拆分与提取、图片压缩、图片格式转换、尺寸调整、二维码生成和 Excel 转 CSV，自带所需运行组件。文件在本机处理，无需登录，原件与已有同名结果默认保留。

此前已在干净的 Windows 10 22H2 和 Windows 11 22H2 x64 环境断网验证七项操作。本轮又在 Windows 11 沙盒断网验证便携版的二维码、Excel、Word、PDF 合并与图片转换流程，并验证安装版启动、安装位置和卸载。 [开发进度](docs/PROGRESS.md)

预览安装包尚未签名。Windows 11 在模拟网络下载后显示“无法验证发布者”。 [实测记录](docs/PROGRESS.md)

## 首发计划

正式首发按首页原型交付 11 张工具卡片，其中 6 张已实现。还要补齐图片转文字、图片去背景、批量重命名、PDF 压缩和证件照裁剪。图片格式转换和尺寸调整随首发保留。音频转文字等功能在之后迭代。 [首发范围](docs/PRD.md#30-首发范围) · [接续顺序](docs/ROADMAP.md#首发接续顺序)

## 二维码生成

1. 打开 **二维码生成**，输入文字或网址，右侧立即显示二维码预览。
2. 默认保存到桌面，可点击 **选择位置** 改为中文或带空格的文件夹，并填写 PNG 文件名。
3. 点击 **生成二维码**。完成后可打开图片或所在文件夹。内容为空、超出容量或无法编码时会直接提示，不会生成文件。

二维码在本机生成，不上传输入内容。已有同名 PNG 不会被覆盖，新结果会追加编号。中文、英文和带参数网址已用独立扫码工具核对。 [实测记录](docs/PROGRESS.md#2026-12-06--二维码生成)

## Excel 转 CSV

1. 打开 **Excel 转 CSV**，选择一份 `.xlsx` 文件，勾选要导出的工作表。默认全选，每张工作表会生成一个 CSV。
2. 可更改保存文件夹。点击 **开始导出**，完成后在结果列表中查看各工作表对应的文件。
3. CSV 使用带 BOM 的 UTF-8，中文用 Excel 打开时不易乱码。逗号、引号、换行和空单元格按原表值导出。公式会导出文件中已有的缓存值；没有缓存的公式以空白导出，并在读取时说明数量。

不执行宏、不更新外部链接，原 Excel 文件和已有 CSV 会保留。同名结果自动追加编号。 [实测记录](docs/PROGRESS.md#2026-12-06--excel-转-csv与断网沙盒验收)

## 图片压缩

1. 选择或拖入一批静态图片。默认保存为可保留透明区域的 WebP，也可为不透明图片选择 JPG。
2. 在**质量模式**拖动滑块，或在**目标大小**选择 100 KB、200 KB、500 KB、1 MB、2 MB 或自定义大小。默认保留像素尺寸，勾选**允许缩小分辨率**后可在需要时等比缩小。
3. 点击**开始压缩**。查看每张图的原始大小、输出大小、体积减少比例和前后尺寸。无法减小体积或达到目标时，选中该行查看原因。

原图和已有结果会保留。压缩结果默认保存在原图旁边，也可选择其他保存位置。

[查看 0.2.3 的图片压缩实测界面](docs/images/v0.2.3-image-compression.png)

## 图片格式转换和尺寸调整

- **图片格式转换**。选择或拖入一批 JPG、JPEG、PNG、WebP 或 BMP，选择输出格式后开始转换。JPG 和 WebP 可调质量，转为 JPG 或 BMP 时可选透明区域的底色。PNG 和 WebP 保留透明区域。
- **图片尺寸调整**。可指定宽高、按百分比缩放，或限制最大宽高。默认保持比例，填写两边会让图片完整放进指定尺寸。最大尺寸模式会保留已经符合限制的图片尺寸。

图片工具支持单帧图片。原件和已有输出会保留，默认保存到各原图所在的文件夹，也可自选统一的保存位置。选中完成的条目即可打开图片或所在文件夹。

## PDF 合并

1. 打开 **PDF 合并**，拖入或选择两个以上的 PDF。
2. 查看每份文件的大小和页数，拖动文件或点 **上移**、**下移** 来调整合并顺序。可选文件名和保存位置。
3. 点击 **开始合并**，打开生成的 PDF 或所在文件夹。

默认保存到列表中第一份 PDF 所在的文件夹。同名输出会追加编号。遇到损坏或有打开密码的文件，选中条目可查看原因。

![FreeBox 0.2.3 PDF 合并实测界面，合并两份文件后输出三页](docs/images/v0.2.3-pdf-merge.png)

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

[查看 0.2.3 的 Word 转 PDF 实测界面](docs/images/v0.2.3-word-to-pdf.png)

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

FreeBox 不上传文件，也不收集使用数据。开发接续前请读 [开发约定](AGENTS.md)、[路线图](docs/ROADMAP.md) 和 [交接文档](docs/HANDOFF.md)。项目代码采用 MIT。 [项目许可证](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
