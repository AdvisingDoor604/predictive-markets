const assert=require('node:assert/strict');
// Use the cron implementation installed with the target n8n runtime.
const lookup=process.env.WEEK_N8N_MODULES ? [process.env.WEEK_N8N_MODULES] : [__dirname];
const {CronTime}=require(require.resolve('cron',{paths:lookup}));
const tz='America/New_York';
const start=new Date('2026-12-08T04:59:59Z');
const end=new Date('2026-12-13T05:15:00Z');
const result=[];
for (const [name,count] of [['collection',120],['hourly-forecast',120],['evaluation',2]]) {
  const workflow=require('./'+name+'.json');
  assert.equal(workflow.active,false);
  assert.equal(workflow.settings.timezone,tz);
  const node=t=>workflow.nodes.find(n=>n.type==='n8n-nodes-base.'+t);
  const schedule=node('scheduleTrigger'),manual=node('manualTrigger');
  const guard=workflow.nodes.find(n=>n.name===workflow.connections[schedule.name].main[0][0].node);
  assert.deepEqual(workflow.connections[guard.name],workflow.connections[manual.name]);
  const admitted=new Function('Date','$input',guard.parameters.jsCode);
  const passes=time=>admitted({now:()=>Number(time),parse:Date.parse},{all:()=>[{}]}).length===1;
  const dates=[];
  for(const rule of schedule.parameters.rule.interval){
    const cron=new CronTime(rule.expression,tz);
    let tick=start;
    while(true){
      tick=cron.getNextDateFrom(tick,tz);
      if(tick.toMillis()>=+end)break;
      assert.ok(passes(tick.toMillis()));
      dates.push(tick.toUTC().toISO());
    }
  }
  dates.sort();
  assert.equal(new Set(dates).size,count);
  assert.equal(dates.length,count);
  assert.equal(passes(start),false);
  assert.equal(passes(end),false);
  assert.equal(passes(new Date('2027-12-11T15:05:00Z')),false);
  if(name==='evaluation')assert.deepEqual(dates,['2026-12-11T15:05:00.000Z','2026-12-13T05:05:00.000Z']);
  else assert.ok(dates.every(d=>d.slice(14,19)===(name==='collection'?'00:00':'05:00')));
  result.push({workflow:name,possibleTimes:count,firstUTC:dates[0],lastUTC:dates.at(-1)});
}
console.log(JSON.stringify(result));
