# Installation Guide

Comprehensive setup and installation instructions for the Quantitative Risk Pilot & Execution Engine.

---

## 1. System Prerequisites

Before installing, ensure your environment meets the minimum requirements:

- **Python**: Version 3.10, 3.11, 3.12, 3.13, or 3.14 (64-bit).
- **Package Manager**: `pip` (version 23.0+) or `uv`.
- **Operating System**: Windows 10/11, macOS (Apple Silicon or Intel), or Linux (Ubuntu 20.04+).
- **RAM**: Minimum 4GB (8GB recommended for running backtests and Streamlit simultaneously).
- **Disk Space**: At least 500MB free space.

---

## 2. Clone or Navigate to the Project

Open your terminal or PowerShell in the `./Dashbord project` directory:

```powershell
cd "Dashbord project"
```

---

## 3. Create a Virtual Environment

It is strongly recommended to isolate dependencies inside a virtual environment:

### Windows (PowerShell):
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### macOS / Linux (Bash / Zsh):
```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 4. Install Dependencies

Install all pinned production packages via `requirements.txt`:

```bash
pip install -r requirements.txt
```

Verify that the core dependencies are loaded properly:
```bash
python -c "import streamlit, plotly, sqlalchemy, pandas, numpy, google.genai; print('All core libraries verified!')"
```

---

## 5. Configure Environment Variables

Create your `.env` file by copying `.env.example`:

### Windows (PowerShell):
```powershell
Copy-Item .env.example .env
```

### macOS / Linux:
```bash
cp .env.example .env
```

Open `.env` and fill in your API credentials:
```env
KITE_API_KEY=your_kite_api_key_here
KITE_API_SECRET=your_kite_api_secret_here
KITE_ACCESS_TOKEN=your_daily_access_token_here
GEMINI_API_KEY=your_google_gemini_api_key_here
DATABASE_URL=sqlite:///market_data.db
```

*(Note: If you do not have live Zerodha Kite credentials, the engine automatically operates in high-fidelity simulation mode with zero runtime errors).*

---

## 6. Initialize and Seed the Database

Run the database seeder to generate 180 days of realistic 15-minute and daily candle data, simulated trades, backtest runs, and market regimes:

```bash
python cli.py seed --days 180
```

---

## 7. Launch the Application

### Option A: Launch Interactive Streamlit Web Dashboard
```bash
python run_dashboard.py
# or
streamlit run web/app.py
```
Open your browser at `http://localhost:8501`.

### Option B: Run Command-Line Audit
```bash
python cli.py audit --action SHORT
```

### Option C: Run Command-Line Backtest
```bash
python cli.py backtest --strategy dmi
```
