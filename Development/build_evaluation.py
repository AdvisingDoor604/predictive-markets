from pathlib import Path
import json
from uuid import uuid5, NAMESPACE_URL
from week_schedule import add_schedule

base = Path(__file__).resolve().parent
opening = json.loads((base / "first-forecast.json").read_text(encoding="utf-8-sig"))
nodes = []
def node(name, kind, params, version=1, **options):
    nodes.append(dict(name=name, type="n8n-nodes-base."+kind, typeVersion=version,
                      id=str(uuid5(NAMESPACE_URL,"predictive-week1/evaluation/"+name)),
                      position=[len(nodes)*220,0], parameters=params, **options))

node("Manual review", "manualTrigger", {})
for title in ["Questions","Predictions","Evidence","Outcomes"]:
    if title == "Outcomes":
        columns = [{"name":k,"type":"number" if k=="actual" else "string"} for k in
                   ["questionId","status","actual","verifiedAt","sourceUrl","evidenceId"]]
        params = {"resource":"table","operation":"create","tableName":title,"columns":{"column":columns},
                  "options":{"createIfNotExists":True}}
    elif title == "Evidence":
        collector = json.loads((base / "collection.json").read_text(encoding="utf-8-sig"))
        params = next(n["parameters"] for n in collector["nodes"] if n["name"]=="Open Evidence table")
    else:
        params = next(n["parameters"] for n in opening["nodes"] if n["name"]=="Open "+title)
    node("Open "+title,"dataTable",params,1.1,executeOnce=True)
    node("Read "+title,"dataTable",{"resource":"row","operation":"get","returnAll":True,"dataTableId":{
        "__rl":True,"mode":"id","value":"={{ $('Open "+title+"').first().json.id }}"}},1.1,alwaysOutputData=True,executeOnce=True)
code = (base / "evaluate.cjs").read_text(encoding="utf-8-sig").split("module.exports")[0]
code += """
const rows = name => $(name).all().map(item => item.json).filter(row => row.questionId);
const questions = rows('Read Questions'), saved = rows('Read Outcomes');
const evidence = $('Read Evidence').all().map(item => item.json).filter(e => e.evidenceId);
const now = new Date().toISOString();
const candidates = [];
for (const q of questions) {
  if (instant(now) < instant(q.deadline) || labRules[q.questionId]) continue;
  const reviews = evidence.filter(e => e.source === 'Reviewed settlement' && (e.question === q.questionId ||
    (e.question === 'P01-P03' && ['P01','P02','P03'].includes(q.questionId)))
    && instant(e.observed) === instant(q.deadline) && instant(e.retrieved) <= instant(now));
  if (reviews.length > 1) throw new Error('Ambiguous settlement extracts for '+q.questionId);
  if (reviews.length) {
    const e = reviews[0];
    const prior = saved.find(o => o.questionId === q.questionId && o.status === 'verified');
    if (prior && prior.evidenceId !== e.evidenceId) throw new Error('Changed settlement evidence for '+q.questionId);
    if (!prior) candidates.push({questionId:q.questionId, status:'verified', actual:reviewedActual(q,e),
      verifiedAt:now, sourceUrl:e.url, evidenceId:e.evidenceId});
  }
}
const result = evaluate(questions, rows('Read Predictions'), [...saved,...candidates], now, evidence);
const pending = [];
for (const r of result.questions.filter(r => r.status === 'verified')) {
  const existing = saved.filter(o => o.questionId === r.questionId && o.status === 'verified');
  if (existing.length > 1 || existing.some(o => o.evidenceId !== r.evidenceId || o.actual !== r.outcome ||
      instant(o.verifiedAt) > instant(now))) throw new Error('Conflicting stored outcome for '+r.questionId);
  if (!existing.length) pending.push({questionId:r.questionId, status:'verified', actual:r.outcome, verifiedAt:now,
    sourceUrl:r.sourceUrl, evidenceId:r.evidenceId});
}
return [{json:{result,pending}}];
"""
node("Score at 24 hours","code",{"jsCode":code},2)
node("Any new outcomes?", "if", {"conditions":{"options":{"typeValidation":"strict","version":2},
     "conditions":[{"leftValue":"={{ $json.pending.length }}","rightValue":0,
     "operator":{"type":"number","operation":"gt"}}],"combinator":"and"}},2.2)
node("New verified outcomes","code",{"jsCode":"return $json.pending.map(json=>({json}));"},2)
table = next(n["parameters"]["dataTableId"] for n in nodes if n["name"] == "Read Outcomes")
node("Insert verified outcomes","dataTable",{"resource":"row","operation":"insert","dataTableId":table,
     "columns":{"mappingMode":"autoMapInputData","value":{}},"options":{}},1.1)
node("Read saved outcomes","dataTable",{"resource":"row","operation":"get","returnAll":True,
     "dataTableId":table},1.1,alwaysOutputData=True,executeOnce=True)
node("Verify saved outcomes","code",{"jsCode":"""
const {result,pending}=$('Score at 24 hours').first().json;
const saved=$input.all().map(i=>i.json).filter(o=>o.status==='verified');
for (const row of result.questions.filter(r=>r.status==='verified')) {
  const matches=saved.filter(o=>o.questionId===row.questionId);
  const o=matches[0];
  const expected=pending.find(p=>p.questionId===row.questionId) ??
    $('Read Outcomes').all().map(i=>i.json).find(p=>p.questionId===row.questionId && p.status==='verified');
  if(matches.length!==1 || o.actual!==row.outcome || o.sourceUrl!==row.sourceUrl ||
     o.evidenceId!==row.evidenceId || o.verifiedAt!==expected.verifiedAt) throw new Error('Outcome readback failed for '+row.questionId);
}
return [{json:{...result,insertedOutcomes:pending.length,storedVerifiedOutcomes:saved.length}}];
"""},2)
workflow = dict(name="Week 1 - resolution review",nodes=nodes, active=False,settings=opening["settings"],
                connections={a["name"]:{"main":[[{"node":b["name"],"type":"main","index":0}]]}
                             for a,b in zip(nodes,nodes[1:])})
workflow["connections"]["Any new outcomes?"]["main"].append([{"node":"Read saved outcomes","type":"main","index":0}])
add_schedule(workflow,"evaluation")
(base / "evaluation.json").write_text(json.dumps(workflow,indent=2)+"\n",encoding="utf-8")
