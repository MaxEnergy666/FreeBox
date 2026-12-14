<img src="src/freebox/ui/assets/freebox.png" alt="FreeBox" width="72">

# FreeBox

**Simple, Free, Private.** 免费、开源的本地个人效率工具箱。

![FreeBox 首页。太阳与月亮开关略矮于右上角的搜索框。](docs/images/v0.2.3-compact-switch-light.png)

点首页右上角的 **太阳与月亮开关**。滑块在左侧时是浅色模式，在右侧时是深色模式。FreeBox 会记住上次选择。 [查看深色模式实拍](docs/images/v0.2.3-compact-switch-dark.png)

## 下载 FreeBox 1.0.0

适用于 Windows x64。本版在 Windows 11 上验收。请从 [GitHub 正式发布页](https://github.com/MaxEnergy666/FreeBox/releases/tag/v1.0.0) 选择一种下载方式。安装或使用前请阅读并同意 [Microsoft 运行库条款](MICROSOFT-RUNTIME.txt)。

- **[安装版](https://github.com/MaxEnergy666/FreeBox/releases/download/v1.0.0/FreeBox-Setup-x64.exe)** 可选择安装路径和添加桌面快捷方式，可在 Windows 的已安装应用中卸载。
- **[便携版](https://github.com/MaxEnergy666/FreeBox/releases/download/v1.0.0/FreeBox-Portable-x64.zip)** 完整解压到新文件夹后双击 **FreeBox.exe**。请保留解压目录中的其他文件。

两种版本自带所需组件，均可使用 Word 转 PDF、PDF 合并、PDF 拆分与提取、PDF 压缩、图片压缩、图片格式转换、尺寸调整、证件照裁剪、图片转文字、图片去背景、二维码生成、Excel 转 CSV 和批量重命名。文件在本机处理，无需登录。转换和导出保留原件，批量重命名经确认后修改原文件的名称。

### 首次打开前

本版未使用 Windows 发布者证书签名，Windows 可能提示“未知发布者”。请确认下载页为 **MaxEnergy666/FreeBox**，在下载目录打开 PowerShell，运行对应的一行，与 [SHA256SUMS.txt](https://github.com/MaxEnergy666/FreeBox/releases/download/v1.0.0/SHA256SUMS.txt) 里同名文件的值逐字核对。如有差异或来源不明，请勿运行。无需关闭系统保护。

```powershell
Get-FileHash .\FreeBox-Setup-x64.exe -Algorithm SHA256
Get-FileHash .\FreeBox-Portable-x64.zip -Algorithm SHA256
```

还可以[验证 GitHub 提供的发布证明](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)。在已安装 GitHub CLI 的电脑上运行第一行，再按下载的文件选择第二或第三行。这能核实文件是否来自该次发布，Windows 仍可能提示未知发布者。

```powershell
gh release verify v1.0.0 --repo MaxEnergy666/FreeBox
gh release verify-asset v1.0.0 .\FreeBox-Setup-x64.exe --repo MaxEnergy666/FreeBox
gh release verify-asset v1.0.0 .\FreeBox-Portable-x64.zip --repo MaxEnergy666/FreeBox
```

[实测记录](docs/PROGRESS.md) · [后续计划](docs/ROADMAP.md) · [第三方组件与对应源码](THIRD_PARTY_NOTICES.md)

## 设置与键盘操作

- 在左侧打开 **设置**，选择 **默认保存位置**。关闭后重新打开，软件会记住这个文件夹，并优先用它保存各工具的导出结果。导出时仍可以为本次任务另选位置。所选目录不可用时，恢复各工具原有的默认保存位置。
- 打开 **全部工具** 可浏览 13 项工具。点左侧分类后，右侧只显示该分类的工具，点击整行即可打开。工具目录在宽窗口并排显示，窄窗口自动改为单列。
- 在工具页点左上角的 **返回工具列表**，或按 **Alt+←**，回到打开工具前的位置。分类、搜索词和滚动位置都会保留。
- 在 **关于 FreeBox** 中可查看版本和项目地址，点击地址可在浏览器中访问 GitHub。 [关于窗口](docs/images/v1.0.0-about.png)
- 按 **Ctrl+F** 搜索全部工具，按 **Enter** 打开第一项匹配结果。按 **Tab** 移到下一个输入框或按钮，按 **空格** 操作有焦点的按钮。

![新版设置页可查看、选择和清除默认保存位置](docs/images/v0.2.3-silver-settings.png)

## 图片去背景

1. 打开 **图片去背景**，选择或拖入一张 JPG、JPEG、PNG、WebP 或 BMP 图片。
2. 点击 **开始去背景**。左侧显示原图，右侧的棋盘格标出透明区域。处理时可以取消。
3. 点击 **保存透明 PNG** 并选保存位置。输出保留原图的宽高，已有同名文件会另存一份。

安装版和便携版自带所需组件，首次使用也可断网。建议选主体清楚、和背景容易区分的照片，保存前先检查轮廓。

![图片去背景窗口，已选入咖啡杯样张，左上角可返回工具列表](docs/images/v0.2.3-back-font-background.png)

咖啡杯样张由 Rachel Michetti 提供，采用 CC0。 [查看上轮导出的透明背景效果](docs/images/v0.2.3-catalog-background.png) [样张来源](https://scikit-image.org/docs/0.26.x/api/skimage.data.html#skimage.data.coffee)

## 图片转文字

1. 打开 **图片转文字**，选择或拖入一张 JPG、JPEG、PNG、WebP 或 BMP 图片。
2. 点击 **开始识别**。软件在本机识别简体中文和英文印刷文字，同一张图可包含两种语言。
3. 选中所需文字复制，或点击 **复制全文**、**保存为 TXT**。TXT 使用 UTF-8，已有同名文件会保留。

识别期间可以取消。安装版和便携版自带识别组件和语言文件，首次使用也无需联网。清晰、正向的印刷文字更容易识别，保存前可先核对结果。

![图片转文字窗口，已选入中英混排的图片](docs/images/v0.2.3-back-font-ocr.png)

## 证件照裁剪

1. 打开 **证件照裁剪**，选择或拖入一张人像。可选一寸（295 × 413 像素）、二寸（413 × 579 像素）或自定义像素。
2. 拖动原图上的白色裁剪框，或用下方滑块调整位置和缩放。透明或纯色背景可选白、蓝、红，右侧显示导出预览。复杂背景可选 **保留原背景**。
3. 点击 **导出证件照** 保存 JPG，可自选文件夹。勾选 **限制文件大小** 可设置上限，无法达到时会显示试存大小并保留所选像素尺寸。

原照片和已有同名文件会保留。预设按常见冲印尺寸以 300 DPI 导出，报名或办证可按对方要求填写像素。 [实测记录](docs/PROGRESS.md#2026-12-07--证件照裁剪与断网沙盒验收)

## PDF 压缩

1. 打开 **PDF 压缩**，选择或拖入一份 PDF。
2. 选择压缩程度。**轻度（无损）**保留画质，**均衡**适合大多数扫描件，**较小文件**压缩幅度更大，扫描小字可能变模糊。
3. 可自选保存位置。点击 **开始压缩**，查看实际前后大小，打开压缩结果检查。

页数、页序和原有可选中文字会保留。原 PDF 和已有同名文件会保留，重名结果自动追加编号。试压未变小时会提示，密码保护或已签名的文件也会给出说明。 [实测记录](docs/PROGRESS.md#2026-12-07--pdf-压缩与断网沙盒验收)

## 批量重命名

1. 打开 **批量重命名**，选择或拖入文件，再选添加前缀、添加后缀、添加编号或替换文字。
2. 点击 **预览改名**，核对原文件名、新文件名和每行的状态。编号按列表顺序添加。修改规则或文件列表后需重新预览。
3. 点击 **开始改名**，在弹窗中确认。文件留在原文件夹，扩展名和内容保持原样。有冲突或名称不可用的文件会跳过，结果会显示具体原因。

可在确认前退出，文件名不会改变。执行中点击 **停止处理**，已经改好的名称会保留。 [实测记录](docs/PROGRESS.md#2026-12-06--批量重命名与断网沙盒验收)

## 二维码生成

1. 搜索 **二维码**、**QR**、**QR Code** 或 **qrcode** 打开 **二维码生成**，输入文字或网址，右侧立即显示二维码预览。
2. 未设置默认保存位置时会保存到桌面，也可点击 **选择位置** 为本次保存另选目录，并填写 PNG 文件名。
3. 点击 **生成二维码**。完成后可打开图片或所在文件夹。内容为空、超出容量或无法编码时会直接提示，不会生成文件。

二维码在本机生成，不上传输入内容。已有同名 PNG 不会被覆盖，新结果会追加编号。中文、英文和带参数网址已用独立扫码工具核对。 [实测记录](docs/PROGRESS.md#2026-12-06--二维码生成)

## Excel 转 CSV

1. 打开 **Excel 转 CSV**，选择一份 `.xlsx` 文件，勾选要导出的工作表。默认全选，每张工作表会生成一个 CSV。
2. 可更改保存文件夹。点击 **开始导出**，完成后在结果列表中查看各工作表对应的文件。
3. CSV 使用带 BOM 的 UTF-8，中文用 Excel 打开时不易乱码。逗号、引号、换行和空单元格按原表值导出。公式会导出文件中已有的缓存值；没有缓存的公式以空白导出，并在读取时说明数量。

不执行宏、不更新外部链接，原 Excel 文件和已有 CSV 会保留。同名结果自动追加编号。 [实测记录](docs/PROGRESS.md#2026-12-06--excel-转-csv-与断网沙盒验收)

## 图片压缩

1. 选择或拖入一批静态图片。默认保存为可保留透明区域的 WebP，也可为不透明图片选择 JPG。
2. 在**质量模式**拖动滑块，或在**目标大小**选择 100 KB、200 KB、500 KB、1 MB、2 MB 或自定义大小。默认保留像素尺寸，勾选**允许缩小分辨率**后可在需要时等比缩小。
3. 点击**开始压缩**。查看每张图的原始大小、输出大小、体积减少比例和前后尺寸。无法减小体积或达到目标时，选中该行查看原因。

原图和已有结果会保留。未设置默认保存位置时，压缩结果会保存在原图旁边。也可在工具页为本次压缩另选目录。

[查看图片压缩窗口](docs/images/v0.2.3-fields-compress.png)

## 图片格式转换和尺寸调整

- **图片格式转换**。选择或拖入一批 JPG、JPEG、PNG、WebP 或 BMP，选择输出格式后开始转换。JPG 和 WebP 可调质量，转为 JPG 或 BMP 时可选透明区域的底色。PNG 和 WebP 保留透明区域。
- **图片尺寸调整**。可指定宽高、按百分比缩放，或限制最大宽高。默认保持比例，填写两边会让图片完整放进指定尺寸。最大尺寸模式会保留已经符合限制的图片尺寸。

[查看格式转换结果](docs/images/v0.2.3-fields-convert.png) · [查看尺寸调整窗口](docs/images/v0.2.3-fields-resize.png)

图片工具支持单帧图片。原件和已有输出会保留。未设置默认保存位置时，结果会保存在各原图所在的文件夹。也可为本次处理自选统一位置。选中完成的条目即可打开图片或所在文件夹。

## PDF 合并

1. 打开 **PDF 合并**，拖入或选择两个以上的 PDF。
2. 查看每份文件的大小和页数，拖动文件或点 **上移**、**下移** 来调整合并顺序。可选文件名和保存位置。
3. 点击 **开始合并**，打开生成的 PDF 或所在文件夹。

未设置默认保存位置时会保存到列表中第一份 PDF 所在的文件夹。同名输出会追加编号。遇到损坏或有打开密码的文件，选中条目可查看原因。

![PDF 合并窗口，已合并两份 PDF，左上角可返回工具列表](docs/images/v0.2.3-back-font-pdf-merge.png)

## PDF 拆分与提取

1. 打开 **PDF 拆分与提取**，拖入或选择一份 PDF。
2. 选择每页一份、每份固定页数、按指定范围拆分，或提取到一份 PDF。
3. 按范围拆分时，`1-3,5` 会把第 1 至 3 页和第 5 页分别保存。提取时，`5,1-3` 会依次将第 5、1、2、3 页写入一份 PDF。
4. 点击 **开始拆分** 或 **开始提取**，完成后打开结果所在文件夹。

未设置默认保存位置时会保存到原 PDF 所在的文件夹。拆分结果放入单独的文件夹，提取结果保存为一份新 PDF。同名结果会追加编号，原文件会保留。

## Word 转 PDF

1. 在首页打开 **Word 转 PDF**。
2. 选择或拖入一个或多个 DOC、DOCX 文件。可更改保存文件夹，默认使用原文件所在文件夹。
3. 点击 **开始转换**。选中完成的条目即可打开 PDF 或所在文件夹。

原 Word 文件会保留。已有同名 PDF 时会自动追加编号。转换时关闭宏和外部链接更新。只通过外部链接引用、且文件中没有缓存的图片可能无法显示。复杂排版遇到缺失字体时，转换后可能略有差异。

[查看 Word 转 PDF 的返回按钮](docs/images/v0.2.3-back-font-word.png)

## 从源码开发

在 Windows x64 安装 Python 3.12。准备图片转文字组件还需可从命令行使用的 CMake 及 Visual Studio 2022 的「使用 C++ 的桌面开发」组件。于项目根目录执行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe scripts/prepare_libreoffice.py
.\.venv\Scripts\python.exe scripts/prepare_tesseract.py
.\.venv\Scripts\python.exe scripts/prepare_background_model.py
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
- `scripts` 准备转换组件与安装包编译工具，生成安装包、便携包和校验文件。分发前请核对 [Visual Studio 许可及再分发要求](THIRD_PARTY_NOTICES.md)。
- `docs` 保存需求、实现决定、路线图和实测记录。

FreeBox 不上传文件，也不收集使用数据。开发接续前请读 [开发约定](AGENTS.md)、[路线图](docs/ROADMAP.md) 和 [交接文档](docs/HANDOFF.md)。项目代码采用 MIT。 [项目许可证](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
