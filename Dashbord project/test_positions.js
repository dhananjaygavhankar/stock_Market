import 'dotenv/config';
import { KiteConnect } from 'kiteconnect';

const client = new KiteConnect({ api_key: process.env.ZERODHA_API_KEY });
client.setAccessToken(process.env.ZERODHA_ACCESS_TOKEN);

try {
  const positions = await client.getPositions();
  console.log('POSITIONS_RESULT:', JSON.stringify(positions, null, 2));
} catch (err) {
  console.error('POSITIONS_ERROR:', JSON.stringify(err, Object.getOwnPropertyNames(err)));
}
