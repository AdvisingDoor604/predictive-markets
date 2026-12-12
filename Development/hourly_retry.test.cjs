const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {planHour} = require('./carry_forward.cjs');
const {questions} = require('../Deliverables/first-forecast-results.json');
const {evidence:opening} = require('../Deliverables/first-forecast-inputs.json');
const cycleAt='2026-12-08T05:00:00.000Z';
const recordedAt='2026-12-08T05:03:00.000Z';
const fact='First observed change in the cycle';
const receipt={source:'Hourly blinded packet',question:'P01',observed:cycleAt,retrieved:'2026-12-08T05:01:00Z',
  evidenceId:['hourly',cycleAt,'P01'].join('|'),fact,value:JSON.stringify({packet:[{id:'W1',fact}],calculation:null})};
const current={P01:[{id:'W1',fact:'Later revision in same hour'}]};
function run(inputReceipt,live){
  const nodes={'Build blinded packets':[{cycleAt,unavailable:{},current:live}],
    'Saved packet evidence':[inputReceipt], 'Read Questions':questions,'Read Predictions':[], 'Source plan':[{opening,openingRows:{}}]};
  const select=name=>({all:()=>nodes[name].map(json=>({json})),first:()=>({json:nodes[name][0]})});
  class FixedDate extends Date { constructor(...args){super(...(args.length ? args : [recordedAt]));} }
  const plan=new Function('$','planHour','Date',readFileSync(join(__dirname,'hourly_plan.js'),'utf8'));
  return plan(select,planHour,FixedDate)[0].json;
}
const retry=run(receipt,current);
assert.deepEqual(retry.retryChanges,['P01']);
assert.deepEqual(retry.receivedQuestions,['P01']);
assert.equal(retry.queued.length,3);
const outage=run(receipt,{});
assert.deepEqual(outage.receivedQuestions,['P01']);
assert.deepEqual(outage.reusedReceipts,['P01']);
assert.deepEqual(outage.queued,retry.queued);
assert.deepEqual(run({...receipt,evidenceId:'another-hour'},{}).receivedQuestions,[]);
assert.throws(()=>run({...receipt,fact:'altered'},current),/Invalid hourly receipt/);
assert.throws(()=>run({...receipt,retrieved:'2026-12-08T05:04:00Z'},current),/Invalid hourly receipt/);
console.log('A revision or outage preserves all outstanding roles on the frozen receipt for that hour.');
