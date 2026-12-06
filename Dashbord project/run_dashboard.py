"""
Bootstrap Launcher for Streamlit Quantitative Trading & Stock AI Dashboard.
Automatically prefers the project virtual environment (.venv) when present.
"""

import sys
import subprocess
from pathlib import Path


def main():
    root_dir = Path(__file__).resolve().parent
    repo_root = root_dir.parent
    venv_python = repo_root / ".venv" / "Scripts" / "python.exe"
    python_exec = str(venv_python) if venv_python.exists() else sys.executable
    app_path = root_dir / "web" / "app.py"

    print("=" * 60)
    print("Launching Quantitative Trading Risk Pilot & Stock AI Dashboard...")
    print(f"Python: {python_exec}")
    print(f"Target: {app_path}")
    print("=" * 60)

    cmd = [
        python_exec, "-m", "streamlit", "run",
        str(app_path),
        "--server.headless=false",
        "--theme.base=dark",
    ]
    subprocess.run(cmd)


if __name__ == "__main__":
    main()
