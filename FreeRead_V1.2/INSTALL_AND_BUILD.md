# GitHub 云端构建 V1.2.1
仓库根目录保持原 FreeRead_V1.1 不动。使用 ZIP 中 FreeRead_V1.2 文件夹覆盖同名目录中的文件，再完整替换 .github/workflows/windows-v1.2.yml（可用独立同名 YAML）。不要把 ZIP 本身作为源文件上传，不需要上传 assets/models。

在仓库 Actions 左侧选择 FreeRead V1.2.1 Windows offline installer，点击 Run workflow。构建机：Windows x64、Python 3.11。依次安装固定版本直接依赖、下载固定官方归档、校验 SHA256、只提取 CT2/SPM 及元数据、执行单元/API测试与真实翻译、PyInstaller 打包、复制 app-local VC CRT、冻结程序自测、Inno Setup 打包、静默安装、自测安装后的程序。
所有阶段都通过后才上传 FreeRead-V1.2-Installer-Candidate，内含安装程序、SHA256、四份自测报告（源码、冻结 EXE、安装后 EXE、真实本机 HTTP 服务）。若失败，查看红色步骤的具体错误及诊断工件（如果有）。

## 本地开发（不要求用户执行）
python -m pip install -r requirements.txt
python scripts/prepare_offline_model.py
python -m unittest discover -s tests -v
python launch.py --self-test self-test.json
python launch.py

也可使用 --archive 路径复用经 SHA256 校验的原始 .argosmodel，不会放宽校验。仅构建时需要网络。模型原始归档约 70.7 MB，程序内解包模型约 84.9 MB，不再携带 Stanza/PT 文件。最终安装包大小以 Actions 实测为准。

## 发布限制
Windows 自测在 GitHub Windows runner 上执行，不能代替普通 Windows 10/11 无 Python、无已有 VC runtime 的干净机器断网验收；测试防止 Python socket/DNS 外联，但不是 OS 级断网试验。安装器目前无 Authenticode 签名，Windows 可能提示未知发布者；公开发布前需核实签名/许可/浏览器扩展实测及实际翻译质量。不要关闭安全软件。只从可信仓库下载。
