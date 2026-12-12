const {strict:assert} = require('node:assert');
const {evaluate} = require('./evaluate.cjs');
const {questions, predictions} = require('../Deliverables/first-forecast-results.json');
const original = JSON.stringify(predictions);
const after = '2026-12-14T00:00:00Z';
const current = '2026-12-08T04:00:00Z';

const yes = q => ({questionId:q.questionId, actual:1, status:'verified', verifiedAt:q.deadline,
  sourceUrl:q.sourceUrl, evidenceId:'SIMULATION-'+q.questionId});
const outcomes = questions.map(yes);
const archived = require('../Deliverables/collection-run.json').evidence;
const anchors = archived.filter(e => ['P05','P06'].includes(e.question));
function observation(anchor,value,retrieved='2026-12-13T04:50:00Z') {
  const observed='2026-12-11';
  const url=anchor.url.replace('to=2026-12-06','to=2026-12-11');
  return {...anchor, observed, retrieved, url, value:JSON.stringify(value),
    evidenceId:JSON.stringify([anchor.source,anchor.question,[observed,retrieved],anchor.fact,value])};
}
const closing = anchors.map(e => observation(e,50));
const evidence = [...anchors,...closing,...outcomes.filter(o => !['P05','P06'].includes(o.questionId)).map(o =>
  ({evidenceId:o.evidenceId, question:o.questionId, url:o.sourceUrl, retrieved:o.verifiedAt, observed:o.verifiedAt,
    source:'Reviewed settlement',fact:'Synthetic authoritative excerpt',value:JSON.stringify({actual:1,extract:'Synthetic YES'})}))];
for (const o of outcomes.filter(o => ['P05','P06'].includes(o.questionId))) {
  const e = closing.find(e => e.question === o.questionId);
  o.sourceUrl=e.url;
  o.evidenceId=e.evidenceId;
}
const run = (ps,os,at=after,rows=evidence) => evaluate(questions,ps,os,at,rows);
const review = run(predictions,[],current);
assert.equal(review.questions.length,10);
assert.equal(review.questions.filter(q => q.status === 'cutoff ahead').length,10);
assert.deepEqual(review.commonFamilies,[]);
const fixture = predictions.map(p => ({...p, probability:p.state === 'abstained' ? null : p.questionId==='P04' ? 0 : .8}));
const scores = run(fixture,outcomes);
assert.ok(Math.abs(scores.questions[0].cells.Quantitative.brier-.04)<1e-12);
assert.equal(scores.questions[6].cells.Quantitative.brier,null);
assert.equal(scores.questions[6].cells.Combined.members,2);
assert.equal(scores.commonFamilies.length,5);
assert.ok(Math.abs(scores.commonBrier.Quantitative-(1+4*.04)/5)<1e-12);
const cutoff = scores.questions[0].cutoff;
const p = fixture.find(p => p.questionId==='P01' && p.role==='Critical');
const revise = {...p,asOf:cutoff,createdAt:cutoff,recordedAt:cutoff,probability:0,forecastId:'revision',roundId:'later round'};
assert.equal(run([...fixture,revise],outcomes).questions[0].cells.Critical.brier,1);
assert.equal(run([...fixture,{...revise,createdAt:new Date(Date.parse(cutoff)+1).toISOString()}],outcomes).questions[0].cells.Critical.id,p.forecastId);
assert.equal(run([...fixture,{...revise,state:'abstained',probability:null}],outcomes).questions[0].cells.Critical.brier,null);
for (const conflicting of [{...revise,forecastId:p.forecastId},{...revise,roundId:p.roundId}]) {
  const report=run([...fixture,conflicting],outcomes);
  const row=report.questions[0];
  assert.equal(row.cells.Critical.state,'conflicting forecasts');
  assert.equal(row.cells.Critical.brier,null);
  assert.equal(row.cells.Combined.members,2);
  assert.equal(row.status,'verified');
  assert.ok(!report.commonFamilies.includes(row.family));
  const late={...conflicting,createdAt:new Date(Date.parse(cutoff)+1).toISOString()};
  assert.equal(run([...fixture,late],outcomes).questions[0].cells.Critical.id,p.forecastId);
}
assert.equal(run(fixture,[]).questions[0].status,'unresolved');
assert.deepEqual(run(fixture,outcomes,current).commonFamilies,[]);
assert.throws(()=>run(fixture,[outcomes[0],outcomes[0]]),/Conflicting/);
assert.throws(()=>run(fixture,[{...outcomes[0],sourceUrl:'https://example.com'}]),/Invalid verified/);
assert.throws(()=>run(fixture,[{...outcomes[0],actual:null}]),/Invalid verified/);
assert.throws(()=>evaluate(questions.slice(1),fixture,[],current),/Incomplete/);
const reversal=evidence.map(e=>e.evidenceId===outcomes[0].evidenceId ? {...e,value:JSON.stringify({actual:0,extract:'Synthetic NO'})} : e);
assert.throws(()=>run(fixture,[{...outcomes[0],actual:0},outcomes[2]],after,reversal),/Contradictory/);
assert.throws(()=>run(fixture,[outcomes[0]],after,[]),/Invalid verified evidence/);
const ordinary=evidence.map(e=>e.evidenceId===outcomes[0].evidenceId ? {...e,source:'market quote'} : e);
assert.throws(()=>run(fixture,[outcomes[0]],after,ordinary),/settlement source/);
const premature = evidence.map(e => e.evidenceId === outcomes[0].evidenceId ?
  {...e, retrieved:new Date(Date.parse(outcomes[0].verifiedAt)-1).toISOString()} : e);
assert.throws(()=>run(fixture,[outcomes[0]],after,premature),/observation time/);
const lab = (rows) => run(fixture,[],after,rows).questions[4];
assert.throws(()=>run(fixture,[{...outcomes[4],verifiedAt:'2026-12-13T04:58:59.999Z'}]),/before deadline/);
assert.equal(run(fixture,[outcomes[4]]).questions[4].resolutionDetail.verifiedAt,outcomes[4].verifiedAt);
assert.equal(lab([...anchors,observation(anchors[0],14.5067)]).outcome,0);
assert.equal(lab([...anchors,observation(anchors[0],14.50670001)]).outcome,1);
assert.equal(lab([...anchors,observation(anchors[0],80,'2026-12-13T04:59:00.001Z')]).outcome,null);
assert.equal(lab(closing).outcome,null);
assert.equal(lab([...anchors,closing[0],observation(anchors[0],10,'2026-12-13T04:55:00Z')]).outcome,0);
assert.throws(()=>lab([...anchors,closing[0],observation(anchors[0],10)]),/Ambiguous/);
assert.throws(()=>lab([...anchors,{...closing[0],value:'80'}]),/identity/);
assert.equal(JSON.stringify(predictions),original);
console.log('Opening register and synthetic settlement, timing, abstention, coverage and weighting checks passed.');

const measurement = {...evidence.find(e=>e.evidenceId===outcomes[0].evidenceId),
  evidenceId:'SYNTHETIC-FAMILY',question:'P01-P03'};
function measured(share, expected) {
  const record={...measurement,value:JSON.stringify({sourceDay:'2026-12-10',openSharePercent:share,extract:'Synthetic chart reading'})};
  const rows=outcomes.slice(0,3).map((o,i)=>({...o,evidenceId:record.evidenceId,actual:expected[i]}));
  return run(fixture,rows,after,[record]);
}
assert.deepEqual(measured('59.4',[1,0,0]).questions.slice(0,3).map(q=>q.outcome),[1,0,0]);
assert.deepEqual(measured('59.400000000000000001',[1,1,0]).questions.slice(0,3).map(q=>q.outcome),[1,1,0]);
assert.throws(()=>measured('59.4',[1,1,0]),/settlement extract/);
assert.throws(()=>measured('100.01',[1,1,1]),/exceeds 100/);
assert.throws(()=>measured(59.4,[1,0,0]),/threshold measurement/);
