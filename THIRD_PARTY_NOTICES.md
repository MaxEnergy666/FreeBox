# 第三方组件声明

FreeBox 源码使用 MIT。下表记录当前 Windows 预览包的主要第三方组件及对应上游。构建时复制 Python、Qt for Python、olefile、pypdf 和 Pillow 的许可证文件，并保留 LibreOffice 组件目录所带的 `license.txt`、`LICENSE.html`、`NOTICE` 和版权声明。

| 组件 | 使用的许可及对应源码 |
|---|---|
| CPython 3.12 | Python Software Foundation 许可证。[源码与许可证](https://www.python.org/downloads/source/) |
| PySide6 Essentials / Shiboken6 6.12.1 | 按 LGPLv3 使用，Qt 及其第三方部分的条款以对应源代码和声明为准。[Qt for Python 许可证](https://doc.qt.io/qtforpython-6/licenses.html) · [Qt 6.12.1 源码](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/) · [PySide 源码](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1) |
| pypdf 7.2.0 | BSD-3-Clause。[源码](https://github.com/py-pdf/pypdf/tree/7.2.0) |
| Pillow 13.0.0 | MIT-CMU。Windows 安装包保留对应 Pillow 文件中的许可证全文，包括 libjpeg-turbo、libwebp、zlib-ng、FreeType 等随附组件的声明。[源码](https://github.com/python-pillow/Pillow/tree/13.0.0) · [预编译包](https://pypi.org/project/pillow/13.0.0/#files) |
| olefile 0.47 | BSD-style，原始版权和条款随包保留。[源码和许可证](https://github.com/decalage2/olefile/tree/v0.47) |
| LibreOffice 26.8.3.1（Windows x64） | MPL 2.0 及随包列出的第三方条款。办公组件以独立可执行程序运行。[项目许可证](https://www.libreoffice.org/licenses/) · [对应源码目录](https://download.documentfoundation.org/libreoffice/src/26.8.3/) |
| Microsoft Visual C++ 运行库 | 本机预览使用官方 MSI 所带的 x64 文件。公开分发前核对适用的再分发许可。[微软分发说明](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170) |
| PyInstaller 6.22.3 | GPL 及应用打包例外。[上游条款](https://pyinstaller.org/en/stable/license.html) |

lessmsi 为构建工具，使用 MIT。[源码和许可证](https://github.com/activescott/lessmsi/tree/v2.12.9)

安装包使用 Inno Setup 7.1.1 生成。本轮用上游编译器的非商业模式构建开源预览包。[Inno Setup 发行版](https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1) · [源码许可证](https://github.com/jrsoftware/issrc/blob/is-7_1_1/license.txt)

公开发布前按实物清点 Qt 动态库与插件、Pillow 所带组件、微软运行库、办公组件及所带字体。保存与每次发行对应的源码副本或可持续获取路径，以及适用的声明和许可证全文。核对 Qt 动态库的替换方式和微软运行库的分发条件。
