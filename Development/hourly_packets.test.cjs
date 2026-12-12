const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');

const build = new Function('$', '$input', readFileSync(join(__dirname, 'hourly_packets.js'), 'utf8'));
const history = Array.from({length: 37}, (_, index) => ({
  day: new Date(Date.UTC(2026, 10, index + 1)).toISOString(), metric: 'tokens',
  chef_values: [['Open Weights', 60], ['Closed Weights', 40]],
}));

function replay(day, partial, completed) {
  const rows = [...history, {day: day + 'T00:00:00Z', metric: 'tokens',
    chef_values: [['Open Weights', partial], ['Closed Weights', 100 - partial]]}];
  const sourcePlan = {day, completed, opening: {}, frozen: {weights: {}}, cycleAt: day + 'T05:00:00Z'};
  const nodes = {
    'Source plan': [sourcePlan],
    'Fingerprint responses': [{key: 'weights', ok: true, body: JSON.stringify(rows), url: 'https://example.test/weights'}],
  };
  const select = name => ({first: () => ({json: nodes[name][0]}), all: () => nodes[name].map(json => ({json}))});
  return build(select, {first: () => ({json: {}})})[0].json;
}

const low = replay('2026-12-08', 2, '2026-12-07');
const high = replay('2026-12-08', 98, '2026-12-07');
assert.deepEqual(low.sources.P01.calculation, {day: '2026-12-07', horizon: 3, share: 60, counts: [28,28,0], trials: 28});
assert.deepEqual(low.sources.P01.calculation, high.sources.P01.calculation);
assert.equal(JSON.parse(high.current.P01[0].fact).openShare, 98);
assert.equal(JSON.parse(high.current.P01[0].fact).latestDayMayBeProvisional, true);
assert.equal(replay('2026-12-09', 98, '2026-12-08').sources.P01.calculation, null);
assert.equal(replay('2026-12-10', 98, '2026-12-09').sources.P01.calculation, null);
console.log('Provisional share is visible but excluded from the complete-day historical calculation.');
