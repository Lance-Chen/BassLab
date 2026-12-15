# BassLab

面向 macOS 的本地贝斯扒谱工具。目标是让同一段录音生成四弦和五弦两版 TAB，能对着原曲慢放校正，再导出 Guitar Pro 5。

## V0.1 · 本地音频转 TAB（实验版）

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

把 mix.wav 的路径换成自己的录音即可测试完整歌曲。普通模式使用 Demucs htdemucs，首次需联网下载约 80 MiB 权重，音频在本地处理。已有贝斯独轨可用 --stem 跳过分轨，仅需 NumPy 和 FFmpeg。每次使用新的输出目录，演示音频只需生成一次。

- bass4.txt 和 bass5.txt 是两套指法。示例开头的 B0 在四弦版会提示超出音域。
- notes.json 保存 MIDI 编号及以秒计的 start、end。普通模式还保留 htdemucs 子目录中的贝斯与伴奏。
- 识别采用归一化自相关，按 10 毫秒步长检测稳定单音，过滤短于 70 毫秒的片段。连奏同音、快速音符、弱音和滑音可能合并或漏检。TAB 暂无节奏排版。
- 当前在 Linux CPU 上验证了合成样本。M2 性能、真实歌曲准确率、GP5 导出和图形客户端仍待验证。模型权重未随仓库分发。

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
2. **节奏与导出**。保留原始时间，支持校准第一拍、休止符和延音。输出两份 GP5，回读验证定弦、弦号、品位和时值。
3. **Mac 练习界面**。计划使用 SwiftUI 和本地分析引擎。在 M2 上验证内存与耗时。支持文件导入、经许可的应用录音、原曲与贝斯独听、变速循环和手动改谱。
4. **曲目查找**。支持按歌名区分录音版本，接入获准下载的音视频链接。只有曲目信息时提示导入本地文件。

## 参与开发

提交指法问题时请附 MIDI 编号、调弦、实际输出和建议指法。请勿提交未获授权的歌曲、分轨或模型权重。

本仓库原创代码采用 [MIT 许可](LICENSE)。第三方模型、数据集及录音分别遵循各自的授权条款。
