/* Build the ten blinded question packets from the public responses in this run. */
const {spec, day, completed, opening, frozen} = $('Source plan').first().json;
const fetched = $('Fingerprint responses').all().map(i=>i.json);
const page = $input.first().json;
const current = {}, sources = {}, unavailable = {};
const observations = Object.fromEntries(fetched.map(r=>[r.key,r]));
function packet(key, ids, urls, make) {
  try {
    const entries = urls.map(k=>observations[k]);
    if (entries.some(e=>!e?.ok)) throw new Error('Source request failed');
    const {unchanged,fact,calculation} = make(...entries);
    for (const id of ids) {
      current[id] = [unchanged ? {id:key,fact:opening[key].fact} : {id:key,fact}];
      sources[id] = {receipts:entries.map(e=>({url:e.url,digest:e.digest})), calculation:calculation ?? null};
    }
  } catch (error) {
    for (const id of ids) unavailable[id]=String(error.message);
  }
}
function series(pairs, expectedLast) {
  const result = {};
  for (const [date,value] of pairs) {
    if (Object.hasOwn(result,date) || !Number.isFinite(value) || value<0 || value>100) throw new Error('Invalid daily series');
    result[date]=value;
  }
  if (!Object.hasOwn(result,expectedLast)) throw new Error('Required source day is missing');
  return result;
}
function offset(day,n) {return new Date(Date.parse(day+'T00:00:00Z')+n*86400000).toISOString().slice(0,10);}
function sameHistory(a,b) {return Object.keys(a).length===Object.keys(b).length && Object.keys(b).every(k=>a[k]===b[k]);}
packet('W1',['P01','P02','P03'],['weights'],r=>{
  const target='2026-12-10';
  const latest=day<target?day:target;
  const rows=JSON.parse(r.body).filter(x=>x.metric==='tokens' && x.day.slice(0,10)<=latest);
  const vals=series(rows.map(x=>{
    const weights=Object.fromEntries(x.chef_values);
    if (x.chef_values.length!==2 || !Number.isFinite(weights['Closed Weights']) ||
        Math.abs(weights['Open Weights']+weights['Closed Weights']-100)>.01) throw new Error('Invalid weights');
    return [x.day.slice(0,10),weights['Open Weights']];
  }),latest);
  let calculation=null;
  // The latest day can be partial. Use complete days for the historical comparison.
  // During the target day the observed partial share remains evidence for the analysts.
  if(day<target && Object.hasOwn(vals,completed)) {
    const horizon=Math.round((Date.parse(target)-Date.parse(completed))/86400000);
    const changes=Array.from({length:28},(_,i)=>vals[offset(completed,-i)]-vals[offset(completed,-i-horizon)]);
    if(changes.every(Number.isFinite)) {
      const counts=[55.4,59.4,62.7].map(t=>changes.filter(v=>vals[completed]+v>t).length);
      calculation={day:completed,share:vals[completed],horizon,counts,trials:28};
    }
  }
  const rounded=Object.fromEntries(Object.entries(vals).map(([d,v])=>[d,Number(v.toFixed(4))]));
  return {unchanged:latest===calculation?.day && sameHistory(rounded,frozen.weights) &&
      calculation.horizon===3 && calculation.counts.join()==='23,19,10',
    calculation,fact:JSON.stringify({latest,openShare:vals[latest],latestDayMayBeProvisional:latest>completed,
      historicalBaseline:calculation,overlappingChanges:true})};
});
for (const [key,id,lab,metric] of [['P05H','P05','openai','requests'],['P06H','P06','anthropic','spend']]) {
  packet(key,[id],['labs'],r=>{
    const latest=completed<'2026-12-11'?completed:'2026-12-11';
    const rows=JSON.parse(r.body).rows.filter(x=>x.group==='lab' && x.modality==='all' && x.name===lab && x.metric===metric && x.date<=latest);
    const vals=series(rows.map(x=>[x.date,x.share_percent]),latest);
    return {unchanged:sameHistory(vals,frozen.labs[id]),fact:JSON.stringify({lab,metric,latest,completedDailyShares:vals})};
  });
}
for(const [id,prefix] of [['P07','openai'],['P08','claude'],['P09','gemini']]) {
  const keys=[prefix+'-changelog',prefix+'-models'];
  packet(id+'R',[id],keys,(...docs)=>{
    if (docs.some(d=>d.body.length<500 || /^\s*</.test(d.body) || !d.body.includes('#'))) throw new Error('Unexpected official markdown');
    return {unchanged:docs.every(d=>d.digest===frozen.docs[d.key]),fact:
      JSON.stringify(docs.map(d=>({url:d.url,digest:d.digest,changedSinceOpening:d.digest!==frozen.docs[d.key],
        excerpt:d.body.slice(0,1400)})))};
  });
}
packet('V1',['P04','P10'],['video'],()=>{
  const controls=page.selected ?? [];
  if (!controls.includes('With Audio') || controls.includes('No Audio') || !controls.includes('All') ||
      !(page.categories??[]).some(c=>/^Category\s*:\s*Overall$/.test(c)) ||
      (page.tables??[]).length!==1) throw new Error('Unverified video mode or table');
  const ranks=page.ranks.map(v=>Number(v));
  if (ranks.length<3 || ranks[0]!==1 || ranks.some((v,i)=>!Number.isInteger(v) || v<1 || (i && v<ranks[i-1])) ||
      [page.models,page.elos,page.samples,page.creators].some(a=>a.length!==ranks.length)) throw new Error('Unverified rank layout');
  const rows=ranks.map((rank,i)=>({rank,model:page.models[i],creator:page.creators[i].replace(/ logo$/,''),
    elo:Number(page.elos[i].match(/^\d+/)?.[0]),interval:page.elos[i].match(/interval\s+(\d+)\s+to\s+(\d+)/)?.slice(1).map(Number),
    samples:Number(page.samples[i].replace(/,/g,''))}));
  if (rows.some(r=>!r.model || !r.creator || !Number.isFinite(r.elo) || !Number.isInteger(r.samples) || !r.samples || (!r.interval && !page.elos[rows.indexOf(r)].includes('AnchorFixed at 1000')))) throw new Error('Incomplete rank data');
  const [a,b,c]=rows;
  const unchanged=a.model==='Utopai X' && a.creator==='Utopai Studios' && a.elo===1172 && a.samples===9161 && a.interval?.join()==='1160,1184' &&
    b.rank===2 && b.model==='Wan 3.0' && b.creator==='Alibaba' && b.elo===1172 && b.samples===9841 && b.interval?.join()==='1161,1183' &&
    c.rank===3 && c.model==='MiniMax H3 (768p)' && c.elo===1163;
  return {unchanged,fact:JSON.stringify({mode:'With Audio',category:'Overall',weights:'All',leaders:rows.filter(r=>r.rank===1),topThree:rows.slice(0,3)})};
});
return [{json:{current,sources,unavailable,cycleAt:$('Source plan').first().json.cycleAt,recordedAt:new Date().toISOString()}}];
