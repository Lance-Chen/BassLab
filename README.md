# BassLab

面向 macOS 的本地贝斯扒谱工具。目标是让同一段录音生成四弦和五弦两版 TAB，能对着原曲慢放校正，再导出 Guitar Pro 5。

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

快速试跑可在项目目录执行 `.venv/bin/python demo.py`，把 exports/demo/phrase.wav 作为贝斯独轨导入。首次运行脚本会下载依赖，首次完整歌曲分轨还会下载模型。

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
python -m unittest -v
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
3. **Mac 练习界面**。计划使用 SwiftUI 和本地分析引擎。在 M2 上验证内存与耗时。支持文件导入、经许可的应用录音、原曲与贝斯独听、变速循环和手动改谱。
4. **曲目查找**。支持按歌名区分录音版本，接入获准下载的音视频链接。只有曲目信息时提示导入本地文件。

## 参与开发

提交指法问题时请附 MIDI 编号、调弦、实际输出和建议指法。请勿提交未获授权的歌曲、分轨或模型权重。

本仓库原创代码采用 [MIT 许可](LICENSE)。第三方模型、数据集及录音分别遵循各自的授权条款。
