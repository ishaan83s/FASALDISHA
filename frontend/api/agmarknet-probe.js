const endpoint = 'https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?format=json&limit=1';

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' });
  }

  const region = process.env.VERCEL_REGION ?? null;
  try {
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
