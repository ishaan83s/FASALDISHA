const endpoint = 'https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?format=json&limit=1';
// Published by data.gov.in for testing this dataset, with a ten-record limit.
const publicSampleKey = '579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b';
const pilotMarkets = new Set(['apmc pune', 'pune(pimpri)', 'pune(moshi)']);

async function checkCrop(crop) {
  const url = new URL(endpoint);
  url.searchParams.set('api-key', publicSampleKey);
  url.searchParams.set('limit', '10');
  url.searchParams.set('filters[state]', 'Maharashtra');
  url.searchParams.set('filters[district]', 'Pune');
  url.searchParams.set('filters[commodity]', crop);

  const upstream = await fetch(url, {
    redirect: 'manual',
    signal: AbortSignal.timeout(8000),
  });
  const payload = await upstream.json().catch(() => null);
  const rows = Array.isArray(payload?.records) ? payload.records : [];
  const pilotRows = rows.filter(row =>
    row.commodity === crop && row.district === 'Pune' && row.state === 'Maharashtra' &&
    pilotMarkets.has(String(row.market).trim().toLowerCase()),
  );
  return {
    crop,
    status: upstream.status,
    returnedRows: rows.length,
    pilotQuotes: pilotRows.map(row => ({
      market: row.market.trim(),
      reportedDate: row.arrival_date,
      modalPrice: row.modal_price,
    })),
  };
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' });
  }

  const region = process.env.VERCEL_REGION ?? null;
  try {
    if (req.query?.check === 'quotes') {
      const crops = await Promise.all(['Onion', 'Tomato'].map(checkCrop));
      return res.status(200).json({ region, crops });
    }

    const upstream = await fetch(endpoint, {
      redirect: 'manual',
      signal: AbortSignal.timeout(5000),
    });
    const payload = await upstream.json().catch(() => null);
    return res.status(200).json({
      region,
      status: upstream.status,
      missingAuthorization: payload?.error === 'Authorization field missing',
    });
  } catch (error) {
    return res.status(502).json({
      region,
      code: error.cause?.code ?? error.name,
    });
  }
}
