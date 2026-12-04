import pathlib, subprocess, sys, venv, shutil
root=pathlib.Path(__file__).resolve().parent
if sys.version_info<(3,10): raise SystemExit('Нужен Python 3.10+')
venv.create(root/'.venv',with_pip=True)
python=root/'.venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
subprocess.run([str(python),'-m','pip','install','-r',str(root/'requirements.txt')],check=True)
print('Готово. Запуск: python run.py')
print('FFmpeg:', 'доступен' if shutil.which('ffmpeg') and shutil.which('ffprobe') else 'установите отдельно: https://ffmpeg.org/download.html')
