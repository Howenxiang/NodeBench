# NodeBench

基于 Mihomo 的订阅节点测速与出口 IP 检测工具。

**Windows x64 · v1.7 · by HWX.**

![NodeBench 实际运行界面](docs/preview.png)

截图来自 NodeBench v1.7 实际运行。三行结果分别使用 Cloudflare、Speedtest.net 和 Netflix FAST.com，在同一台电脑上通过 Mihomo 直连测速。每次只测一行，底部进度显示最后一次任务。

## 功能

- 点击「＋」逐行添加订阅，支持多行粘贴、拖入文件和自定义名称。不同订阅的同名节点分别统计。
- 选择 Cloudflare、Speedtest.net 或 Netflix FAST.com，设置测速时长、单节点流量上限和 1–4 路并发。
- 使用 Ping0 查询出口 IP、归属地、ASN 和运营商。单独检测自动使用最多 4 路并发。
- 按订阅名、节点名或 IP 搜索，右键重测单个节点，导出 CSV。

## 从源码运行

使用 Windows x64 和 Python 3.12。在项目目录打开 PowerShell，执行以下命令。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/get_mihomo.py
.\.venv\Scripts\python.exe src/main.py
~~~

下载脚本从 [Mihomo 官方发布页](https://github.com/MetaCubeX/mihomo/releases/tag/v1.19.35) 获取 Windows amd64 compatible 版，校验压缩包 SHA-256 后写入 src/nodebench/mihomo.exe。已有同名文件时会停止，保留原文件。

## 打包

在项目目录打开命令提示符（cmd），执行以下命令。生成的单文件程序位于 dist 目录。

~~~bat
call .venv\Scripts\activate.bat
scripts\build.bat
~~~

## 使用说明

1. 填写订阅链接或选择文件，勾选要加载的订阅，点击「解析已选」。重新解析会清空之前的测速结果。
2. 筛选并勾选节点，点击「开始测速」或「Ping0 检测」。任务只处理当前可见且勾选的节点。
3. 切换「测速结果」和「出口 IP」查看详情。CSV 包含所有已有结果。

每个节点使用单连接下载，首字节耗时包含连接建立时间。多路测速共享本机带宽。默认每个节点最多读取 32 MiB 测速正文，实际流量还包括握手、选站、缓冲和重试。动态出口或分流可能让 Ping0 和测速站看到不同的 IP。

## 开发与验证

| 路径 | 内容 |
| --- | --- |
| [src/main.py](src/main.py) | Windows 桌面应用入口 |
| [src/nodebench/](src/nodebench/) | 主窗口、控件、订阅管理和测速引擎 |
| [src/nodebench/assets/](src/nodebench/assets/) | 窗口图标和控件图形 |
| [scripts/](scripts/) | Mihomo 下载校验、Windows 打包 |
| [tests/](tests/) | 无需真实订阅的离线回归测试 |
| [licenses/](licenses/) | 第三方许可证 |

安装依赖后，在项目根目录运行测试。

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

[版本记录](docs/CHANGELOG.md) · [维护说明](docs/CONTRIBUTING.md)

## 隐私与依赖

订阅链接在界面中明文显示。默认不保存订阅，勾选「记住订阅」并解析后使用 Windows 当前用户凭据加密保存。分享截图或 CSV 前请检查订阅凭据、节点名和出口 IP。

NodeBench 使用 Python、PySide6 和 Requests，打包使用 PyInstaller。Mihomo 为独立运行的第三方内核，仓库未包含其可执行文件。参见 [Mihomo 源码](https://github.com/MetaCubeX/mihomo/tree/v1.19.35) 和 [Mihomo 许可证](licenses/Mihomo-GPL-3.0.txt)。
