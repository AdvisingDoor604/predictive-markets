const assert = require('node:assert/strict');
const {validateHourly} = require('./hourly_validator.cjs');
const request={role:'Critical',cycleAt:'2026-12-08T05:00:00.000Z',asOf:'2026-12-08T05:59:00.000Z',
  pending:[{questionId:'P04',deadline:'2026-12-11T15:00:00Z',evidenceId:'local-test'}]};
const answer={questionId:'P04',probability:null,supporting:['Synthetic evidence'],opposing:'Synthetic',missing:'Synthetic',
  updateConditions:'Synthetic',revision:'Synthetic',evidenceIds:['local-test']};
const response={choices:[{message:{content:JSON.stringify([answer])}}]};
const check=(stamp,r=request)=>validateHourly(response,r,stamp);
assert.equal(check('2026-12-08T05:59:59.999Z').rows.length,1);
for(const stamp of ['2026-12-08T06:00:00.000Z','2026-12-08T05:58:59.999Z','invalid']) {
  assert.deepEqual(check(stamp).rows,[]);
  assert.match(check(stamp).failure,/outside forecast cycle/);
}
assert.match(check(request.asOf,{...request,pending:[{...request.pending[0],deadline:request.asOf}]}).failure,/Deadline/);

const claudeRequest={...request,role:'Fundamental'};
const claudeResponse={content:[{type:'thinking',thinking:'Ignore non-text blocks'},
  {type:'text',text:JSON.stringify({forecasts:[answer]})}]};
const claude=validateHourly(claudeResponse,claudeRequest,request.asOf);
assert.equal(claude.failure,null);
assert.equal(claude.rows[0].role,'Fundamental');
assert.equal(claude.rows[0].model,'claude-haiku-5-5');
assert.equal(claude.rows[0].state,'abstained');
assert.deepEqual(validateHourly({error:'Rate limit'},claudeRequest,request.asOf),{rows:[],failure:'Provider request failed'});

const geminiResponse={candidates:[{content:{parts:[{text:JSON.stringify({forecasts:[{...answer,
  opposing:['First risk',' Second risk '],missing:['Gap'],updateConditions:['If A','If B'],revision:'Synthetic'}]})}]}}]};
const gemini=validateHourly(geminiResponse,request,request.asOf);
assert.equal(gemini.failure,null);
assert.equal(gemini.rows[0].opposing,'First risk; Second risk');
assert.equal(gemini.rows[0].updateConditions,'If A; If B');
for(const bad of [[],[''],[1],{text:'x'}]) {
  const r={candidates:[{content:{parts:[{text:JSON.stringify([{...answer,missing:bad}])}]}}]};
  assert.match(validateHourly(r,request,request.asOf).failure,/Incomplete rationale/);
}

const workflow=require('./hourly-forecast.json');
const branches=workflow.connections;
const node=name=>workflow.nodes.find(node=>node.name===name);
assert.equal(branches['Need Quantitative update?'].main[1][0].node,'Prepare Fundamental request');
assert.equal(branches['Any Quantitative updates?'].main[1][0].node,'Prepare Fundamental request');
assert.equal(branches['Append Quantitative updates'].main[0][0].node,'Prepare Fundamental request');
assert.equal(branches['Need Fundamental update?'].main[0][0].node,'Call Fundamental');
assert.equal(branches['Need Fundamental update?'].main[1][0].node,'Prepare Critical request');
assert.equal(branches['Append Fundamental updates'].main[0][0].node,'Prepare Critical request');
assert.equal(node('Call Fundamental').credentials.anthropicApi.name,'Anthropic account');
assert.match(node('Prepare Fundamental request').parameters.jsCode,/const role="Fundamental"/);
for(const role of ['Quantitative','Fundamental','Critical'])
  assert.match(node('Prepare '+role+' request').parameters.jsCode,/registerFrozenAt:'2026-12-07T22:11:27-05:00'/);
assert.match(node('Prepare Fundamental request').parameters.jsCode,/max_tokens:16000/);
for(const role of ['Quantitative','Fundamental','Critical']) {const c=node('Call '+role); assert.equal(c.retryOnFail,true); assert.equal(c.maxTries,4); assert.equal(c.onError,'continueRegularOutput');}
assert.match(node('Check Critical response').parameters.jsCode,/asText/);
console.log('Hourly response timing, Anthropic response parsing and branch checks passed.');
