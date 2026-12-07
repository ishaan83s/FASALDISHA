const endpoint = 'https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070';
const officialSample = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b";

async function check(key) {
  const url = new URL(endpoint);
  url.search = new URLSearchParams({ 'api-key': key, format: 'json', limit: '20', offset: '0',
    'filters[state]': 'Maharashtra', 'filters[district]': 'Pune', 'filters[commodity]': 'Onion' });
  try {
    const upstream = await fetch(url, { redirect: 'error', signal: AbortSignal.timeout(10000) });
    const type = upstream.headers.get('content-type') ?? '';
    const format = type.includes('json') ? 'json' : type.includes('html') ? 'html' : 'other';
    const body = (await upstream.text()).slice(0, 15000);
    let records = 0;
    if (upstream.ok && format === 'json') {
      const payload = JSON.parse(body);
      records = Array.isArray(payload.records) ? payload.records.length : 0;
    }
    const indicators = {
      invalidKey: /invalid.{0,30}(api.?key|credential)|(api.?key|credential).{0,30}invalid|key not (?:valid|found)/i.test(body),
      registration: /kyc|regist(?:er|ration)|verif(?:y|ication)/i.test(body),
      gateway: /cloudflare|request blocked|access denied|web application firewall/i.test(body),
    };
    return { status: upstream.status, format, records, indicators };
  } catch { return { status: 0 }; }
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (process.env.VERCEL_ENV !== 'preview' || process.env.VERCEL_GIT_COMMIT_REF !== 'feature/isolate-agmarknet-relay') {
    return res.status(404).json({ error: 'Not found' });
  }
  if (req.method !== 'GET') return res.status(405).json({ error: 'Method not allowed' });
  const configured = process.env.DATA_GOV_API_KEY?.trim();
  if (!configured) return res.status(503).json({ error: 'Missing preview credential' });
  const [privateResult, sampleResult] = await Promise.all([check(configured), check(officialSample)]);
  return res.status(200).json({ region: process.env.VERCEL_REGION, distinctCredentials: configured !== officialSample,
    similarFormat: configured.length === officialSample.length && /^[A-Za-z0-9_-]+$/.test(configured),
    privateResult, sampleResult });
}
