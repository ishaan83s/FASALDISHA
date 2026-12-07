import assert from 'node:assert/strict';
import { test } from 'node:test';
import handler from '../api/agmarknet-relay.js';

const testKey = 'fixture-government-key';
const testToken = 'fixture-relay-token';

async function request(t, { authorization = `Bearer ${testToken}`, crop = 'Onion', district = 'Pune', fetch } = {}) {
  const previousKey = process.env.DATA_GOV_API_KEY;
  const previousToken = process.env.AGMARKNET_RELAY_TOKEN;
  process.env.DATA_GOV_API_KEY = testKey;
  process.env.AGMARKNET_RELAY_TOKEN = testToken;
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
  await handler({
    method: 'GET', headers: { authorization },
    query: { 'filters[state]': 'Maharashtra', 'filters[district]': district, 'filters[commodity]': crop, limit: '500', offset: '0' },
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

test('unsupported locations and crops are rejected before calling upstream', async (t) => {
  await t.test('other district', async (t) => {
    const result = await request(t, { district: 'Mumbai' });
    assert.equal(result.code, 400);
    assert.equal(result.calls, 0);
  });
  await t.test('other crop', async (t) => {
    const result = await request(t, { crop: 'Potato' });
    assert.equal(result.code, 400);
    assert.equal(result.calls, 0);
  });
});

for (const crop of ['Onion', 'Tomato']) {
  test(`authenticated ${crop} request returns only importer fields`, async (t) => {
    const quote = { market: 'Pune(Moshi)', commodity: crop, modal_price: '1500', arrival_date: '06/12/2026' };
    const result = await request(t, { crop, fetch: async (url, options) => {
      assert.equal(url.origin, 'https://api.data.gov.in');
      assert.equal(url.searchParams.get('api-key') === testKey, true);
      assert.equal(url.searchParams.get('filters[commodity]'), crop);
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
