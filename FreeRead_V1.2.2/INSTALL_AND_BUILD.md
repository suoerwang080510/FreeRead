# FreeRead V1.2.2 构建说明

## 环境
Windows x64 GitHub Actions runner、Python 3.11、Inno Setup 6。

## 构建
在 GitHub 仓库 Actions 中选择 **FreeRead V1.2.2 Windows offline installer**，点击 Run workflow。工作流依次安装固定依赖、下载并校验模型、运行单元测试和本地模型测试、PyInstaller 打包、运行冻结程序自检、生成并安装测试 Inno Setup 安装包。

## 产物
成功后下载 Artifacts 中的 `FreeRead-V1.2.2-Installer`，其中包括安装程序、SHA256 和测试报告。只有 workflow 全部通过才视为候选安装包构建成功。

## 本地运行测试
```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
真实翻译测试需要先运行 `python scripts/prepare_offline_model.py`，该步骤会联网下载固定哈希的公开模型，仅用于构建阶段。
