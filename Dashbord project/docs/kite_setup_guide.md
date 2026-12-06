# Zerodha Kite Connect Setup Guide

Complete walk-through for provisioning, configuring, and authenticating Zerodha Kite Connect v3 for algorithmic trading.

---

## 1. Creating a Kite Connect Developer Account

1. Navigate to [Zerodha Kite Developer Portal](https://developers.kite.trade/).
2. Sign up or log in using your email and Zerodha Client ID.
3. Subscribe to the **Kite Connect** API (₹2,000/month standard subscription as set by Zerodha).
4. Click **Create New App**.

---

## 2. Configuring Your App Parameters

Fill in the application registration form:

- **App Name**: `Quantitative Risk Pilot`
- **Client ID**: Your 6-character Zerodha User ID (e.g., `AB1234`).
- **Redirect URL**: `http://127.0.0.1` or `http://localhost:8501`
- **Description**: Algorithmic quantitative execution engine and risk monitor.

Once created, you will see your credentials:
- **API Key** (e.g., `8z7tdtuqd9feqt6y`)
- **API Secret** (e.g., `o4z62ve8coc3w24wydy76513y0w5xqq7`)

Copy these into your `.env` file:
```env
KITE_API_KEY=your_api_key_here
KITE_API_SECRET=your_api_secret_here
```

---

## 3. Daily Authentication & Session Generation Workflow

Under Indian SEBI regulations, Kite Connect session tokens expire daily at 6:00 AM IST. Each morning, you must generate a fresh `access_token`.

### Step 1: Open Login URL in Browser
Navigate to your app's login URL:
```text
https://kite.zerodha.com/connect/login?v=3&api_key=YOUR_API_KEY
```
Log in using your Zerodha password and 6-digit TOTP (Google Authenticator / Kite App).

### Step 2: Extract `request_token`
After authentication, your browser will redirect to your configured Redirect URL:
```text
http://127.0.0.1/?status=success&request_token=izVaMWCVxHuUwYB2CD6JAWFMYGymJ33J&action=login
```
Copy the `request_token` value from the URL query string.

### Step 3: Exchange for `access_token`
You can exchange the request token using the included PowerShell helper or Python script.

#### Via PowerShell:
```powershell
$requestToken = "YOUR_REQUEST_TOKEN"

Get-Content .env | ForEach-Object {
    if ($_ -match '^([^#=]+)=(.*)$') {
        [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim())
    }
}

$raw = "$env:KITE_API_KEY$requestToken$env:KITE_API_SECRET"
$sha = [System.Security.Cryptography.SHA256]::Create()
$checksum = ([System.BitConverter]::ToString($sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($raw))) -replace '-', '').ToLower()

$res = Invoke-RestMethod -Uri "https://api.kite.trade/session/token" -Method Post -Headers @{ "X-Kite-Version" = "3" } -Body @{
    api_key       = $env:KITE_API_KEY
    request_token = $requestToken
    checksum      = $checksum
}

Write-Output "Access Token: $($res.data.access_token)"
```

#### Via Python:
```python
from integrations.kite_client import kite_client

session = kite_client.generate_session("YOUR_REQUEST_TOKEN")
print("Access token generated:", session["access_token"])
```

Paste the resulting `access_token` into your `.env` file:
```env
KITE_ACCESS_TOKEN=your_generated_access_token
```

---

## 4. Currency Derivatives (CDS) Special Rules

When trading Currency Futures (`USDINR26DECFUT`):

1. **Exchange Segment**: `CDS`.
2. **Product Type**: `NRML` (Overnight Positional) or `MIS` (Intraday).
3. **Tick Size**: `0.0025` (0.25 paise). All order prices and triggers must be exact multiples of 0.0025 (e.g. 93.4500, 93.4525). Our built-in `round_to_tick()` function guarantees 100% compliance.
4. **Lot Size**: 1 Lot = 1,000 Units of base currency ($1,000). A 10 paise move on 1 lot equals ₹100.
