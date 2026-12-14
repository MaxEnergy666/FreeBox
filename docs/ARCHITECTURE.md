# FreeBox 技术架构

## 方案与选型

FreeBox 采用本地桌面单体。1.0.0 使用 Python 3.12、PySide6 Essentials（Qt Widgets）、LibreOffice Headless 和 PyInstaller。PDF 工具使用 pypdf，图片工具使用 Pillow。二维码生成使用 qrcode，Excel 转 CSV 使用 openpyxl，均不调用网络服务。

| 组件 | 1.0.0 的用途和约束 |
|---|---|
| PySide6 Essentials 6.12.1 | 支持 Windows 10 1809+ 和 Windows 11 的 Qt Widgets，按工具需要使用 Core、Gui、Widgets。实际支持范围以干净系统测试为准。 |
| LibreOffice 26.8.3.1 | 由上游官方 Windows x64 包提取，使用 Writer 导出 DOC 和 DOCX。体积随上游组件增加，排版与目标机器字体有关。 |
| pypdf 7.2.0 | 检查 Word 转换输出，读取 PDF 页数，复制指定的 PDF 页面。 |
| Pillow 13.0.0 | 使用本地编解码器读写 JPG、JPEG、PNG、WebP 和 BMP，按像素尺寸或比例调整图片。Windows 包携带实际使用的组件和许可证。 |
| Tesseract 5.5.5、Leptonica 1.87.0 | 在本机识别简体中文和英文印刷文字。识别程序和两份浮点语言模型随 Windows 包分发。 [Tesseract 源码](https://github.com/tesseract-ocr/tesseract/tree/5.5.5) · [语言模型](https://github.com/tesseract-ocr/tessdata_best/tree/e12c65a915945e4c28e237a9b52bc4a8f39a0cec) |
| BiRefNet Lite、ONNX Runtime 1.32.0、NumPy 2.3.5 | 在本机 CPU 上自动分割人物和物品。使用固定版本的 512 × 512 模型，权重为 98,484,532 字节。官方 CPU 运行库和模型随 Windows 包分发。 [模型及许可](https://huggingface.co/studioludens/birefnet-lite-512/tree/962e67969ec6acec9c19fab76acee4f5e22e990c) · [ONNX Runtime Python 包](https://pypi.org/project/onnxruntime/1.32.0/) |
| olefile 0.47 | 识别旧版 DOC 容器及 Word 打开密码。 |
| qrcode 8.2 | 用纯本地编码生成二维码 PNG。界面用同一图像显示预览和导出；最大输入按 2953 字节 UTF-8 拦截，编码器溢出另给中文提示。Windows 传递依赖 colorama 的许可证随包复制。 [实测](PROGRESS.md#2026-12-06--二维码生成) |
| openpyxl 3.1.5 | 本地读取 `.xlsx`。以 `read_only=True`、`data_only=True`、`keep_links=False` 导出已有缓存值，不执行宏、不更新外部链接；无缓存公式按空白导出并提示。CSV 用带 BOM 的 UTF-8 兼容 Excel。传递依赖 et-xmlfile 的许可证随包复制。 [实测](PROGRESS.md#2026-12-06--excel-转-csv-与断网沙盒验收) |
| PyInstaller 6.22.3 | 打包 Windows 独立应用目录，随包带 Python 和所需 Qt 动态库。 |
| Inno Setup 7.1.1 | 将同一应用目录生成 Windows x64 安装包，按当前用户安装。 |

上游依据见 [Qt Windows 支持范围](https://doc.qt.io/qt-6/windows.html)、[Qt for Python 安装与包内容](https://doc.qt.io/qtforpython-6/gettingstarted.html)、[LibreOffice 命令行参数](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html) 与 [PyInstaller 单目录打包](https://pyinstaller.org/en/latest/operating-mode.html)。

## 应用结构

- 默认保存位置使用 Windows 当前账户的应用设置。各导出工具优先采用本次明确选中的位置，其次使用设置中的位置，设置目录不可用时回到工具自己的默认位置。批量重命名在原文件目录进行。
- 两套界面用色由 `ui/theme.py` 集中维护，供共同样式、原生控件、图标和状态文字使用。样式表按主题缓存。点开关时更新首页和侧栏，工具页和对话框在显示时应用当前主题，继续使用原有页面、搜索、任务和结果。显示偏好保存在当前账户的应用设置中。
- 侧栏按工具清单中的分类生成入口，同一清单生成工作区的分组、条目和数量。点击分类复用同一目录，搜索按当前分类筛选，Ctrl+F 回到全部工具。版本和可点击的项目地址收在关于弹窗。窄窗口下目录切换为单列。搜索覆盖工具名称、格式和常用别名。首页和工具页使用共用图标及样式。每个工具页面独立滚动，缩放或缩小窗口时可用键盘移动到表单和操作按钮。
- 主窗口在工具内容的滚动区域外放置共用返回按钮。打开工具时记录目录的滚动位置与焦点，返回时显示原目录并恢复这两项。目录和工具沿用各自的页面，搜索结果、表单及处理进度保存在原位置。
- 早期首发候选包在不具备 x86-64-v2 指令的模拟处理器上出现启动故障。Excel 库在导入时会尝试使用 NumPy。NumPy 从 2.4 起提高 Windows x64 预编译包的处理器要求，因此当前固定使用 2.3.5。续验检查应用启动、Excel 导出及图片去背景。 [上游变动](https://numpy.org/doc/stable/release/2.4.0-notes.html) · [当前实测](PROGRESS.md#2026-12-07--首发前续验)
- `tools/document/word_to_pdf.py` 检查输入，运行转换组件，验证输出。文件处理不依赖界面。
- `tools/pdf/source.py` 负责 PDF 读取检查。合并按文件顺序复制页面，拆分和提取按页码选择复制页面。 [pypdf 的页面复制说明](https://pypdf.readthedocs.io/en/stable/user/merging-pdfs.html)
- PDF 提取沿用单文件的保存逻辑。拆分先写齐一组文件，再把整组移到新文件夹，取消或写入失败时清理途中产生的文件。
- PDF 压缩复用 pypdf、Pillow 和安全保存逻辑。先复制文档，再压缩未编码的页面内容。均衡和较小文件两档只重新编码可安全处理的部分内嵌图像，保留页面、原有可选文字及复杂图像。仅保存实际变小且能重新读取的结果。 [pypdf 的压缩说明](https://pypdf.readthedocs.io/en/7.2.0/user/file-size.html)
- `tools/image/processing.py` 根据图片内容识别格式，应用图片的显示方向，处理透明区域，并复用单文件安全保存。图片工具共用后台批处理，每次只处理一张，单个文件失败后继续处理。 [Pillow 格式说明](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html) · [Pillow 方向调整说明](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose)
- `tools/image/ocr.py` 复用图片读取和方向校正，在白底合成透明图片后以灰度 BMP 通过二进制管道交给本机识别进程。Leptonica 以内存解码 BMP，避开 PNM 解码在 Windows 上使用临时目录时的路径编码限制。后台处理可取消或在超时后结束。日志不写入图片和识别文字。保存 TXT 复用同名保护。
- `tools/image/background.py` 复用图片读取和方向校正。识别时只向本机模型传入固定尺寸的图像，将结果放回原图显示尺寸，保留半透明边缘并与原图已有透明度合并。源图片和预览均在内存处理，确认保存才写透明 PNG，复用同名保护。处理及导出在后台运行。模型只使用 CPU，关闭运行库遥测。
- `tools/image/compression.py` 复用图片读取和编码设置。目标模式先尝试在原尺寸下选择质量，允许后才等比缩小。以实际编码字节数验收，只有文件体积减小且满足所选目标时才保存。
- `tools/image/id_photo.py` 在纠正照片方向后按比例取景。预览与导出共用裁剪坐标和背景逻辑。一寸与二寸采用常见的 25 × 35 毫米和 35 × 49 毫米，导出为 300 DPI JPG。更换背景时直接填充透明区域，或识别与图像边缘相连的近似纯色区域。固定像素尺寸复用已有的质量搜索和安全保存。 [常见冲印规格](https://exp.lnc.edu.cn/suite/portal/res?key=37113925) · [Pillow 裁剪缩放说明](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.resize)
- `tools/text/qrcode.py` 将内容校验、二维码图像生成和 PNG 保存与界面分离。生成过程复用 `core/output.py` 的同名保护，`ui/pages/qrcode.py` 用 `OperationTask` 在后台执行并展示真实预览和状态。
- `tools/file/excel_to_csv.py` 将工作簿检查与逐表导出分离。检查阶段统计行列和缺失公式缓存，导出阶段流式写入 CSV 并复用安全保存；`ui/pages/excel_to_csv.py` 用 `OperationTask` 读取工作簿、用 `BatchTask` 逐工作表导出，进度按实际完成数更新。
- `core/tool_registry.py` 定义工具元数据。主窗口用工具元数据和页面的映射生成首页工具入口与搜索。
- `core/task_manager.py` 在后台执行批量导入和转换，以及需要多个输入的合并。界面显示实际状态，合并可在读入文件之间取消，保存前再次检查取消。
- `core/output.py` 将已完成的文件放入用户选定目录。在同目录暂存后一次发布，遇到同名时保留原文件并追加编号。
- `ui` 负责首页、文件导入、保存位置、状态和打开结果。界面字符串预留 Qt 翻译入口，默认使用简体中文。

## 文件处理和隐私

每次转换使用独立的临时目录及 LibreOffice 用户配置，避免与已经开启的办公软件共享状态。FreeBox 以参数列表启动转换，限制每个文档的转换时间，取消时停止所属转换进程。应用日志只记录错误种类、退出状态等排查信息。

LibreOffice 读取专用配置，禁用宏执行、Writer 外部链接更新和自动更新。0.2.3 便携包用含宏和外链的四份样张完成断网对照验证。更新文档组件时，重跑这些样张。 [实测结果](PROGRESS.md) · [LibreOffice 批量加载](https://github.com/LibreOffice/core/blob/libreoffice-26-8/desktop/source/app/dispatchwatcher.cxx) · [宏安全设置](https://github.com/LibreOffice/core/blob/libreoffice-26-8/officecfg/registry/schema/org/openoffice/Office/Common.xcs) · [Writer 链接设置](https://github.com/LibreOffice/core/blob/libreoffice-26-8/officecfg/registry/schema/org/openoffice/Office/Writer.xcs)

## Windows 分发

从 1.0.0 起，构建时按微软清单校验 VS 2022 正式版运行库，并用其中的桌面 x64 文件替换打包工具自动收集的不同副本。Windows 自带的 UCRT 和 API 集不进入包。安装程序展示微软运行库使用条款，便携包根目录携带同一份条款。版本、许可与对应源码见[第三方声明](../THIRD_PARTY_NOTICES.md)。

在 Windows 本机打包和验收，先将实际验收的两种包、第三方源码及校验清单放入 GitHub 草稿，核对完整内容后再发布。发布证明把标签、提交和文件摘要联系起来。发布后的[自动核对](../.github/workflows/verify-release.yml)只读取和校验下载，不运行应用。该证明不提供 Windows 发布者签名。

构建机下载并校验官方 MSI，再用 lessmsi 提取文件。将 LibreOffice 程序及配套资料放在 FreeBox 可执行文件旁边，方便独立更新。构建脚本生成程序目录、便携 ZIP、可选的安装程序及 SHA-256。更换组件版本时重新做转换、取消、中文路径和打包回归。日常运行不需要下载引擎。

构建机用 `scripts/prepare_tesseract.py` 校验固定版本的 Tesseract、Leptonica 和两份模型的下载内容。将两套源码构建成单个 Windows x64 识别程序，不启用 LibCurl、训练工具和附加图片解码库。两份浮点模型共 27.2 MiB，随两种包放在 `FreeBox.exe` 同级的 `Tesseract` 目录。开发用组件放在 `.work/TesseractBest/`。旧整数模型在较老的模拟处理器上遇到非法指令，官方浮点模型用同一引擎和样张通过文件及二进制管道输入复验。更换版本或模型后应重跑中英混排、中文路径、取消及整包断网首用。 [当前实测](PROGRESS.md#2026-12-07--识别兼容修复与整包复验) · [第三方声明](../THIRD_PARTY_NOTICES.md) · [从源码构建](../README.md#从源码开发)

`scripts/prepare_background_model.py` 校验模型及上游许可文件，构建时将其放进 `FreeBox.exe` 同级的 `BackgroundModel`。同时收录实际装包的 ONNX Runtime、NumPy 及其第三方声明。程序从随包目录读取模型。 [第三方声明](../THIRD_PARTY_NOTICES.md)

安装版使用相同的应用目录，默认按当前用户安装，提供安装路径、开始菜单、可选桌面快捷方式和卸载。安装包使用 FreeBox 自有标识，只移除安装时登记的文件和快捷方式。发布前在干净 Windows 中验证断网、升级、系统签名提示和第三方许可。Qt 库保持动态链接，FreeBox 代码使用 MIT，转换组件保留上游版权声明、源码获取渠道和许可证。 [LibreOffice 许可证](https://www.libreoffice.org/licenses/) [Qt 许可证](https://doc.qt.io/qt-6/licensing.html) [Inno Setup 安装权限](https://jrsoftware.org/inno-setup/documentation/topic_setup_privilegesrequired.htm)

## 工具接入与维护

- 新工具沿用注册与搜索，耗时处理沿用可取消的后台任务，复用已有结果保存和同名保护。
- 批量重命名在后台检查文件身份、名称规则和冲突，按确认时的预览逐项执行。使用 Windows 不覆盖目标的改名操作，保留扩展名和内容。运行时的同名冲突单项失败，停止只影响剩余文件。该工具不新增依赖。
- 更新去背景模型或运行库时，重跑人物、物品、透明边缘、异常图片、取消和两种包的干净系统断网首用。
- 后续新增工具先在真实文件上验证输出正确性，再纳入 Windows 打包与沙盒多场景验收。 [首发路线图](ROADMAP.md#首发接续顺序)
