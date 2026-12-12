'use strict';

// Feed this planner complete, blinded question packets from two successful collection cycles.
// Missing or stale collection results must be absent from the current packet map.
function planHour({previous, current, predictions, questions, cycleAt, recordedAt, decisionPackets}) {
  const hour = Date.parse(cycleAt);
  if (!Number.isFinite(hour) || new Date(hour).toISOString() !== cycleAt || hour % 3600000) {
    throw new Error('Expected a UTC hourly boundary');
  }
  const recorded = Date.parse(recordedAt);
  if (!Number.isFinite(recorded) || recorded < hour || recorded >= hour + 3600000) throw new Error('Recording time outside cycle');
  const append = [], reanalyzeRoles = [], unavailable = [];
  const existing = new Set(predictions.map(p => p.forecastId));
  const stableFacts = rows => {
    if (!Array.isArray(rows) || !rows.length || rows.some(e => !e.id || typeof e.fact !== 'string' || !e.fact.trim())) return null;
    return JSON.stringify(rows.map(e => JSON.stringify([e.id,e.fact])).sort());
  };
  for (const q of questions) {
    if (Date.parse(q.deadline) <= recorded || Date.parse(q.frozenAt) > hour) continue;
    const id=q.questionId;
    const facts=stableFacts(current[id]);
    if (!facts) { unavailable.push(id); continue; }
    const changed = facts !== stableFacts(previous[id]);
    for (const role of ['Quantitative','Fundamental','Critical']) {
      const forecastId=[cycleAt,role,id].join('|');
      if (existing.has(forecastId)) continue;
      if (changed) { reanalyzeRoles.push({questionId:id,role}); continue; }
      const candidates = predictions.filter(p => p.role === role && p.questionId === id &&
        Math.max(Date.parse(p.createdAt), Date.parse(p.recordedAt), Date.parse(p.asOf)) < hour)
        .sort((a,b) => Date.parse(b.asOf)-Date.parse(a.asOf));
      const prior = candidates[0];
      if (!prior || stableFacts(decisionPackets[prior.forecastId]) !== facts || !['forecast','abstained','carried-forward'].includes(prior.state)) {
        reanalyzeRoles.push({questionId:id,role}); continue;
      }
      const {id:dbId,createdAt,updatedAt,...fields}=prior;
      append.push({...fields, forecastId, roundId:cycleAt, asOf:recordedAt, recordedAt,
        state:prior.probability === null ? 'abstained' : 'carried-forward',
        revision:'Unchanged evidence. Carried forward from '+prior.forecastId});
    }
  }
  return {append,reanalyze:[...new Set(reanalyzeRoles.map(p=>p.questionId))],reanalyzeRoles,unavailable};
}
module.exports={planHour};
