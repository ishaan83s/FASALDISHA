import relay from './agmarknet-relay.js';

async function callRelay(crop, authorization) {
  let status;
  let payload;
  const response = {
    setHeader() {},
    status(code) { status = code; return this; },
    json(body) { payload = body; return this; },
  };
  await relay({ method: 'GET', headers: { authorization }, query: {
    'filters[state]': 'Maharashtra',
    'filters[district]': 'Pune',
    'filters[commodity]': crop,
    limit: '500', offset: '0',
  } }, response);
  return { status, payload };
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (process.env.VERCEL_ENV !== 'preview' ||
      process.env.VERCEL_GIT_COMMIT_REF !== 'feature/isolate-agmarknet-relay') {
    return res.status(404).json({ error: 'Not found' });
  }
  if (req.method !== 'GET') return res.status(405).json({ error: 'Method not allowed' });
  const token = process.env.AGMARKNET_RELAY_TOKEN?.trim();
  if (!token || !process.env.DATA_GOV_API_KEY?.trim()) {
    return res.status(503).json({ error: 'Preview credentials are missing' });
  }
  const rejected = await callRelay('Onion', undefined);
  const invalid = await callRelay('Potato', 'Bearer ' + token);
  const crops = await Promise.all(['Onion', 'Tomato'].map(async (crop) => {
    const { status, payload } = await callRelay(crop, 'Bearer ' + token);
    const rows = (payload?.records ?? []).filter((r) =>
      r.state === 'Maharashtra' && r.district === 'Pune' && r.commodity === crop &&
      typeof r.arrival_date === 'string' && typeof r.market === 'string' && Number(r.modal_price) > 0);
    const reportDates = [...new Set(rows.map((r) => r.arrival_date))].slice(0, 10);
    const markets = [...new Set(rows.map((r) => r.market))].slice(0, 12);
    const sample = rows.slice(0, 5).map((r) => ({ market: r.market, modalPrice: Number(r.modal_price), reportDate: r.arrival_date }));
    return { crop, status, quotes: rows.length, markets, reportDates, sample };
  }));
  const ok = rejected.status === 401 && invalid.status === 400 &&
    crops.every((crop) => crop.status === 200 && crop.quotes > 0);
  return res.status(ok ? 200 : 502).json({
    ok, region: process.env.VERCEL_REGION, rejected: rejected.status,
    unsupportedCrop: invalid.status, crops,
  });
}
