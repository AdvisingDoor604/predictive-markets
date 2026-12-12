const assert = require('node:assert/strict');
const workflow = require('./collection.json');
const nodeCode = name => workflow.nodes.find(node => node.name === name).parameters.jsCode;
const plan = new Function('$now', nodeCode('Context cadence'));
const feeds = hour => plan({setZone: () => ({hour})})[0].json.feeds.map(feed => feed.source);
assert.deepEqual(feeds(1), ['OpenAI News','Google AI Blog']);
assert.deepEqual(feeds(3), ['OpenAI News','Google AI Blog','Ars Technica']);
assert.deepEqual(feeds(6), ['OpenAI News','Google AI Blog','arXiv cs.AI','Ars Technica']);

const sources = [
  {source:'OpenRouter usage',url:'https://openrouter.ai/api/v1/datasets/exports/rankings-daily/latest.json'},
  {source:'Arena dataset',url:'https://huggingface.co/api/datasets/lmarena-ai/leaderboard-dataset'},
];
const rows = [
  {date:'2026-12-06',model_permaslug:'model-yesterday',rank:1,share_of_daily_tokens:0.5},
  {date:'2026-12-07',model_permaslug:'other',rank:null,share_of_daily_tokens:0.5},
  ...Array.from({length:5}, (_, index) => ({
    date:'2026-12-07',model_permaslug:'model-'+index,rank:index+1,share_of_daily_tokens:0.1,
  })),
];
const parse = new Function('$input','$',nodeCode('Parse structured context'));
function replay() {
  return parse({all: () => [
    {json:{statusCode:200,body:JSON.stringify({snapshot_date:'2026-12-08',rows,attribution:'Source: OpenRouter'})}},
    {json:{statusCode:503}},
  ]}, () => ({itemMatching: index => ({json:sources[index]})}))[0].json;
}
const first = replay();
assert.equal(first.rows.length,1);
assert.equal(first.rows[0].observed,'2026-12-07');
assert.deepEqual(JSON.parse(first.rows[0].value).leaders.map(model=>model.rank),[1,2,3,4,5]);
assert.equal(first.rows[0].evidenceId,replay().rows[0].evidenceId);
assert.equal(first.receipts[1].error,'HTTP 503');
console.log('Context cadence, ranked snapshot date, aggregate exclusion and source isolation passed.');
