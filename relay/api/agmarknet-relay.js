import { timingSafeEqual } from 'node:crypto';

const endpoint = 'https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070';
// Authoritative official Indian States & Union Territories (plus AGMARKNET legacy spelling variants).
// Allows verified nationwide agricultural queries without permitting arbitrary/unbounded query values.
const allowedStates = new Set([
  'Andhra Pradesh',
  'Arunachal Pradesh',
  'Assam',
  'Bihar',
  'Chandigarh',
  'Chhattisgarh',
  'Chattisgarh',
  'Dadra and Nagar Haveli',
  'Dadra and Nagar Haveli and Daman and Diu',
  'Daman and Diu',
  'Delhi',
  'NCT of Delhi',
  'Goa',
  'Gujarat',
  'Haryana',
  'Himachal Pradesh',
  'Jammu and Kashmir',
  'Jharkhand',
  'Karnataka',
  'Kerala',
  'Ladakh',
  'Lakshadweep',
  'Madhya Pradesh',
  'Maharashtra',
  'Manipur',
  'Meghalaya',
  'Mizoram',
  'Nagaland',
  'Odisha',
  'Puducherry',
  'Pondicherry',
  'Punjab',
  'Rajasthan',
  'Sikkim',
  'Tamil Nadu',
  'Telangana',
  'Tripura',
  'Uttar Pradesh',
  'Uttarakhand',
  'Uttrakhand',
  'West Bengal',
  'Andaman and Nicobar',
  'Andaman and Nicobar Islands',
]);
const allowedCrops = new Set([
  'Onion',
  'Tomato',
  'Potato',
  'Wheat',
  'Soyabean',
  'Soybean',
  'Mustard',
  'Cotton',
]);
const districtPattern = /^[A-Za-z][A-Za-z\s().-]{1,60}$/;
const quoteFields = [
  'state', 'district', 'market', 'commodity', 'variety', 'grade', 'arrival_date',
  'min_price', 'modal_price', 'max_price', 'unit', 'price_unit',
];

function matchesToken(header, token) {
  const actual = Buffer.from(typeof header === 'string' ? header : '');
  const expected = Buffer.from(`Bearer ${token}`);
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

function parsePageNumber(value, maximum) {
  if (typeof value !== 'string' || !/^\d+$/.test(value)) return null;
  const number = Number(value);
  return number <= maximum ? number : null;
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    res.setHeader('Allow', 'GET');
    return res.status(405).json({ error: 'Method not allowed' });
  }

  const token = process.env.AGMARKNET_RELAY_TOKEN?.trim();
  if (!token || !matchesToken(req.headers.authorization, token)) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  const apiKey = process.env.DATA_GOV_API_KEY?.trim();
  if (!apiKey) return res.status(503).json({ error: 'AGMARKNET relay is not configured' });

  const query = req.query ?? {};
  const state = query['filters[state]'];
  const rawDistrict = query['filters[district]'];
  const crop = query['filters[commodity]'];
  const limit = parsePageNumber(query.limit, 500);
  const offset = parsePageNumber(query.offset, 10000);
  const hasDistrict = rawDistrict !== undefined && rawDistrict !== '';
  const districtValid =
    !hasDistrict || (typeof rawDistrict === 'string' && districtPattern.test(rawDistrict.trim()));
  if (
    typeof state !== 'string' ||
    !allowedStates.has(state) ||
    !districtValid ||
    typeof crop !== 'string' ||
    !allowedCrops.has(crop) ||
    !limit ||
    offset === null
  ) {
    return res.status(400).json({ error: 'Unsupported AGMARKNET query' });
  }

  const upstreamParams = {
    'api-key': apiKey,
    format: 'json',
    limit: String(limit),
    offset: String(offset),
    'filters[state]': state,
    'filters[commodity]': crop,
  };
  if (hasDistrict) {
    upstreamParams['filters[district]'] = rawDistrict.trim();
  }

  const url = new URL(endpoint);
  url.search = new URLSearchParams(upstreamParams);

  try {
    const upstream = await fetch(url, { redirect: 'error', signal: AbortSignal.timeout(10000) });
    if (!upstream.ok) {
      return res.status(upstream.status).json({ error: `AGMARKNET returned HTTP ${upstream.status}` });
    }
    const payload = await upstream.json();
    if (!Array.isArray(payload?.records)) {
      return res.status(502).json({ error: 'Invalid AGMARKNET response' });
    }
    // Keep one entry per upstream row: the importer uses page length to advance
    // offsets. Empty objects are safely rejected by its existing quote validator.
    const records = payload.records.map((record) => Object.fromEntries(quoteFields.flatMap((field) => {
        const value = record?.[field];
        if (typeof value === 'string' || typeof value === 'number') return [[field, value]];
        return [];
      })));
    const total = parsePageNumber(String(payload.total), Number.MAX_SAFE_INTEGER);
    const response = { records, total };
    const serialized = JSON.stringify(response);
    if ([apiKey, token].some((secret) => serialized.includes(secret))) {
      return res.status(502).json({ error: 'Invalid AGMARKNET response' });
    }
    return res.status(200).json(response);
  } catch {
    return res.status(502).json({ error: 'AGMARKNET request failed' });
  }
}
