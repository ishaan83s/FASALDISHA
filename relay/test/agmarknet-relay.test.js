import assert from 'node:assert/strict';
import { test } from 'node:test';
import handler from '../api/agmarknet-relay.js';

const testKey = 'fixture-government-key';
const testToken = 'fixture-relay-token';

async function request(t, { authorization = `Bearer ${testToken}`, state = 'Maharashtra', crop = 'Onion', district = 'Pune', fetch,
  method = 'GET', query = {}, apiKey = testKey, token = testToken } = {}) {
  const previousKey = process.env.DATA_GOV_API_KEY;
  const previousToken = process.env.AGMARKNET_RELAY_TOKEN;
  process.env.DATA_GOV_API_KEY = apiKey;
  process.env.AGMARKNET_RELAY_TOKEN = token;
  t.after(() => {
    for (const [name, previous] of [['DATA_GOV_API_KEY', previousKey], ['AGMARKNET_RELAY_TOKEN', previousToken]]) {
      if (previous === undefined) delete process.env[name];
      else process.env[name] = previous;
    }
  });
  const upstream = t.mock.method(globalThis, 'fetch', fetch ?? (() => {
    assert.fail('Upstream must not be called');
  }));
  const headers = new Map();
  const res = {
    setHeader(name, value) { headers.set(name, value); },
    status(code) { this.code = code; return this; },
    json(body) { this.body = body; return this; },
  };
  const baseQuery = {
    'filters[state]': state,
    'filters[commodity]': crop,
    limit: '500',
    offset: '0',
  };
  if (district) {
    baseQuery['filters[district]'] = district;
  }
  await handler({
    method, headers: { authorization },
    query: { ...baseQuery, ...query },
  }, res);
  assert.equal(headers.get('Cache-Control'), 'no-store');
  assert.doesNotMatch(JSON.stringify(res.body), /fixture-(government-key|relay-token)/);
  return { code: res.code, body: res.body, calls: upstream.mock.callCount() };
}

test('unauthenticated requests are rejected before calling upstream', async (t) => {
  const result = await request(t, { authorization: '' });
  assert.equal(result.code, 401);
  assert.equal(result.calls, 0);
});

test('invalid authentication and incomplete configuration fail closed', async (t) => {
  for (const [name, options, status] of [
    ['wrong token', { authorization: 'Bearer invalid' }, 401],
    ['missing server token', { token: '' }, 401],
    ['missing government key', { apiKey: '' }, 503],
    ['unsupported method', { method: 'POST' }, 405],
  ]) {
    await t.test(name, async (t) => {
      const result = await request(t, options);
      assert.equal(result.code, status);
      assert.equal(result.calls, 0);
    });
  }
});

test('malformed pagination and repeated query values never reach upstream', async (t) => {
  for (const query of [
    { limit: '0' }, { limit: '-1' }, { limit: '501' }, { limit: '1.5' },
    { limit: ['1', '2'] }, { offset: '-1' }, { offset: '10001' }, { offset: 'NaN' },
    { 'filters[commodity]': ['Onion', 'Tomato'] }, { 'filters[state]': 'Atlantis' },
    { 'filters[district]': ['Pune', 'Mumbai'] }, { 'filters[district]': 'Pune*bad' },
  ]) {
    await t.test(JSON.stringify(query), async (t) => {
      const result = await request(t, { query });
      assert.equal(result.code, 400);
      assert.equal(result.calls, 0);
    });
  }
});

test('upstream failure bodies and invalid JSON never reach callers', async (t) => {
  for (const [name, fetch, status] of [
    ['HTTP failure', async () => new Response(testKey, { status: 500 }), 500],
    ['invalid JSON', async () => new Response('<html>upstream failure</html>'), 502],
    ['missing records', async () => Response.json({ error: testKey }), 502],
  ]) {
    await t.test(name, async (t) => {
      const result = await request(t, { fetch });
      assert.equal(result.code, status);
      assert.equal(result.calls, 1);
    });
  }
});

test('unsupported locations and crops are rejected before calling upstream', async (t) => {
  await t.test('unsupported state', async (t) => {
    const result = await request(t, { state: 'Atlantis', district: undefined });
    assert.equal(result.code, 400);
    assert.equal(result.calls, 0);
  });
  await t.test('unsupported crop', async (t) => {
    const result = await request(t, { crop: 'Cardamom' });
    assert.equal(result.code, 400);
    assert.equal(result.calls, 0);
  });
  await t.test('onion green substring bypass', async (t) => {
    const result = await request(t, { crop: 'Onion Green' });
    assert.equal(result.code, 400);
    assert.equal(result.calls, 0);
  });
});

for (const [state, district, crop, marketName] of [
  ['Maharashtra', 'Pune', 'Onion', 'Pune(Moshi)'],
  ['Maharashtra', 'Pune', 'Tomato', 'APMC Pune'],
  ['Gujarat', null, 'Cotton', 'Bavla'],
  ['Rajasthan', 'Kota', 'Wheat', 'Kota'],
  ['Rajasthan', null, 'Mustard', 'Bundi'],
  ['Maharashtra', null, 'Soyabean', 'Lasalgaon'],
  ['Madhya Pradesh', 'Indore', 'Soyabean', 'Indore'],
  ['Punjab', 'Ludhiana', 'Wheat', 'Khanna'],
  ['Karnataka', 'Dharwad', 'Cotton', 'Hubli (Amaragol)'],
  ['Uttar Pradesh', 'Agra', 'Potato', 'Agra'],
  ['Telangana', 'Warangal', 'Cotton', 'Warangal'],
]) {
  test(`authenticated ${state}/${crop} request returns only importer fields`, async (t) => {
    const quote = { state, market: marketName, commodity: crop, modal_price: '2500', arrival_date: '06/12/2026' };
    const result = await request(t, { state, district, crop, fetch: async (url, options) => {
      assert.equal(url.origin, 'https://api.data.gov.in');
      assert.equal(url.searchParams.get('api-key') === testKey, true);
      assert.equal(url.searchParams.get('filters[state]'), state);
      assert.equal(url.searchParams.get('filters[commodity]'), crop);
      if (district) {
        assert.equal(url.searchParams.get('filters[district]'), district);
      } else {
        assert.equal(url.searchParams.has('filters[district]'), false);
      }
      assert.equal(options.redirect, 'error');
      assert.equal(options.headers, undefined);
      return Response.json({ records: [{ ...quote, metadata: testKey }], total: '1' });
    } });
    assert.equal(result.code, 200);
    assert.equal(result.calls, 1);
    assert.deepEqual(result.body, { records: [quote], total: 1 });
  });
}

test('upstream errors and unexpected secret echoes produce safe responses', async (t) => {
  await t.test('exception includes an upstream URL', async (t) => {
    const result = await request(t, { fetch: async (url) => { throw new Error(url.href); } });
    assert.equal(result.code, 502);
  });
  await t.test('upstream echoes a secret in a quote', async (t) => {
    const result = await request(t, { fetch: async () => Response.json({ records: [{ market: testKey }] }) });
    assert.equal(result.code, 502);
  });
});

test('sanitization preserves page positions so malformed rows cannot truncate pagination', async (t) => {
  const quote = { market: 'Pune(Moshi)', commodity: 'Onion', modal_price: '1500' };
  const result = await request(t, {
    fetch: async () => Response.json({ records: [null, 'invalid', [], quote], total: '5' }),
  });
  assert.equal(result.code, 200);
  assert.deepEqual(result.body, { records: [{}, {}, {}, quote], total: 5 });
});
