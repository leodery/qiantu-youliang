"""Run with Windows Python. Keep developer data separate from the installed app."""
from pathlib import Path
import os, runpy, sys, tempfile
folder = Path(tempfile.mkdtemp()) if "--smoke" in sys.argv else Path(os.environ["LOCALAPPDATA"]) / "QiantuDev"
folder.mkdir(parents=True, exist_ok=True)
os.environ["QT_DATA_HOME"] = str(folder)
runpy.run_path(str(Path(__file__).with_name("native.py")), run_name="__main__")
