# 第三方组件及公开发布检查
本源码使用 Argos Translate（https://github.com/argosopentech/argos-translate）、FastAPI、Uvicorn、python-multipart、python-docx、pypdf 及其传递依赖。模型通过 Argos 官方索引由用户主动下载，不随本包提供；模型及训练资源许可须在捆绑或公开再分发前单独核验。pypdf 替换了上一版 PyMuPDF，减少 GPL 类许可证的分发顾虑，但仍须逐项核验实际安装的包。构建脚本收集已安装组件的许可文本及版本清单；该自动清单不是法律审核，无法保证涵盖所有二进制和模型。
公开发行者还需：确认品牌名称、完整依赖许可、实际模型许可、签名与分发渠道要求，以及 Chrome/Edge 商店政策。未上架的浏览器插件仅支持开发者模式手动加载，不是商店发布版本。软件不自动更新、不发送遥测，不调用收费翻译 API；初次安装模型和依赖需要联网。第三方组件可能有自己的资源下载流程。用户可关闭程序退出本地服务；卸载安装版默认保留 %LOCALAPPDATA%\FreeRead 下的历史数据和连接码。Argos 模型位于 Argos 用户数据目录，卸载时不擅自删除其他应用可能共享的模型。
