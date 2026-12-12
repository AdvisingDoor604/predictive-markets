'use strict';

function instant(value) {
  if (typeof value !== 'string' || !/(Z|[+-]\d\d:\d\d)$/.test(value) || !Number.isFinite(Date.parse(value))) {
    throw new Error('Expected a timestamp with a timezone: ' + value);
  }
  return Date.parse(value);
}

function sourceMatches(question, url) {
  const origin = /^https:\/\/([a-z0-9.-]+)\//;
  const host = origin.exec(url)?.[1];
  return Boolean(host && (host === origin.exec(question.sourceUrl)?.[1]
    || (question.questionId === 'P04' && host === 'external-api.kalshi.com')));
}

const labRules = {
  P05: {fact:'openai requests share (%)', baseline:14.5067},
  P06: {fact:'anthropic spend share (%)', baseline:41.1879},
};

// A single reviewed chart value settles the three nested questions.
function reviewedActual(q, record) {
  const attestation = JSON.parse(record.value);
  if (record.question !== 'P01-P03') return attestation.actual;
  const strikes = {P01:554n, P02:594n, P03:627n};
  const raw = attestation.openSharePercent;
  if (!Object.hasOwn(strikes,q.questionId) || attestation.sourceDay !== '2026-12-10' ||
      typeof raw !== 'string' || !/^(0|[1-9]\d{0,2})(\.\d{1,40})?$/.test(raw)) {
    throw new Error('Invalid reviewed threshold measurement');
  }
  const [whole,fraction=''] = raw.split('.');
  const scale = 10n ** BigInt(fraction.length);
  const value = BigInt(whole + fraction);
  if (value > 100n*scale) throw new Error('Reviewed share exceeds 100%');
  return Number(10n*value > strikes[q.questionId]*scale);
}

// Collector URLs are generated in this exact form. Both date parameters are validated.
function labObservation(row, id, day) {
  const rule = labRules[id];
  const match = /^https:\/\/vercel\.com\/api\/ai\/leaderboard-export\?dataset=labs&from=(\d{4}-\d{2}-\d{2})&to=(\d{4}-\d{2}-\d{2})$/.exec(row.url);
  if (row.question !== id || row.source !== 'Vercel' || row.fact !== rule.fact ||
      row.observed !== day || !match || day < match[1] || day > match[2]) return null;
  const value = JSON.parse(row.value);
  if (!Number.isFinite(value) || value < 0 || value > 100) throw new Error('Invalid share for '+id);
  const identity = JSON.parse(row.evidenceId);
  if (day === '2026-12-11' && !Array.isArray(identity[2])) return null;
  const period = Array.isArray(identity[2]) ? [day,row.retrieved] : day;
  if (JSON.stringify([row.source,id,period,rule.fact,value]) !== row.evidenceId) {
    throw new Error('Share differs from its saved evidence identity for '+id);
  }
  return {row,value,time:instant(row.retrieved)};
}

function resolveLab(q, evidence, now) {
  const rule = labRules[q.questionId];
  if (!rule || now < instant(q.deadline)) return null;
  const observations = day => evidence.map(row => labObservation(row,q.questionId,day)).filter(Boolean);
  const anchor = observations('2026-12-06').find(x => x.value === rule.baseline && x.time <= instant(q.frozenAt));
  if (!anchor) return null;
  const eligible = observations('2026-12-11').filter(x => x.time >= instant('2026-12-12T00:00:00-05:00')
      && x.time <= instant(q.deadline)).sort((a,b) => b.time-a.time);
  if (!eligible.length) return null;
  const latest = eligible[0];
  if (eligible.some(x => x.time === latest.time && x.value !== latest.value)) throw new Error('Ambiguous closing share for '+q.questionId);
  return {questionId:q.questionId, actual:Number(latest.value > anchor.value), status:'verified',
    verifiedAt:new Date(now).toISOString(), resolutionDeadline:q.deadline, sourceUrl:latest.row.url, evidenceId:latest.row.evidenceId,
    baselineEvidenceId:anchor.row.evidenceId, observedShare:latest.value, baselineShare:anchor.value,
    retrieved:latest.row.retrieved};
}

function evaluate(questions, predictions, outcomes, now, evidence = []) {
  const roles = ['Quantitative', 'Fundamental', 'Critical'];
  const ids = questions.map(q => q.questionId).sort().join(',');
  if (ids !== 'P01,P02,P03,P04,P05,P06,P07,P08,P09,P10') throw new Error('Incomplete or duplicate Week 1 register');
  const report = [];
  const evaluatedAt = instant(now);
  for (const q of questions) {
    const deadline = instant(q.deadline);
    const cutoff = deadline - 86400000;
    const settled = outcomes.filter(o => o.questionId === q.questionId && o.status === 'verified'
      && instant(o.verifiedAt) <= evaluatedAt);
    if (settled.length > 1) throw new Error('Conflicting resolutions for ' + q.questionId);
    const manual = settled[0];
    if (manual) {
      if (instant(manual.verifiedAt) < deadline) throw new Error('Verified before deadline for '+q.questionId);
      const proof = evidence.filter(e => e.evidenceId === manual.evidenceId);
      const linked = proof[0];
      const covers = linked && (linked.question === q.questionId ||
        (linked.question === 'P01-P03' && ['P01','P02','P03'].includes(q.questionId)));
      if (proof.length !== 1 || !covers || linked.url !== manual.sourceUrl || !linked.fact ||
          instant(linked.retrieved) > instant(manual.verifiedAt)) throw new Error('Invalid verified evidence for '+q.questionId);
    }
    if (manual && !labRules[q.questionId]) {
      const record = evidence.find(e => e.evidenceId === manual.evidenceId);
      const officialVideoMarket = 'https://external-api.kalshi.com/trade-api/v2/markets/KXVIDEOAI-26DEC11-ALIB';
      const correctPage = record.url === q.sourceUrl || (q.questionId === 'P04' && record.url === officialVideoMarket);
      if (!correctPage || record.source !== 'Reviewed settlement' || instant(record.observed) !== deadline ||
          instant(record.retrieved) < deadline) {
        throw new Error('Invalid verified settlement source or observation time for '+q.questionId);
      }
      const attestation = JSON.parse(record.value);
      if (reviewedActual(q, record) !== manual.actual || !attestation.extract?.trim()) {
        throw new Error('Invalid verified settlement extract for '+q.questionId);
      }
    }
    const derived = resolveLab(q,evidence,evaluatedAt);
    if (manual && labRules[q.questionId] && (!derived || derived.actual !== manual.actual ||
        derived.evidenceId !== manual.evidenceId)) throw new Error('Manual lab outcome conflicts with dated evidence');
    if (derived && manual) derived.verifiedAt = manual.verifiedAt;
    const outcome = derived ?? manual;
    if (outcome && (instant(outcome.verifiedAt) < deadline || ![0, 1].includes(outcome.actual)
        || !outcome.evidenceId || !outcome.sourceUrl || !sourceMatches(q, outcome.sourceUrl))) {
      throw new Error('Invalid verified resolution for ' + q.questionId);
    }
    const cells = {};
    for (const role of roles) {
      const eligible = predictions.filter(p => p.questionId === q.questionId && p.role === role)
        .map(p => ({p, available: Math.max(instant(p.asOf), instant(p.recordedAt), instant(p.createdAt))}))
        .filter(x => x.available <= Math.min(evaluatedAt, cutoff) && instant(x.p.asOf) >= instant(q.frozenAt))
        .sort((a,b) => instant(b.p.asOf) - instant(a.p.asOf) || b.available - a.available);
      const p = eligible[0]?.p;
      const conflicts = eligible.slice(1).filter(({p:other,available}) =>
        other.forecastId === p.forecastId || (p.roundId && other.roundId === p.roundId) ||
        (available === eligible[0].available && instant(other.asOf) === instant(p.asOf)));
      if (conflicts.length) {
        cells[role] = {id:null, state:'conflicting forecasts', probability:null,
          conflictingIds:[p.forecastId,...conflicts.map(x=>x.p.forecastId)]};
        continue;
      }
      const probability = p?.probability ?? null;
      if (p && (p.state === 'abstained' ? probability !== null :
          !['forecast', 'carried-forward'].includes(p.state) || !Number.isFinite(probability) || probability < 0 || probability > 1)) {
        throw new Error('Invalid prediction ' + p.forecastId);
      }
      cells[role] = {id:p?.forecastId ?? null, state:p?.state ?? 'missing', probability};
    }
    const available = roles.map(r => cells[r].probability).filter(p => p !== null);
    cells.Combined = {members:available.length, probability:available.length ? available.reduce((a,b) => a+b,0)/available.length : null};
    const status = evaluatedAt < cutoff ? 'cutoff ahead' : evaluatedAt < deadline ? 'awaiting deadline' : outcome ? 'verified' : 'unresolved';
    for (const cell of Object.values(cells)) {
      cell.brier = status === 'verified' && cell.probability !== null ? (cell.probability - outcome.actual) ** 2 : null;
    }
    report.push({questionId:q.questionId, wording:q.wording, family:q.family, cutoff:new Date(cutoff).toISOString(),
      resolutionDetail:derived ?? null, status, outcome:outcome?.actual ?? null, evidenceId:outcome?.evidenceId ?? null, sourceUrl:outcome?.sourceUrl ?? q.sourceUrl, cells});
  }
  const thresholds = ['P01','P02','P03'].map(id => report.find(row => row.questionId === id));
  const resolvedThresholds = thresholds.filter(row => row.status === 'verified');
  if (resolvedThresholds.some((row,i) => i > 0 && row.outcome > resolvedThresholds[i-1].outcome)) {
    throw new Error('Contradictory nested threshold outcomes');
  }
  // Each method must score every member of a family before it enters the comparison.
  const groups = new Map();
  for (const row of report) groups.set(row.family, [...(groups.get(row.family) ?? []), row]);
  const common = [...groups].filter(([,rows]) => rows.every(row => roles.every(r => row.cells[r].brier !== null)));
  const mean = xs => xs.length ? xs.reduce((a,b) => a+b,0)/xs.length : null;
  const commonBrier = Object.fromEntries([...roles,'Combined'].map(role =>
    [role,mean(common.map(([,rows]) => mean(rows.map(row => row.cells[role].brier))))]));
  return {evaluatedAt:now, commonFamilies:common.map(([family]) => family), commonBrier, questions:report};
}

module.exports = {evaluate};

