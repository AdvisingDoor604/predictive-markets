function validateHourly(response, request, recordedAt) {
  if(response.error) return {rows:[],failure:'Provider request failed'};
  try {
    const text=response.choices?.[0]?.message?.content ??
      response.content?.filter(b=>b.type==='text').map(b=>b.text).join('') ??
      response.candidates?.[0]?.content?.parts?.filter(b=>!b.thought).map(b=>b.text).join('');
    if(!text) throw new Error('No usable response');
    const parsed=JSON.parse(text.trim().replace(/^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$/g,''));
    const entries=Array.isArray(parsed)?parsed:parsed.forecasts;
    const {pending,role,cycleAt,asOf}=request;
    const configuredModel={Quantitative:'gpt-6.2-sol',Fundamental:'claude-haiku-5-5',Critical:'gemini-3.5-flash-lite'}[role];
    const cycle=Date.parse(cycleAt), snapshot=Date.parse(asOf), received=Date.parse(recordedAt);
    if (![cycle,snapshot,received].every(Number.isFinite) || cycle%3600000 !== 0 ||
        snapshot < cycle || received < snapshot || received >= cycle+3600000) throw new Error('Response outside forecast cycle');
    if(!Array.isArray(entries) || !entries.length || entries.length!==pending.length ||
       new Set(entries.map(r=>r.questionId)).size!==pending.length) throw new Error('Incomplete or duplicate answer');
    const rows=entries.map(r=>{
      const q=pending.find(q=>q.questionId===r.questionId);
      if(!q || !Array.isArray(r.evidenceIds) || r.evidenceIds.length!==1 || r.evidenceIds[0]!==q.evidenceId) throw new Error('Incorrect evidence citation');
      if(r.probability!==null && (!Number.isFinite(r.probability) || r.probability<0 || r.probability>1)) throw new Error('Invalid probability');
      // Gemini sometimes returns a list of strings for a text field. Join it; reject anything else.
      const asText=v=>Array.isArray(v) && v.length && v.every(x=>typeof x==='string') ? v.map(x=>x.trim()).filter(Boolean).join('; ') : v;
      const [opposing,missing,updateConditions,revision]=[r.opposing,r.missing,r.updateConditions,r.revision].map(asText);
      if(!Array.isArray(r.supporting) || !r.supporting.length ||
         [...r.supporting,opposing,missing,updateConditions,revision].some(s=>typeof s!=='string' || !s.trim())) throw new Error('Incomplete rationale');
      if(!Number.isFinite(Date.parse(q.deadline)) || received>=Date.parse(q.deadline)) throw new Error('Deadline passed before response');
      return {forecastId:[cycleAt,role,r.questionId].join('|'),roundId:cycleAt,questionId:r.questionId,role,
        model:response.model || response.modelVersion || request.request?.model || configuredModel,
        asOf,recordedAt,state:r.probability===null?'abstained':'forecast',probability:r.probability,
        evidenceIds:JSON.stringify(r.evidenceIds),reasoning:JSON.stringify(r.supporting),opposing,missing,
        updateConditions,revision};
    });
    const thresholds=rows.filter(r=>['P01','P02','P03'].includes(r.questionId) && r.probability!==null).sort((a,b)=>a.questionId.localeCompare(b.questionId));
    if(thresholds.some((r,i)=>i>0 && thresholds[i-1].probability<r.probability)) throw new Error('Incoherent threshold batch');
    return {rows,failure:null};
  } catch(error) {return {rows:[],failure:String(error.message)};}
}
module.exports={validateHourly};
