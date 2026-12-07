# Quantitative Trading Intelligence & AI Stock Rise/Fall Predictor

A modular quantitative trading analytics suite, multi-broker risk pilot, and local ML + AI stock analysis agent for Indian financial markets (**NSE/BSE Equities** and **CDS Currency Derivatives**).

> **Advisory & Safety Notice:** This project is for quantitative research and educational analysis only. Live order routing is **disabled by default** (`ENABLE_LIVE_ORDER_ROUTING=false`). Predictions are probabilistic estimates, not financial advice or guaranteed returns.

---

## 1. Basic Requirements & Prerequisites

| Requirement | Minimum / Recommended | Notes |
| :--- | :--- | :--- |
| **Operating System** | Windows 10/11, macOS, or Linux | Commands below show Windows PowerShell (macOS/Linux equivalents noted). |
| **Python** | Python `3.10` – `3.14` (64-bit) | Includes prebuilt ML wheels (`scikit-learn`, `lightgbm`, `xgboost`). |
| **RAM / CPU** | 8 GB RAM recommended, multi-core CPU | ML walk-forward training runs fast locally on CPU (no GPU needed). |
| **Disk Space** | ~1.5 GB free | For `.venv` Python/ML dependencies and optional Node dependencies. |
| **Internet Access** | Required for live Yahoo Finance / Gemini API | Offline deterministic fallback works without internet on cached/local data. |
| **Gemini API Key *(Optional)*** | Free/paid key from Google AI Studio | Used for AI analyst narratives; works without it via Ollama or deterministic fallback. |
| **Ollama *(Optional)*** | Local [Ollama](https://ollama.com/) install | For 100% offline LLM synthesis (e.g., `ollama pull qwen2.5:7b`). |
| **Broker API *(Optional)*** | Zerodha Kite, Upstox, or Sahi | **Not required** for NSE stock predictions (`yfinance`) or paper backtesting. |
| **Node.js *(Optional)*** | Node.js `20+` (`npm`) | Only needed if you run the TypeScript Zerodha/Yahoo MCP server (`src/index.ts`). |

---

## 2. Quick Installation

```powershell
# 1. Open terminal in the repository root folder (where this README.md is located)
# 2. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install Python & ML dependencies
.\.venv\Scripts\python.exe -m pip install -r "Dashbord project\requirements.txt"
```

*(macOS / Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r "Dashbord project/requirements.txt"`)*

*(Optional — only if using the TypeScript MCP server):*
```powershell
cd "Dashbord project"
npm install
npm run build
cd ..
```

---

## 3. Environment Configuration (`.env`) & Secret Protection

**Never commit real API keys or `.env` files to Git.** All `.env` files (`.env`, `**/.env`, `*.env`, `.env.*`, `*.pem`, `*.key`, `*.db`, `.venv/`, `node_modules/`, `stock_ai/models_cache/`) are excluded in `.gitignore`, while `Dashbord project/.env.example` stays tracked as a safe template.

### Create Your Local `.env`
```powershell
Copy-Item "Dashbord project\.env.example" "Dashbord project\.env"
```

Edit `Dashbord project\.env` with your own values (leave broker keys blank to run in paper/free Yahoo Finance mode):

#### Core & AI Variables
| Variable | Example / Default | Purpose |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | `AIzaSy...` *(optional)* | Enables Google Gemini AI analysis (`gemini-3.5-flash-lite` / `3.8-flash` / `3.5-flash`). |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Preferred Gemini model (auto-falls back if unavailable). |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint for offline LLM reasoning. |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Installed Ollama model name. |
| `STOCK_AI_BACKEND` | `auto` | `auto` \| `gemini` \| `ollama` \| `deterministic`. |

#### Stock Predictor & Equity Risk Variables (Optional Overrides)
| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `STOCK_HISTORY_PERIOD` | `5y` | Historical lookback pulled from Yahoo Finance for walk-forward ML. |
| `EQUITY_CAPITAL` | `100000.0` | Capital budget (₹) used for NSE equity share sizing. |
| `EQUITY_RISK_PCT` | `0.015` | Max monetary risk fraction per trade (1.5% of capital). |
| `EQUITY_TICK_SIZE` | `0.05` | Exchange tick size for equity order rounding. |

#### Broker, Database & Futures Guardrails
| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `BROKER` | `ZERODHA` | Active broker adapter: `ZERODHA` \| `UPSTOX` \| `SAHI`. |
| `KITE_API_KEY`, `KITE_SECRET`, `KITE_ACCESS_TOKEN` | `""` | Zerodha Kite Connect v3 credentials (optional). |
| `ZERODHA_API_KEY`, `ZERODHA_API_SECRET`, `ZERODHA_ACCESS_TOKEN` | `""` | Used by the TypeScript MCP server (`Dashbord project/src/index.ts`). |
| `UPSTOX_*` / `SAHI_*` | `""` | Optional Upstox API v2 or Sahi gateway credentials. |
| `DATABASE_URL` | `sqlite:///market_data.db` | Local SQLite DB (or PostgreSQL URI). |
| `TARGET_SYMBOL`, `EXCHANGE`, `SEGMENT`, `TICK_SIZE` | `USDINR26DECFUT` / `CDS` / `NRML` / `0.0025` | Default instrument for the Futures Copilot & backtester. |
| `WORKING_CAPITAL`, `MAX_PERMITTED_LOTS`, `MAX_RISK_PER_TRADE`, `DAILY_LOSS_LIMIT` | `8800.0` / `2` / `200.0` / `250.0` | Hard risk guardrails for futures mode. |
| `ENABLE_LIVE_ORDER_ROUTING` | `false` | Keep `false` for advisory & paper simulation; set `true` only after validation. |

---

## 4. Basic Commands to Run the App

Run commands from the project root folder using `.venv\Scripts\python.exe`:

### A. Launch the Web Dashboard (Recommended)
```powershell
.\.venv\Scripts\python.exe "Dashbord project\run_dashboard.py"
```
Open **`http://localhost:8501`** in your browser:
- **Main Dashboard**: Portfolio KPIs, Monthly Returns Heatmap, Market Regime & Trade Distributions.
- **Stock AI Predictor** (`5_Stock_AI_Predictor`):
  - **Single Stock Predictor**: Enter any NSE/BSE ticker (e.g. `RELIANCE`, `TCS`, `INFY`) for `5d` / `10d` / `20d` rise/fall probabilities, walk-forward accuracy, ATR range, equity sizing, and AI commentary.
  - **Portfolio Holdings Analyzer**: Analyzes broker demat holdings or custom comma-separated tickers.
  - **NSE Opportunity Screener**: Scans NSE stocks by ML rise/fall probability, walk-forward accuracy, PE, and ROE.
- **Backtest Analytics** (`2_Backtest_Analytics`), **Strategy Lab** (`3_Strategy_Lab`), **Live Trading Copilot** (`1_Live_Trading_Copilot`), **System Health** (`4_System_Health`).

### B. Run From Command Line (CLI)
```powershell
cd "Dashbord project"

# 1. Seed 180 days of sample candles & trades into SQLite (needed once for backtest demo)
..\.venv\Scripts\python.exe cli.py seed --days 180

# 2. Predict rise/fall probabilities for any NSE/BSE stock
..\.venv\Scripts\python.exe cli.py predict --symbol RELIANCE --horizons 5,10,20 --backend auto

# 3. Offline deterministic forecast (no Gemini/Ollama needed)
..\.venv\Scripts\python.exe cli.py predict --symbol TCS --horizons 10 --backend deterministic

# 4. Analyze your broker portfolio or fallback watchlist
..\.venv\Scripts\python.exe cli.py portfolio --symbols RELIANCE,TCS,HDFCBANK --horizon 10

# 5. Screen NSE stocks for top rising or falling opportunities
..\.venv\Scripts\python.exe cli.py screen --bias RISE --horizon 10 --min-prob 42 --top 5

# 6. Run strategy backtest or 4-pillar audit
..\.venv\Scripts\python.exe cli.py backtest --strategy dmi
..\.venv\Scripts\python.exe cli.py audit --action SHORT
```

---

## 5. Testing & Verification Commands

```powershell
# 1. Offline pytest suite (fixes, equity sizing, causal features, ML predictor, relative paths)
.\.venv\Scripts\python.exe -m pytest "Dashbord project\tests\test_fixes_and_stock_ai.py" -v

# 2. Python quantitative analytics 12-module suite
.\.venv\Scripts\python.exe "Python logic\test_engine.py"

# 3. TypeScript MCP server typecheck & build (if Node.js installed)
cd "Dashbord project"; npm run check; npm run build; cd ..

# 4. Verify Git ignores all .env files, virtual environments, DBs, and caches before committing
git check-ignore -v "Dashbord project/.env" ".env" ".venv" "Dashbord project/market_data.db"
```

---

## 6. Repository Layout

- [`.gitignore`](.gitignore) — Protects `.env`, credentials, `.venv`, `node_modules`, DBs, caches
- [`README.md`](README.md) — Root quick-start, env reference, run & test guide
- [`GEMINI_USDINR_TRADING_INTELLIGENCE_SYSTEM_V4.md`](GEMINI_USDINR_TRADING_INTELLIGENCE_SYSTEM_V4.md)
- [`Python logic/`](Python%20logic/README.md) — Zero-lookahead quant library (indicators, regimes, risk, backtester, [`test_engine.py`](Python%20logic/test_engine.py))
- [`Dashbord project/`](Dashbord%20project/README.md) — Streamlit dashboard, CLI, MCP server & Stock AI Predictor
  - [`Dashbord project/.env.example`](Dashbord%20project/.env.example) — Safe environment variable template
  - [`Dashbord project/requirements.txt`](Dashbord%20project/requirements.txt) — Python + ML dependencies
  - [`Dashbord project/cli.py`](Dashbord%20project/cli.py) — Unified CLI (`seed`, `audit`, `backtest`, `predict`, `portfolio`, `screen`, `serve`)
  - [`Dashbord project/run_dashboard.py`](Dashbord%20project/run_dashboard.py) — Streamlit bootstrap launcher
  - Config (`Dashbord project/config/`): [`settings.py`](Dashbord%20project/config/settings.py), [`stock_ai_settings.py`](Dashbord%20project/config/stock_ai_settings.py)
  - Core (`Dashbord project/core/`): [`indicators.py`](Dashbord%20project/core/indicators.py), [`regime_engine.py`](Dashbord%20project/core/regime_engine.py), [`risk_manager.py`](Dashbord%20project/core/risk_manager.py), [`quant_bridge.py`](Dashbord%20project/core/quant_bridge.py)
  - Integrations (`Dashbord project/integrations/`): [`kite_client.py`](Dashbord%20project/integrations/kite_client.py), [`upstox_client.py`](Dashbord%20project/integrations/upstox_client.py), [`sahi_client.py`](Dashbord%20project/integrations/sahi_client.py), [`gemini_copilot.py`](Dashbord%20project/integrations/gemini_copilot.py)
  - Stock AI (`Dashbord project/stock_ai/`): [`data_provider.py`](Dashbord%20project/stock_ai/data_provider.py), [`feature_engine.py`](Dashbord%20project/stock_ai/feature_engine.py), [`ml_predictor.py`](Dashbord%20project/stock_ai/ml_predictor.py), [`ai_agent.py`](Dashbord%20project/stock_ai/ai_agent.py)
  - Web UI (`Dashbord project/web/`): [`app.py`](Dashbord%20project/web/app.py), [`1_Live_Trading_Copilot.py`](Dashbord%20project/web/pages/1_Live_Trading_Copilot.py), [`2_Backtest_Analytics.py`](Dashbord%20project/web/pages/2_Backtest_Analytics.py), [`4_System_Health.py`](Dashbord%20project/web/pages/4_System_Health.py), [`5_Stock_AI_Predictor.py`](Dashbord%20project/web/pages/5_Stock_AI_Predictor.py)
  - Tests (`Dashbord project/tests/`): [`test_fixes_and_stock_ai.py`](Dashbord%20project/tests/test_fixes_and_stock_ai.py)
  - Docs (`Dashbord project/docs/`): [`installation_guide.md`](Dashbord%20project/docs/installation_guide.md), [`windows_setup_guide.md`](Dashbord%20project/docs/windows_setup_guide.md), [`gemini_setup_guide.md`](Dashbord%20project/docs/gemini_setup_guide.md), [`streamlit_guide.md`](Dashbord%20project/docs/streamlit_guide.md)

---

## 7. Pre-Publish Checklist (Before Pushing Publicly)

1. Confirm `git status` does **not** list any `.env`, `.db`, `.venv`, or personal token/note files.
2. Search your staged files for any hardcoded API keys or secrets before running `git push`.
3. Keep `Dashbord project/.env.example` placeholder-only (`your_..._here`).
