const assert=require('node:assert/strict');
const workflow=require('./collection.json');
const code=workflow.nodes.find(n=>n.name==='Validate and timestamp').parameters.jsCode;
function collect(rows) {
  const sources=[
    {source:'Kalshi video',url:'https://external-api.kalshi.com/trade-api/v2/events/KXVIDEOAI-26DEC11'},
    {source:'Vercel weights',url:'https://vercel.com/api/ai/v5/gateway-model-leaderboard'},
  ];
  return new Function('$input','$',code)({all:()=>[
    {json:{statusCode:503}}, {json:{statusCode:200,body:JSON.stringify(rows)}},
  ]}, ()=>({itemMatching:index=>({json:sources[index]})}))[0].json;
}
const day=(date,open)=>({day:date+'T00:00:00Z',metric:'tokens',chef_values:[['Open Weights',open],['Closed Weights',100-open]]});
const {rows:[opening,closing],receipts}=collect([day('2026-12-06',64.04148569),day('2026-12-10',55.40000001)]);
assert.equal(JSON.parse(opening.value),64.0415);
assert.equal(JSON.parse(closing.value),55.40000001);
assert.deepEqual(JSON.parse(closing.evidenceId)[2],['2026-12-10',closing.retrieved]);
assert.equal(receipts[0].error,'HTTP 503');
assert.equal(receipts[1].observations,2);
console.log('Strict threshold precision, stable opening identity and core source isolation passed.');
