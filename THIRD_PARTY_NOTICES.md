# 第三方组件声明

FreeBox 源码使用 MIT。下表记录 Windows 包内的第三方组件。打包时将声明和许可证放入 `licenses`，并保留 LibreOffice 目录原有的 `license.txt`、`LICENSE.html`、`NOTICE` 和扩展组件的声明。

清单对应 0.2.3 开发预览包。处理器兼容包已核对随附的第三方许可文件。此次更换了 NumPy 的许可文件，其余 `licenses` 目录的第三方声明与上一候选包一致。正式分发前仍需核对微软运行库再分发条件和对应源码下载。 [首发分发要求](docs/PRD.md#73-外部依赖管理)

| 组件 | 使用的许可及对应源码 |
|---|---|
| CPython 3.12.10 | Python Software Foundation 许可证。单独提供随包 OpenSSL 3.0.16、zlib 1.3.1 和 XZ Utils 5.2.5 的条款。bzip2 与 libffi 的声明见 Python 许可证文件。 [Python 源码](https://www.python.org/downloads/release/python-31210/) · [OpenSSL 源码](https://github.com/openssl/openssl/tree/openssl-3.0.16) · [Python 所用源码版本](https://github.com/python/cpython/blob/v3.12.10/PCbuild/get_externals.bat) |
| Qt、PySide6 Essentials 和 Shiboken6 6.12.1 | 按 LGPLv3 使用。包内含 Qt Core、Gui、Widgets、Network、SVG 和 Windows 平台、图片格式、网络等插件。Qt 及绑定的第三方声明在 `licenses/Qt`。 [Qt 许可证](https://doc.qt.io/qt-6.12/licensing.html) · [Qt 源码](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/) · [PySide 和 Shiboken 源码](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/) |
| Mesa llvmpipe 11.2.2 和 LLVM 3.6 系列 | Qt 随附的 Windows 软件绘图组件 `opengl32sw.dll`。随包提供 Mesa 及 LLVM 的声明。 [Qt 的组件说明](https://wiki.qt.io/MesaLlvmpipe) · [Mesa 源码](https://archive.mesa3d.org/older-versions/11.x/11.2.2/) · [LLVM 源码](https://releases.llvm.org/download.html#3.6.2) |
| pypdf 7.2.0 | BSD-3-Clause。[源码](https://github.com/py-pdf/pypdf/tree/7.2.0) |
| Pillow 13.0.0 | MIT-CMU。Windows 安装包保留对应 Pillow 文件中的许可证全文，包括 libjpeg-turbo、libwebp、zlib-ng、FreeType 等随附组件的声明。[源码](https://github.com/python-pillow/Pillow/tree/13.0.0) · [预编译包](https://pypi.org/project/pillow/13.0.0/#files) |
| olefile 0.47 | BSD-style，原始版权和条款随包保留。[源码和许可证](https://github.com/decalage2/olefile/tree/v0.47) |
| qrcode 8.2 | BSD-3-Clause，包含从 pyqrnative 继承的原始声明，随包保留 `qrcode` 的许可证全文。[源码](https://github.com/lincolnloop/python-qrcode/tree/v8.2) |
| colorama 0.4.6 | BSD-3-Clause，作为 qrcode 的 Windows 传递依赖随包保留许可证。[源码](https://github.com/tartley/colorama/tree/0.4.6) |
| openpyxl 3.1.5 | MIT，读取工作簿与导出 CSV，不执行宏或更新外部链接。随包保留许可证全文。[源码](https://foss.heptapod.net/openpyxl/openpyxl/-/tree/3.1.5) |
| et-xmlfile 2.0.0 | MIT，作为 openpyxl 的传递依赖随包保留许可证。[源码](https://foss.heptapod.net/openpyxl/et-xmlfile/-/tree/2.0.0) |
| LibreOffice 26.8.3.1（Windows x64） | MPL 2.0 及随包列出的第三方条款。办公组件独立运行，随其保留 OpenSymbol 字体、词典和版权声明。 [项目许可证](https://www.libreoffice.org/licenses/) · [对应源码目录](https://download.documentfoundation.org/libreoffice/src/26.8.3/) |
| Tesseract 5.5.5（Windows x64） | Apache-2.0。由上游源码构建独立程序，关闭训练工具、网络和附加图片解码功能。版权和许可证保留在 `Tesseract/`。 [对应源码](https://github.com/tesseract-ocr/tesseract/tree/5.5.5) |
| Leptonica 1.87.0 | BSD-2-Clause。静态链接到识别程序，只启用内建图像处理。随包保留上游版权及许可证。 [对应源码](https://github.com/DanBloomberg/leptonica/tree/1.87.0) |
| Tesseract 简体中文和英文识别模型 | Apache-2.0。随包带 `chi_sim.traineddata`、`eng.traineddata` 和上游许可证。 [模型和许可证](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd) |
| BiRefNet Lite 图片去背景模型 | MIT。版权归 ZhengPeng（2024）及 Studio Ludens V.O.F.（2026）。采用 Studio Ludens 的 512 × 512 ONNX 轻量版，随包保留权重和导出物的 MIT 许可证。 [上游源码](https://github.com/ZhengPeng7/BiRefNet) · [作者对权重许可的确认](https://github.com/ZhengPeng7/BiRefNet/issues/316) · [固定版本及许可](https://huggingface.co/studioludens/birefnet-lite-512/tree/962e67969ec6acec9c19fab76acee4f5e22e990c) |
| ONNX Runtime 1.32.0（Windows x64 CPU） | MIT。采用官方 Python 二进制包，随包提供其 `LICENSE`、`ThirdPartyNotices.txt` 和 `Privacy.md`。FreeBox 仅启用本机 CPU 并关闭运行库遥测。 [预编译包及上游项目](https://pypi.org/project/onnxruntime/1.32.0/) |
| NumPy 2.3.5（Windows x64） | BSD-3-Clause 等。随包提供 NumPy 许可证和完整的随附组件声明，包括 OpenBLAS、LAPACK 及相关运行库条款。保留对缺少 x86-64-v2 指令的处理器配置的支持。 [对应源码](https://github.com/numpy/numpy/tree/v2.3.5) · [预编译包](https://pypi.org/project/numpy/2.3.5/) |
| Microsoft Visual C++ 和 Universal CRT 运行库 | 随 CPython、Qt 和 LibreOffice 提供的 x64 文件。分发者须用当前产物清单核对 Visual Studio 许可及允许分发的文件。 [微软分发说明](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170) · [Visual Studio 2022 分发清单](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution) |
| PyInstaller 6.22.3 | GPL 及应用打包例外。[上游条款](https://pyinstaller.org/en/stable/license.html) |

lessmsi 为构建工具，使用 MIT。[源码和许可证](https://github.com/activescott/lessmsi/tree/v2.12.9)

安装包使用 Inno Setup 7.1.1 生成。本轮用上游编译器的非商业模式构建开源预览包。[Inno Setup 发行版](https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1) · [源码许可证](https://github.com/jrsoftware/issrc/blob/is-7_1_1/license.txt)

## 获取源码和替换 Qt

正式发行时随包提供由项目维护的对应源码下载入口。当前对应 Qt 的 `qtbase`、`qtsvg`、`qtimageformats`，PySide 的 `pyside-setup`，以及 LibreOffice 的主体、词典、帮助和翻译源码归档。上游链接也供核对版本。 [Qt 开源分发要求](https://www.qt.io/development/open-source-lgpl-obligations) · [MPL 2.0 第 3 节](https://www.mozilla.org/en-US/MPL/2.0/#distribution-of-executable-form)

便携版解压后，可在应用关闭时替换 `_internal/PySide6` 和 `_internal/shiboken6` 下的兼容库与插件。安装版可备份应用目录后使用同样的方式替换。保留对应的文件名、目录层次、x64 架构和二进制接口。用户可为调试对 LGPL 组件的修改而检查这部分程序。
