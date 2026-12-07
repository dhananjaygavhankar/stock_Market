import 'dotenv/config';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { KiteConnect } from 'kiteconnect';
import * as z from 'zod/v4';
import YahooFinance from 'yahoo-finance2';
const yf = new YahooFinance({ suppressNotices: ['yahooSurvey'] });
const server = new McpServer({
    name: 'zerodha-mcp',
    version: '1.0.0',
});
const validIntervals = ['minute', 'day', '3minute', '5minute', '10minute', '15minute', '30minute', '60minute'];
function requireEnv(name) {
    const value = process.env[name];
    if (!value || value.trim() === '') {
        throw new Error(`Missing required environment variable: ${name}`);
    }
    return value;
}
function createKiteClient() {
    let apiKey = process.env.ZERODHA_API_KEY ?? '';
    let accessToken = process.env.ZERODHA_ACCESS_TOKEN ?? '';
    try {
        const __dirname = path.dirname(fileURLToPath(import.meta.url));
        const projectRoot = path.resolve(__dirname, '..');
        const repoRoot = path.resolve(projectRoot, '..');
        const candidates = [
            path.join(process.cwd(), '.env'),
            path.join(projectRoot, '.env'),
            path.join(repoRoot, '.env'),
        ];
        for (const envPath of candidates) {
            if (fs.existsSync(envPath)) {
                const lines = fs.readFileSync(envPath, 'utf8').split(/\r?\n/);
                for (const line of lines) {
                    const match = line.match(/^([^#=]+)=(.*)$/);
                    if (match) {
                        const k = match[1].trim();
                        const v = match[2].trim();
                        if (k === 'ZERODHA_ACCESS_TOKEN' && v)
                            accessToken = v;
                        if (k === 'ZERODHA_API_KEY' && v)
                            apiKey = v;
                    }
                }
                break;
            }
        }
    }
    catch (e) { }
    if (!apiKey) {
        throw new Error('Missing ZERODHA_API_KEY. Set it in your environment or .env file.');
    }
    const client = new KiteConnect({ api_key: apiKey });
    if (accessToken) {
        client.setAccessToken(accessToken);
    }
    return client;
}
async function withClient(operation, context) {
    const client = createKiteClient();
    try {
        return await operation(client);
    }
    catch (error) {
        const message = error instanceof Error ? error.message : (typeof error === 'object' ? (error.message || JSON.stringify(error)) : String(error));
        throw new Error(`${context}: ${message}`);
    }
}
function toYahooSymbol(symbol) {
    const clean = symbol.trim().toUpperCase().replace(/^NSE:/, '');
    if (clean.startsWith('BSE:')) {
        return `${clean.replace(/^BSE:/, '')}.BO`;
    }
    const indexMap = {
        'NIFTY 50': '^NSEI',
        NIFTY: '^NSEI',
        'NIFTY BANK': '^NSEBANK',
        BANKNIFTY: '^NSEBANK',
        SENSEX: '^BSESN',
    };
    if (indexMap[clean]) {
        return indexMap[clean];
    }
    return clean.endsWith('.NS') || clean.endsWith('.BO') || clean.startsWith('^') || clean.includes('=') || clean.includes('-')
        ? clean
        : `${clean}.NS`;
}
server.registerTool('get_login_url', {
    description: 'Generate the Kite login URL so the user can authorize the app and get a request token.',
    inputSchema: {},
}, async () => {
    const client = createKiteClient();
    return {
        content: [
            {
                type: 'text',
                text: JSON.stringify({ login_url: client.getLoginURL() }, null, 2),
            },
        ],
    };
});
server.registerTool('generate_session', {
    description: 'Generate a new Zerodha session from a request token and store the token for later API calls.',
    inputSchema: {
        request_token: z.string().describe('The request token from the Kite login redirect.'),
        api_secret: z.string().optional().describe('Optional override for ZERODHA_API_SECRET.'),
    },
}, async ({ request_token, api_secret }) => {
    const apiKey = requireEnv('ZERODHA_API_KEY');
    const client = new KiteConnect({ api_key: apiKey });
    const secret = api_secret ?? process.env.ZERODHA_API_SECRET ?? requireEnv('ZERODHA_API_SECRET');
    const response = await client.generateSession(request_token, secret);
    client.setAccessToken(response.access_token);
    process.env.ZERODHA_ACCESS_TOKEN = response.access_token;
    return {
        content: [
            {
                type: 'text',
                text: JSON.stringify({
                    status: 'success',
                    user_id: response.user_id,
                    access_token: response.access_token,
                    refresh_token: response.refresh_token,
                }, null, 2),
            },
        ],
    };
});
server.registerTool('get_profile', {
    description: 'Fetch the authenticated user profile and account margins from Zerodha.',
    inputSchema: {},
}, async () => {
    const data = await withClient(async (client) => {
        const profile = await client.getProfile();
        const margins = await client.getMargins();
        return { profile, margins };
    }, 'Failed to fetch profile');
    return {
        content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
    };
});
server.registerTool('get_instruments', {
    description: 'Get a list of trading instruments for a given exchange.',
    inputSchema: {
        exchange: z.enum(['NSE', 'BSE', 'NFO', 'BFO', 'CDS', 'MCX']).optional().describe('The exchange to fetch instruments for.'),
        search: z.string().optional().describe('Optional substring filter on tradingsymbol or name (e.g. "USDINR").'),
    },
}, async ({ exchange, search }) => {
    const data = await withClient(async (client) => client.getInstruments(exchange), 'Failed to fetch instruments');
    const filtered = search
        ? data.filter((item) => {
            const q = search.trim().toUpperCase();
            return (String(item.tradingsymbol ?? '').toUpperCase().includes(q) ||
                String(item.name ?? '').toUpperCase().includes(q));
        })
        : data;
    return {
        content: [{ type: 'text', text: JSON.stringify(filtered.slice(0, 100), null, 2) }],
    };
});
server.registerTool('get_ltp', {
    description: 'Get the last traded price (LTP) for one or more instrument symbols in exchange:symbol format.',
    inputSchema: {
        instruments: z.array(z.string()).min(1).describe('Array of instruments like ["NSE:RELIANCE", "NSE:TCS"]'),
    },
}, async ({ instruments }) => {
    const data = await withClient(async (client) => client.getLTP(instruments), 'Failed to fetch LTP');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('get_quote', {
    description: 'Fetch live quote data for one or more instruments.',
    inputSchema: {
        instruments: z.array(z.string()).min(1).describe('Array of instruments like ["NSE:RELIANCE", "NSE:SBIN"]'),
    },
}, async ({ instruments }) => {
    const data = await withClient(async (client) => client.getQuote(instruments), 'Failed to fetch quote');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('get_historical_data', {
    description: 'Fetch candle history for a specific instrument and interval.',
    inputSchema: {
        instrument_token: z.union([z.number(), z.string()]).describe('Instrument token or symbol identifier'),
        interval: z.enum(validIntervals).describe('Candle interval.'),
        from_date: z.string().describe('Start date in YYYY-MM-DD HH:MM:SS format or a Date string.'),
        to_date: z.string().describe('End date in YYYY-MM-DD HH:MM:SS format or a Date string.'),
        continuous: z.boolean().optional().describe('Whether to fetch continuous futures/options data.'),
        oi: z.boolean().optional().describe('Whether to include open interest in the response.'),
    },
}, async ({ instrument_token, interval, from_date, to_date, continuous, oi }) => {
    const data = await withClient(async (client) => client.getHistoricalData(instrument_token, interval, from_date, to_date, continuous, oi), 'Failed to fetch historical data');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('get_orders', {
    description: 'Get all active and historical orders for the authenticated account.',
    inputSchema: {},
}, async () => {
    const data = await withClient(async (client) => client.getOrders(), 'Failed to fetch orders');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('get_positions', {
    description: 'Get net and day positions for the account.',
    inputSchema: {},
}, async () => {
    const data = await withClient(async (client) => client.getPositions(), 'Failed to fetch positions');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('get_holdings', {
    description: 'Get long term equity holdings in the demat account portfolio.',
    inputSchema: {},
}, async () => {
    const data = await withClient(async (client) => client.getHoldings(), 'Failed to fetch holdings');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('place_order', {
    description: 'Place a new trading order.',
    inputSchema: {
        variety: z.enum(['regular', 'co', 'amo', 'iceberg', 'auction']).describe('Order variety.'),
        exchange: z.enum(['NSE', 'BSE', 'NFO', 'BFO', 'CDS', 'MCX']).describe('Exchange to trade on.'),
        tradingsymbol: z.string().describe('Trading symbol, e.g. RELIANCE or INFY.'),
        transaction_type: z.enum(['BUY', 'SELL']).describe('BUY or SELL.'),
        quantity: z.number().positive().describe('Order quantity.'),
        product: z.enum(['MIS', 'NRML', 'CNC']).describe('Product code.'),
        order_type: z.enum(['LIMIT', 'MARKET', 'SL', 'SL-M']).describe('Order type.'),
        price: z.number().optional().describe('Limit order price.'),
        trigger_price: z.number().optional().describe('SL or trigger price.'),
        validity: z.enum(['DAY', 'IOC']).optional().describe('Order validity.'),
        disclosed_quantity: z.number().optional().describe('Disclosed quantity.'),
        tag: z.string().optional().describe('Optional order tag.'),
    },
}, async ({ variety, exchange, tradingsymbol, transaction_type, quantity, product, order_type, price, trigger_price, validity, disclosed_quantity, tag }) => {
    const data = await withClient(async (client) => client.placeOrder(variety, {
        exchange,
        tradingsymbol,
        transaction_type,
        quantity,
        product,
        order_type,
        price,
        trigger_price,
        validity,
        disclosed_quantity,
        tag,
    }), 'Failed to place order');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('modify_order', {
    description: 'Modify an open order.',
    inputSchema: {
        variety: z.enum(['regular', 'co', 'amo', 'iceberg', 'auction']).describe('Order variety.'),
        order_id: z.union([z.number(), z.string()]).describe('Order ID to modify.'),
        quantity: z.number().optional().describe('New quantity.'),
        price: z.number().optional().describe('New price.'),
        order_type: z.enum(['LIMIT', 'MARKET', 'SL', 'SL-M']).optional().describe('New order type.'),
        validity: z.enum(['DAY', 'IOC']).optional().describe('New validity.'),
        disclosed_quantity: z.number().optional().describe('New disclosed quantity.'),
        trigger_price: z.number().optional().describe('New trigger price.'),
        parent_order_id: z.string().optional().describe('Parent order ID for multi-leg orders.'),
    },
}, async ({ variety, order_id, quantity, price, order_type, validity, disclosed_quantity, trigger_price, parent_order_id }) => {
    const data = await withClient(async (client) => client.modifyOrder(variety, order_id, {
        quantity,
        price,
        order_type,
        validity,
        disclosed_quantity,
        trigger_price,
        parent_order_id,
    }), 'Failed to modify order');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('cancel_order', {
    description: 'Cancel an open order.',
    inputSchema: {
        variety: z.enum(['regular', 'co', 'amo', 'iceberg', 'auction']).describe('Order variety.'),
        order_id: z.union([z.number(), z.string()]).describe('Order ID to cancel.'),
        parent_order_id: z.string().optional().describe('Parent order ID for multi-leg orders.'),
    },
}, async ({ variety, order_id, parent_order_id }) => {
    const data = await withClient(async (client) => client.cancelOrder(variety, order_id, parent_order_id ? { parent_order_id } : undefined), 'Failed to cancel order');
    return { content: [{ type: 'text', text: JSON.stringify(data, null, 2) }] };
});
server.registerTool('get_yf_historical_data', {
    description: 'Fetch free historical OHLCV candle data from Yahoo Finance for NSE/BSE stocks and indices (use instead of paid Kite historical API).',
    inputSchema: {
        symbol: z.string().describe('Zerodha or Yahoo ticker e.g. RELIANCE, INFY.NS, NIFTY 50'),
        period1: z.string().describe('Start date in YYYY-MM-DD format e.g. 2026-05-01'),
        period2: z.string().optional().describe('End date in YYYY-MM-DD format (defaults to today)'),
        interval: z
            .enum(['1m', '5m', '15m', '1h', '1d', '1wk', '1mo'])
            .default('1d')
            .describe('Candle interval (intraday <1d limited to last 60 days)'),
    },
}, async ({ symbol, period1, period2, interval }) => {
    try {
        const ticker = toYahooSymbol(symbol);
        const result = await yf.chart(ticker, {
            period1,
            period2: period2 ?? new Date().toISOString().split('T')[0],
            interval,
        });
        const candles = (result.quotes ?? []).slice(-100).map((q) => ({
            date: q.date,
            open: q.open,
            high: q.high,
            low: q.low,
            close: q.close,
            volume: q.volume,
        }));
        return {
            content: [
                {
                    type: 'text',
                    text: JSON.stringify({ ticker, interval, count: candles.length, candles }, null, 2),
                },
            ],
        };
    }
    catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        throw new Error(`Failed to fetch Yahoo historical data: ${message}`);
    }
});
server.registerTool('get_yf_quote', {
    description: 'Fetch free latest market price, day high/low, previous close, and volume from Yahoo Finance (use instead of paid Kite quote/LTP API).',
    inputSchema: {
        symbol: z.string().describe('Zerodha or Yahoo ticker e.g. RELIANCE, TCS, NIFTY 50'),
    },
}, async ({ symbol }) => {
    try {
        const ticker = toYahooSymbol(symbol);
        const quote = await yf.quote(ticker);
        return {
            content: [
                {
                    type: 'text',
                    text: JSON.stringify({
                        ticker,
                        price: quote.regularMarketPrice,
                        previous_close: quote.regularMarketPreviousClose,
                        open: quote.regularMarketOpen,
                        day_high: quote.regularMarketDayHigh,
                        day_low: quote.regularMarketDayLow,
                        volume: quote.regularMarketVolume,
                        fifty_two_week_high: quote.fiftyTwoWeekHigh,
                        fifty_two_week_low: quote.fiftyTwoWeekLow,
                    }, null, 2),
                },
            ],
        };
    }
    catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        throw new Error(`Failed to fetch Yahoo quote: ${message}`);
    }
});
server.registerTool('get_yf_financial_report', {
    description: 'Fetch free company valuation ratios, margins, ROE, debt-to-equity, and financial report metrics from Yahoo Finance.',
    inputSchema: {
        symbol: z.string().describe('Zerodha or Yahoo stock ticker e.g. RELIANCE, TCS'),
    },
}, async ({ symbol }) => {
    try {
        const ticker = toYahooSymbol(symbol);
        const summary = await yf.quoteSummary(ticker, {
            modules: ['price', 'summaryDetail', 'financialData', 'defaultKeyStatistics'],
        });
        return {
            content: [
                {
                    type: 'text',
                    text: JSON.stringify({ ticker, summary }, null, 2),
                },
            ],
        };
    }
    catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        throw new Error(`Failed to fetch Yahoo financial report: ${message}`);
    }
});
async function main() {
    const transport = new StdioServerTransport();
    await server.connect(transport);
    console.error('Zerodha MCP server started successfully.');
}
main().catch((error) => {
    console.error('Failed to start Zerodha MCP server:', error);
    process.exit(1);
});
