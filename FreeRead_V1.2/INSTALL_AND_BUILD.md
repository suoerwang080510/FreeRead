# V1.2 上传与构建步骤

1. 在 GitHub 仓库根目录创建 `FreeRead_V1.2` 文件夹。
2. 将本压缩包中的 `FreeRead_V1.2` 目录内全部内容上传到仓库的 `FreeRead_V1.2/`。
3. 将 `.github/workflows/windows-v1.2.yml` 上传到仓库根目录 `.github/workflows/`。
4. 在 GitHub Actions 中选择 `FreeRead V1.2 Windows offline candidate`，点击 Run workflow。
5. 下载 Artifact 只能视为构建候选版；完成干净 Windows 断网验收及许可证核查后才能正式发布。

注意：不要把补丁里的 `.github` 文件夹放进 `FreeRead_V1.2/.github`，工作流必须在仓库根目录 `.github/workflows/`。
