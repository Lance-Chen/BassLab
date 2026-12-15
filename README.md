# BassLab · V0.8

在 Windows 或 Linux 上用浏览器扒贝斯谱。导入音频，试听原曲、贝斯或伴奏，切换四弦与五弦指法，下载可编辑的 Guitar Pro 5 文件。默认只监听本机，无账号、无付费 API。Web 版采用 FastAPI、原生 HTML 和 JavaScript，无需安装 Node.js。

## V0.8 试用

[20 项反馈优先级、完成状态和真歌对照方法](PRIORITIES.md) · [浏览器实测截图](practice.png)

- 五线谱与 TAB 默认上下对齐，支持切换、打印、全屏、主题和播放跟随。点击音符按 GP5 节拍跳转。
- 对漏音明显的歌曲，选择「完整模式」再点「按上方设置重新分析」。默认保留标准模式，重跑另存。复听标签包含短音、弱音和原曲补音候选。补音可能误收其他乐器，请对照原曲确认。
- 旧版本的曲库可继续使用。停掉旧服务，备份 library 后在原目录更新源码，保留 .web、library、FFmpeg 和模型。旧链接可手动重命名。移除任务会把文件夹移动到 library/.trash，停服后可移回。
- 视频搜索需主动发起。远端封面在浏览器按需加载，会向图片站点发出请求。国内源不能保证在所有网络下可访问。

## 首次部署与模型

Windows 可运行 `start-cn.cmd setup` 使用清华 PyPI 和 HF-Mirror，失败时模型会尝试官方源。默认 `start.cmd setup` 使用配置的 pip 源及官方模型源。Linux 可用 `sh start.sh setup`。去掉 setup 即启动。启动时执行 FFmpeg 检查、Torch 与音频库导入、权重 SHA-256 校验和模型加载。服务准备好后 /health 可用。YouTube 功能建议另装 [Deno](https://deno.com/) 并加入 PATH，缺少时本地扒谱仍可使用。

已有模型会从 Torch Hub 缓存复用，也可放在项目的 `models/955717e8-8726e21a.th`。首次下载约 80.2 MiB，支持服务端允许的断点续传；可通过 BASSLAB_MODEL_URL 指定可信 HTTPS 文件。缺少有效权重会阻止服务启动。校验值为 `8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4`。

个人离线迁移可在同系统、架构和 Python 版本的联网机器完成 setup 后执行 `.web\\Scripts\\python.exe offline.py` 或 `.web/bin/python offline.py`。复制项目源码和生成的 wheels、models 两个目录（无需复制虚拟环境），在已安装 Python 和 FFmpeg 的目标机器设置 PowerShell 的 `$env:BASSLAB_OFFLINE="1"` 或 Linux 的 `export BASSLAB_OFFLINE=1` 再运行启动脚本。此开关限制安装及权重下载，在线搜索、视频和封面仍需网络。Docker 需提前准备镜像，Compose 会挂载本地 models 目录。此工具未打包系统环境，依赖包请按各自许可使用。

## 快速启动

[下载源码 ZIP](https://github.com/Lance-Chen/BassLab/archive/refs/heads/main.zip) 并解压，或运行 `git clone https://github.com/Lance-Chen/BassLab.git`。在项目目录中选择下面任意一种方式，看到 Uvicorn 启动提示后访问 **http://127.0.0.1:8000**，点击「体验示例」即可验证安装。

### Windows 10 / 11 x64

安装 Python 3.12（含 py 启动器）和 FFmpeg，或在 PowerShell 运行

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Gyan.FFmpeg
```

重新打开终端，检查 `py -3.12 --version` 和 `ffmpeg -version`。双击解压目录中的 **start.cmd**，或运行 `.\start.cmd`。保持终端开启。

### Linux x86_64

推荐 Ubuntu 24.04 或 Debian 12，使用 Python 3.11 / 3.12。

```sh
sudo apt update
sudo apt install -y python3 python3-venv ffmpeg libsndfile1
sh start.sh
```

首次在 .web 内安装 PyTorch 和应用依赖，预留数 GB 磁盘。终端按 Ctrl+C 停止。端口冲突时，先在 PowerShell 设置 `$env:BASSLAB_PORT=8765` 或在 Linux 设置 `export BASSLAB_PORT=8765`，启动后访问对应端口。

### Docker Compose

需要 Docker Desktop（Linux 容器）或 Docker Engine 和 Compose v2。

```sh
docker compose up --build -d
docker compose logs -f
# 停止服务并保留数据
docker compose down
```

端口配置同上。曲库和模型保存在 bassdata 命名卷内。请勿使用 down -v，除非确实要删除全部数据。原生部署的曲库在 library/。更新前请先停服务并备份曲库；替换源码后重新运行脚本，或重新执行 Compose 构建。独立 Linux 主机可用 SSH 转发 `ssh -N -L 8000:127.0.0.1:8000 user@host` 后在本机浏览器访问。服务无身份验证，请勿直接暴露到公网。

## 练习流程

1. 拖入 MP3、WAV、FLAC、M4A、WebM 等文件，选择后立即提交。若已有分离好的贝斯，请提前勾选「已是贝斯独轨」。上传上限 200 MB，音频时长上限 20 分钟。
2. 也可通过浏览器麦克风或声卡录音，点击停止后分析。需要 localhost 或 HTTPS 及录音权限。系统内部声音取决于所选输入设备。
3. 在曲库搜索框输入歌名，展开「在线找歌」查询 B站或 YouTube 视频。点击结果只填入链接。支持标准 YouTube watch、youtu.be、B站 BV/av 页面与允许跨域读取的 HTTPS 音频直链。搜索或链接导入会联网，受站点策略、地区、JS 运行时与 yt-dlp 版本影响。仅处理获准使用的内容，失败时请导入本地文件。
4. 点击品位跳转，切换音轨和倍速。先设 A 再设 B 即可循环。图形谱按 GP5 节奏高亮，超出音域的音显示为休止并提供复听提示。两版指法同时生成。
5. 历史任务按时间排列，刷新后点击曲名重新打开。后台串行处理，关闭浏览器不影响服务中的任务。中断服务后未完成的任务需要重新提交。每次分析保留原曲 WAV 和生成文件，混音还会保留分轨，请留意磁盘占用。

Web 测试需安装 web.txt，执行 `python -m unittest`。命令行和 Mac 版只装 requirements.txt 时可执行 `python -m unittest test_audio test_rhythm test_basslab`。

## V0.3 · Mac 桌面预览版

需要 macOS 13 或更新版本、Xcode 命令行工具（含 Swift 5.9 或更新版本）与 Homebrew。首次使用请在终端执行

```sh
brew install python@3.12 ffmpeg
git clone https://github.com/Lance-Chen/BassLab.git
cd BassLab
bash BassLab.command
```

已有仓库可在项目根目录直接运行最后一行。启动脚本会在项目内创建 Python 环境、安装依赖、编译并打开应用。之后可双击 build/BassLab.app。它依赖旁边的项目文件，请保留目录结构，更新代码后重新执行启动脚本。

1. 拖入歌曲或选择文件。只有已分离的贝斯录音才勾选「已是贝斯独轨」。
2. 点击「生成两版谱」。自动测速有偏差时，关闭自动测速并指定 BPM 后重新生成。
3. 切换四弦和五弦查看文本指法。使用「打开 GP5」调用默认软件，或在 Finder 查看文件。每次结果单独保存在 ~/Music/BassLab 下。

快速试跑可在项目目录执行 `.venv/bin/python demo.py`，把 exports/demo/phrase.wav 作为贝斯独轨导入。首次运行脚本会下载依赖，启动应用前会准备模型。

## V0.2 · 本地音频转 GP5 和 TAB（实验版）

下载原创练习谱 · [四弦 GP5](examples/bass4.gp5) · [五弦 GP5](examples/bass5.gp5)

每次分析生成 bass4.gp5 和 bass5.gp5。固定 4/4 拍，从文件起点计拍，按十六分音符量化，自动补休止符和跨小节延音。超出音域的音在对应 GP5 中用休止符代替，请对照文本提示。落在同一格的起音只保留后一个。

速度取相邻起音间隔换算并折叠到 75–150 BPM 附近后的中位数，无有效间隔时默认 120。切分或密集音符可能导致倍速或半速误判。可在命令末尾加 `--bpm 98` 指定速度。rhythm.json 记录速度、合并数及每个音的起始格、结束格（不含）和原始音符序号，均从 0 开始。

命令行原型可用。准备 Python 3.11 或 3.12 和 FFmpeg。Mac 已安装 Homebrew 时可按以下步骤试跑。

```sh
brew install python@3.12 ffmpeg
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
python transcribe.py exports/demo/phrase.wav --stem -o exports/solo
python transcribe.py exports/demo/mix.wav -o exports/song
python -m unittest test_audio test_rhythm test_basslab
```

把 mix.wav 的路径换成自己的录音即可测试完整歌曲。普通模式使用 Demucs htdemucs，首次需联网下载约 80 MiB 权重，音频在本地处理。已有贝斯独轨可用 --stem 跳过分轨，仅需 NumPy、PyGuitarPro 和 FFmpeg。每次使用新的输出目录，演示音频只需生成一次。

- bass4.txt 和 bass5.txt 是两套指法。示例开头的 B0 在四弦版会提示超出音域。
- notes.json 保存 MIDI 编号及以秒计的 start、end。普通模式还保留 htdemucs 子目录中的贝斯与伴奏。
- 识别采用归一化自相关，按 10 毫秒步长检测稳定单音，过滤短于 70 毫秒的片段。连奏同音、快速音符、弱音和滑音可能合并或漏检。文本 TAB 暂无节奏排版。
- 当前在 Linux CPU 上验证了合成样本。M2 性能、真实歌曲准确率、Guitar Pro 客户端兼容性和图形客户端仍待验证。模型权重未随仓库分发。

## 单独试用指法算法

输入一串单音 MIDI 编号，终端会同时显示标准四弦 EADG 和五弦 BEADG 的文本谱。此命令不需要第三方依赖。

```sh
python3 basslab.py 23 28 31 33 35 38
```

这组练习从 B0 开始。五弦版的结果如下。

```text
G|------------------------|
D|---------------------0--|
A|-------------0---2------|
E|-----0---3--------------|
B|-0----------------------|
```

四弦版第一个位置会留空并提示超出音域。每列对应一个输入音符，列宽不代表时值。当前默认 21 品，通过动态规划减少换弦和品位移动，略偏好低品位。空弦暂按 0 品计算，实际手型仍需要试弹验证。

## 开发路线

1. **音频到谱**。先用带独立贝斯轨和参考 MIDI 的开放音频验证音高与起音，再比较 Demucs 分轨后 pYIN 和 Basic Pitch 的效果。单独统计低 B 弦的漏音和八度错误。
2. **节奏与导出**。保留原始时间，后续增加第一拍校准、变速和三连音。
3. **练习界面**。增加手动改谱、跨弦调整与练习段落标记。

## 参与开发

提交指法问题时请附 MIDI 编号、调弦、实际输出和建议指法。请勿提交未获授权的歌曲、分轨或模型权重。

本仓库原创代码采用 [MIT 许可](LICENSE)。第三方模型、数据集及录音分别遵循各自的授权条款。

网页内置 [alphaTab 1.6.1](https://github.com/CoderLine/alphaTab/tree/v1.6.1) 未修改发行文件，见 [MPL 2.0](vendor/LICENSE)、[附加声明](vendor/LICENSE.header) 和 [Bravura 字体许可](vendor/font/Bravura-OFL.txt)。
