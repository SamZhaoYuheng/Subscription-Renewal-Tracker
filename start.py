import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
os.umask(0o077)
os.execv(
    sys.executable,
    [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.address=127.0.0.1",
        "--browser.gatherUsageStats=false",
        "--server.headless=false",
    ],
)
