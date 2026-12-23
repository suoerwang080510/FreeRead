# 在 GitHub 上自动生成 FreeRead_Setup.exe

本项目已提供 Windows GitHub Actions 工作流：`.github/workflows/windows-installer.yml`。

## 你只需要操作一次

1. 登录 GitHub，创建一个新仓库，例如 `FreeRead`。如计划公开分发，仓库可设为 Public。
2. 将本 ZIP 解压后的 **FreeRead_V1.1 文件夹内全部内容** 上传到仓库根目录（包括隐藏的 `.github` 文件夹）。
3. 打开仓库的 **Actions** 页面，选择 **Build FreeRead Windows installer**。
4. 点击 **Run workflow**，再点击绿色的 **Run workflow** 确认。
5. 等待 Windows 构建完成。成功后打开该次运行页面底部的 **Artifacts**，下载 `FreeRead-Windows-Setup-...`。
6. 解压下载的 Artifact，即可取得 `FreeRead_Setup_1.1.1.exe`。

## 发布正式版本

代码推送完成后，可在仓库创建并推送 `v1.1.1` 标签。工作流会自动构建安装程序，并在 GitHub Releases 创建版本发布。

## 重要说明

- 当前工作流会先运行自动化测试，再使用 GitHub 提供的 Windows 构建机打包。
- GitHub Actions 的构建结果只是安装包构建成功，不等于已在多台真实电脑完成兼容性验收。
- 首次模型下载需要网络；模型安装成功后才可断网翻译。
- 发布前仍需核对 Argos 模型包及全部依赖许可证。不要在未经授权核验时将模型文件预先捆绑进公开安装包。
- Windows SmartScreen 可能对未签名程序显示警告。不要要求使用者关闭杀毒软件；正式公开分发建议评估代码签名。
- 当前没有连接到可写的 GitHub 仓库，因此此包包含工作流和说明，但尚未替你上传到 GitHub，也没有生成 EXE。
