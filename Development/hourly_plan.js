const {cycleAt,unavailable,current:live}=$('Build blinded packets').first().json;
const recordedAt=new Date().toISOString();
const saved=$('Saved packet evidence').all().map(i=>i.json).filter(e=>e.source==='Hourly blinded packet');
const questions=$('Read Questions').all().map(i=>i.json);
const predictions=$('Read Predictions').all().map(i=>i.json).filter(p=>p.forecastId);
const {opening,openingRows}=$('Source plan').first().json;
if (questions.map(q=>q.questionId).sort().join()!=='P01,P02,P03,P04,P05,P06,P07,P08,P09,P10') throw new Error('Invalid Week 1 register');
const indexed=new Map();
for(const e of saved) {
  if(indexed.has(e.evidenceId)) throw new Error('Duplicate packet ID: '+e.evidenceId);
  indexed.set(e.evidenceId,e);
}
const previous={},current={},decisionPackets={},receipts={},retryChanges=[],reusedReceipts=[];
for(const q of questions) {
  const id=q.questionId;
  const prior=saved.filter(e=>e.question===id && e.observed<cycleAt).sort((a,b)=>b.observed.localeCompare(a.observed))[0];
  const first=Object.entries(opening).filter(([,v])=>v.questions.includes(id)).map(([key,e])=>({id:key,fact:e.fact}));
  previous[id]=prior ? JSON.parse(prior.value).packet : first;
  const receipt=indexed.get(['hourly',cycleAt,id].join('|'));
  if(receipt) {
    const data=JSON.parse(receipt.value);
    const captured=Date.parse(receipt.retrieved);
    if(receipt.question!==id || receipt.observed!==cycleAt || !Number.isFinite(captured) ||
       captured<Date.parse(cycleAt) || captured>Date.parse(recordedAt) ||
       captured>=Date.parse(cycleAt)+3600000 || !Array.isArray(data.packet) ||
       data.packet.length!==1 || data.packet[0]?.fact!==receipt.fact) throw new Error('Invalid hourly receipt for '+id);
    if(!live[id]) reusedReceipts.push(id);
    else if(JSON.stringify(live[id])!==JSON.stringify(data.packet)) retryChanges.push(id);
    // Every role in this cycle uses the first saved observation, including retries.
    current[id]=data.packet;
    receipts[id]=receipt;
  }
  for(const p of predictions.filter(p=>p.questionId===id)) {
    const anchor=openingRows[p.forecastId];
    if(anchor && anchor.role===p.role && anchor.questionId===id && anchor.probability===p.probability &&
       anchor.state===p.state && anchor.model===p.model && anchor.asOf===p.asOf && anchor.evidenceIds===p.evidenceIds) {
      decisionPackets[p.forecastId]=first;
    } else {
      const links=JSON.parse(p.evidenceIds);
      const e=Array.isArray(links) && links.length===1 ? indexed.get(links[0]) : null;
      if(e && e.question===id && e.observed===p.roundId && Date.parse(e.retrieved)<=Date.parse(p.asOf))
        decisionPackets[p.forecastId]=JSON.parse(e.value).packet;
    }
  }
}
const planned=planHour({previous,current,decisionPackets,questions,predictions,cycleAt,recordedAt});
const rows=planned.append.map(p=>({...p,evidenceIds:JSON.stringify([receipts[p.questionId].evidenceId])}));
const queued=[];
for(const {questionId:id,role} of planned.reanalyzeRoles) {
  const receipt=receipts[id], calc=JSON.parse(receipt.value).calculation;
    const forecastId=[cycleAt,role,id].join('|');
    if(predictions.some(p=>p.forecastId===forecastId)) continue;
    if(role!=='Quantitative' || !calc || !['P01','P02','P03'].includes(id)) {
      queued.push({questionId:id,role,reason:'Changed evidence requires analyst review'});
      continue;
    }
    const count=calc.counts[Number(id.slice(-1))-1];
    rows.push({forecastId,roundId:cycleAt,questionId:id,role,model:'Historical daily changes (deterministic)',
      asOf:recordedAt,recordedAt,probability:count/calc.trials,state:'forecast',
      evidenceIds:JSON.stringify([receipt.evidenceId]),reasoning:JSON.stringify([
        count+' of '+calc.trials+' trailing '+calc.horizon+'-day changes exceed the threshold when added to the latest Vercel share.']),
      opposing:'Overlapping historical windows can understate uncertainty in a regime change.',
      missing:'Final target-day observation.',updateConditions:'New daily share or a source revision.',
      revision:'Recalculated for changed dated inputs.'});
}
return [{json:{cycleAt,recordedAt,rows,queued,unavailable,retryChanges,reusedReceipts,receivedQuestions:Object.keys(current),
  alreadyPresent:predictions.filter(p=>p.roundId===cycleAt).length}}];
