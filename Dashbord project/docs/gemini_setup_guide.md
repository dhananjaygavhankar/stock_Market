# Google Gemini Setup Guide

Integrating Google Gemini AI as an Active Quantitative Analyst and Double-Confirmation Gate.

---

## 1. Getting a Google Gemini API Key

1. Visit [Google AI Studio](https://aistudio.google.com/).
2. Sign in with your Google account.
3. Click **Get API key** and select or create a project.
4. Copy the generated key string (starts with `AIzaSy...`).

---

## 2. Configuring the Application

Open your `.env` file and set:
```env
GEMINI_API_KEY=AIzaSyYourGeneratedGeminiKeyHere
GEMINI_MODEL=gemini-2.5-flash
```

### Supported Models:
- `gemini-2.5-flash`: **Default recommended model**. Ultra-fast (< 500ms response time), cost-efficient, and highly reliable at structured JSON outputs.
- `gemini-2.5-pro`: Best for deep multi-turn analysis and complex macroeconomic synthesis.
- `gemini-4-hydrogen`: Next-generation reasoning model with extended thinking modes.

---

## 3. How the 4-Pillar AI Audit Gate Operates

When the Co-Pilot audits an active position or proposed order, it supplies real-time market data to Gemini in a structured mathematical format:

1. **Pillar 1: 15m DMI & ADX System**:
   - Compares exact +DI, -DI, ADX, and Directional Spread (`|+DI - -DI|`).
   - Rejects any trend trade if ADX < 20.0 or Spread < 5.0.
2. **Pillar 2: Classical Pivots & Structure**:
   - Evaluates price relative to Daily Pivot (P), S1, S2, R1, R2.
3. **Pillar 3: Volume Confirmation**:
   - Assesses current 15m volume against the 20-period Volume Moving Average (VMA).
4. **Pillar 4: Level-2 Order Depth & Spot Basis**:
   - Inspects Buy vs Sell queue imbalances and futures forward premium basis.

---

## 4. Structured Output & Calibrated Confidence

The Gemini AI client is instructed via schema enforcement to reply exclusively with structured JSON:

```json
{
  "verdict": "AFFIRMATIVE_SHORT",
  "confidence_score": 0.88,
  "pillar_1_dmi": "PASS",
  "pillar_2_pivots": "PASS",
  "pillar_3_volume": "PASS",
  "pillar_4_order_flow": "PASS",
  "mathematical_reasoning": "-DI (29.8) dominates +DI (14.2) with ADX at 28.5. Price rejected R1 pivot on 1.35x volume.",
  "suggested_sl_paise": 10.0,
  "suggested_t1_paise": 20.0,
  "suggested_t2_paise": 35.0
}
```

### Confidence Thresholds:
- **$\ge 0.80$ (High Confidence)**: All 4 pillars strictly aligned; suitable for 2-lot exposure.
- **$0.65 - 0.79$ (Moderate Confidence)**: 3 pillars aligned; suitable for 1-lot exposure only.
- **$< 0.65$ (Low / Conflicted)**: Execution blocked (`NO_TRADE_WAIT`).

---

## 5. Offline Heuristic Fallback

If `GEMINI_API_KEY` is omitted or the network is offline, the system seamlessly activates its built-in deterministic heuristic rule engine. It calculates the exact same mathematical filters without crashing or halting execution.
