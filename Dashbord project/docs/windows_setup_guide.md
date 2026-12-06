# Windows Setup Guide

Detailed instructions for configuring and running the Quantitative Risk Pilot & Co-Pilot on Microsoft Windows 10/11.

---

## 1. PowerShell Execution Policy Configuration

By default, Windows blocks PowerShell script execution (preventing virtual environment activation scripts like `Activate.ps1` from running).

To allow local virtual environments to run cleanly:
1. Open PowerShell as Administrator or as your normal user.
2. Run:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```
3. Type `Y` (Yes) when prompted.

---

## 2. UTF-8 Console Encoding Setup

The application outputs currency symbols (`₹`, `paise`) and unicode indicator badges (`⏱️`, `🛡️`, `📈`). To prevent character corruption (`UnicodeEncodeError: 'charmap' codec can't encode characters`) on standard Windows Command Prompt or PowerShell:

### Add to your PowerShell Profile (Recommended):
Run:
```powershell
if (!(Test-Path $PROFILE)) { New-Item -Type File -Path $PROFILE -Force }
Add-Content $PROFILE "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8"
```

### Or Set Environment Variable in PowerShell Session:
```powershell
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
```

The application's Python entrypoints also automatically call:
```python
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
```

---

## 3. Python Virtual Environment Setup

Navigate to the project root directory:
```powershell
cd D:\Work\zerodha-mcp
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Once activated, your PowerShell prompt will show `(venv)`.

---

## 4. Install Dependencies

```powershell
pip install -r requirements.txt
```

If you encounter warnings regarding scripts installed to `AppData\Roaming\Python\Python314\Scripts` not being on PATH, simply run Python via module mode:
```powershell
python -m streamlit run web/app.py
```
This guarantees that Python uses the exact interpreter and packages regardless of Windows system PATH.

---

## 5. Running the Application on Windows

### Launch Streamlit Dashboard:
```powershell
python run_dashboard.py
```

### Run CLI Tools:
```powershell
# Seed local database
python cli.py seed --days 180

# Audit current market conditions
python cli.py audit --action SHORT

# Run backtest
python cli.py backtest --strategy dmi
```
