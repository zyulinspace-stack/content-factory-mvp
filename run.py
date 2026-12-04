import pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parent
python=root/'.venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
if not python.exists(): raise SystemExit('Сначала выполните python setup.py')
raise SystemExit(subprocess.call([str(python),str(root/'server.py')],cwd=root))
