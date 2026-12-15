@echo off
setlocal
set "PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple"
set "BASSLAB_MODEL_URL=https://hf-mirror.com/JosefKuchar/Demucs/resolve/main/955717e8-8726e21a.th"
call "%~dp0start.cmd" %*
