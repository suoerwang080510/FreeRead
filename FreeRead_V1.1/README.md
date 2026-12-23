# FreeRead V1.1 · Windows 本地英文双语翻译工作台

本版基于 V1 源码完善。是可以在 Windows 试运行的源码交付版，**不是已经构建、签名或在 Windows 上验收的 Setup.exe**。默认使用 Argos 英译中模型，不需要 API Key，不调用 ChatGPT。首次安装依赖、模型和分句资源需要网络；完成后可尝试断网翻译。

## 一、普通 Windows 用户试用（Windows 10/11 x64）
1. 下载并解压完整 ZIP，不能在压缩包内直接双击启动。
2. 安装 Python 3.11 x64：https://www.python.org/downloads/ ，安装时保留 Python Launcher（py.exe）。
3. 双击 scripts 文件夹中的 install_windows.bat，等待依赖完成。
4. 双击 start_windows.bat。工作台应打开 http://127.0.0.1:8765/ 。若未打开请手动输入该地址；保留黑色终端窗口。
5. 点击右上角“安装 / 初始化模型”，同意联网下载。等待初始化完成；若失败，将鼠标悬停在按钮上查看错误，检查网络后重试。
6. 输入英文或导入 PDF、DOCX、UTF-8 TXT，点击开始翻译。结果逐段显示；可停止任务、修订中文、切换左右/上下布局、导出双语或纯中文 DOCX。
7. 关闭终端即可退出。历史、术语、插件连接码保存在 %LOCALAPPDATA%\FreeRead（默认路径）。

## 二、网页和划词翻译（Chrome / Edge）
1. 启动工作台，在“术语与插件”复制本机连接码。
2. 打开 chrome://extensions 或 edge://extensions，开启开发者模式，选择“加载已解压的扩展程序”，选本包 extension 文件夹。
3. 点击 FreeRead 插件图标，在输入框粘贴连接码并检查。
4. 在一般英文网页点击“翻译当前网页”；插件直接在段落后显示中文。每次最多选择250个常见正文元素，原文保留，可移除译文。
5. 选中网页文本后右键“FreeRead 翻译选中文字”，查看右下角结果。
6. 不支持浏览器内部页面、商店页面、某些受限页面、复杂 iframe、内建 PDF 阅读器；正文提取采用 article/main/常见段落的轻量规则，不等同于完整网页布局重建。网页版不直接抓取 URL，因此不会绕过登录或付费墙。

## 三、专业阅读
- 自定义术语：每行英文=中文，支持预置洪涝风险术语。数字、DOI、链接、部分数字引用及术语采用占位符尽力保护，模型改写占位符时返回警告并回退普通翻译。不能保证所有公式、数字、引文、语义正确。
- PDF：提取可复制文字；双栏、图表、数学符号和换行可能不准确，扫描件需先 OCR。
- Word：读取 DOCX 正文和表格文本并按顺序导出新文件；不保留原始版式、图片、公式或旧式 .doc。
- 文本：建议分段清晰。长段自动切分；逐段翻译和部分结果保存支持本机中断。
- 当前只提供 Argos 英译中，不声称达到付费大模型质量。没有进行真实模型的翻译质量评测（按需求优先开发）。

## 四、开发者制作 Windows 安装包
在 Windows x64 上先安装依赖，再运行 scripts/build_windows.bat。该脚本用 PyInstaller 构建 onedir 目录，收集资源和第三方许可。构建成功后检查 dist/FreeRead，复制整个目录到没有 Python 的干净 Windows 机器试运行。再安装 Inno Setup 6，打开并编译 packaging/FreeRead.iss，预期产物 release/FreeRead_Setup_1.1.exe。
此构建方案在当前 Linux 环境只能做源码检查；PyInstaller 对 Argos、Torch、Stanza 等动态依赖的收集可能需针对实际依赖版本修正。不要把这份源码 ZIP 当作成品安装包。
正式发布前必须验证模型首次下载、断网推理、干净机安装/卸载、Chrome/Edge 权限、文本/PDF/Word 导入导出、许可文本及模型授权。签名可降低 Windows SmartScreen 提示，可能有成本。不得要求用户关闭杀毒软件来运行。
详见 THIRD_PARTY.md。

## 五、本版技术验证
运行 python tests/test_app.py（先安装 requirements.txt，另需 httpx）。测试使用模拟翻译器，仅验证程序的接口、数据流、文档、术语保护、历史和鉴权，不表示 Argos 真实推理的速度或准确性已验证。


## 通过 GitHub 自动生成 Windows 安装包（无需本地 Python）
如果不希望在自己的电脑安装 Python，可将源码上传到 GitHub 仓库，按 `GITHUB_BUILD_GUIDE.md` 操作。GitHub Actions 会在云端 Windows 构建机上完成测试和安装包编译，最后提供 `FreeRead_Setup_1.1.1.exe` 下载 Artifact。当前工作流尚未在你的 GitHub 仓库运行。
