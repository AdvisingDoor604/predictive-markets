"""Build the manual hourly version of forecasting workflow B from the frozen opening artifacts."""
import csv, hashlib, json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from week_schedule import add_schedule

base=Path(__file__).resolve().parent
root=base.parent
def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def js(path):
    return (base/path).read_text(encoding="utf-8-sig").strip()
opening=load(root/"Deliverables/first-forecast-inputs.json")["evidence"]
records=load(root/"Deliverables/first-forecast-results.json")["predictions"]
keys=["questionId","role","model","state","probability","asOf","evidenceIds"]
opening_rows={p["forecastId"]:{k:p[k] for k in keys} for p in records}
frozen={"docs":{},"weights":{},"labs":{"P05":{},"P06":{}}}
for p in (root/"References/opening-release-inventories").glob("*.md"):
    frozen["docs"][p.stem]=hashlib.sha256(p.read_text(encoding="utf-8-sig").strip().encode()).hexdigest()
with (root/"References/vercel-token-volume-by-weights.csv").open(encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        if r["name"]=="Open Weights" and r["metric"]=="tokens" and r["modality"]=="all" and r["date"]>="2026-11-01":
            frozen["weights"][r["date"]]=float(r["share_percent"])
for r in load(root/"References/first-forecast-lab-history.json")["rows"]:
    if r["date"]>="2026-11-01":
        key={"openai":"P05","anthropic":"P06"}[r["name"]]
        frozen["labs"][key][r["date"]]=r["share_percent"]
docs={"openai-changelog":"https://developers.openai.com/api/docs/changelog.md","openai-models":"https://developers.openai.com/api/docs/models.md",
      "claude-changelog":"https://platform.claude.com/docs/en/release-notes/overview.md","claude-models":"https://platform.claude.com/docs/en/models/overview.md",
      "gemini-changelog":"https://aistudio.google.com/docs/changelog","gemini-models":"https://aistudio.google.com/docs/models"}
nodes=[]
def node(name,kind,params,ver=1,**extra):
    n=dict(name=name,type="n8n-nodes-base."+kind,id=str(uuid5(NAMESPACE_URL,"week1/hourly/"+name)),
           position=[len(nodes)*210,0],typeVersion=ver,parameters=params,**extra)
    nodes.append(n)
def code(name,body):
    node(name,"code",{"jsCode":body},2)
def table_id(title):
    return {"__rl":True,"mode":"id","value":"={{ $('Open "+title+"').first().json.id }}"}
def read(title,name):
    node(name,"dataTable",{"resource":"row","operation":"get","returnAll":True,"dataTableId":table_id(title)},1.1,executeOnce=True,alwaysOutputData=True)
def append(title,name):
    node(name,"dataTable",{"resource":"row","operation":"insert","columns":{"mappingMode":"autoMapInputData","value":{}},"dataTableId":table_id(title),"options":{}},1.1,alwaysOutputData=True)
node("Manual hourly run","manualTrigger",{})
evaluation=load(base/"evaluation.json")
for title in ["Questions","Predictions","Evidence"]:
    params=next(n["parameters"] for n in evaluation["nodes"] if n["name"]=="Open "+title)
    node("Open "+title,"dataTable",params,1.1,executeOnce=True)
    read(title,"Read "+title)
code("Source plan","""const day=$now.setZone('America/New_York').toISODate();
const completed=$now.setZone('America/New_York').minus({days:1}).toISODate();
const cycleAt=new Date(Math.floor(Date.now()/3600000)*3600000).toISOString();
const spec="""+json.dumps(docs)+""";
spec.weights='https://vercel.com/api/ai/v5/gateway-model-leaderboard?groupBy=weightClass&from=2026-11-01&to='+day;
spec.labs='https://vercel.com/api/ai/leaderboard-export?dataset=labs&from=2026-11-01&to='+completed;
spec.video='https://artificialanalysis.ai/video/leaderboard/text-to-video';
return [{json:{day,completed,cycleAt,spec,opening:"""+json.dumps(opening)+",openingRows:"+json.dumps(opening_rows)+",frozen:"+json.dumps(frozen)+"}}];")
code("Public requests","return Object.entries($json.spec).map(([key,url])=>({json:{key,url,accept:key==='video'?'text/html':['weights','labs'].includes(key)?'application/json':'text/markdown'}}));")
node("Fetch public sources","httpRequest",{"url":"={{ $json.url }}","sendHeaders":True,"headerParameters":{"parameters":[{"name":"Accept","value":"={{ $json.accept }}"}]},"options":{"timeout":25000,"response":{"response":{"fullResponse":True,"responseFormat":"text","outputPropertyName":"body","neverError":True}}}},4.2,onError="continueRegularOutput")
code("Normalize responses",r"""return $input.all().map((item,i)=>{
  const source=$('Public requests').itemMatching(i).json;
  const {statusCode,body}=item.json;
  return {json:{...source,ok:statusCode===200 && typeof body==='string',body:typeof body==='string'?body.replace(/\r\n?/g,'\n').trim():''}};
});""")
node("Fingerprint responses","crypto",{"action":"hash","type":"SHA256","value":"={{ $json.body }}","dataPropertyName":"digest","encoding":"hex"},1)
code("Video page","return [{json:{html:$input.all().find(i=>i.json.key==='video')?.json.body || '<html></html>'}}];")
selectors={"selected":"button[role=radio][aria-checked=true]","categories":"button[aria-haspopup=dialog]","tables":"table thead","ranks":"table tbody tr td:nth-child(1)","models":"table tbody tr td:nth-child(3)","creators":"table tbody tr td:nth-child(3) img[alt$=' logo']","elos":"table tbody tr td:nth-child(4)","samples":"table tbody tr td:nth-child(5)"}
node("Read published ranks","html",{"operation":"extractHtmlContent","sourceData":"json","dataPropertyName":"html","extractionValues":{"values":[dict(key=k,cssSelector=v,returnArray=True,**({"returnValue":"attribute","attribute":"alt"} if k=="creators" else {"returnValue":"text"})) for k,v in selectors.items()]},"options":{}},1.1)
code("Build blinded packets",js("hourly_packets.js"))
code("New packet receipts","""const {cycleAt,recordedAt,current,sources}=$json;
const known=new Set($('Read Evidence').all().map(i=>i.json.evidenceId));
const rows=Object.entries(current).map(([question,packet])=>({evidenceId:['hourly',cycleAt,question].join('|'),question,
  observed:cycleAt,retrieved:recordedAt,source:'Hourly blinded packet',url:sources[question].receipts[0].url,fact:packet[0].fact,
  value:JSON.stringify({packet,...sources[question]})})).filter(e=>!known.has(e.evidenceId));
return [{json:{rows}}];""")
def conditional_write(title,name,after):
    flag="Any "+name+"?"
    node(flag,"if",{"conditions":{"options":{"caseSensitive":True,"typeValidation":"strict","version":2},"conditions":[{"leftValue":"={{ $json.rows.length }}","rightValue":0,"operator":{"type":"number","operation":"gt"}}],"combinator":"and"},"options":{}},2.2)
    code("Unpack "+name,"return $json.rows.map(json=>({json}));")
    append(title,"Append "+name)
    return flag,after
skips=[conditional_write("Evidence","receipts","Saved packet evidence")]
read("Evidence","Saved packet evidence")
planner=js("carry_forward.cjs").split("module.exports")[0]
code("Plan hourly forecasts",planner+"\n"+js("hourly_plan.js"))
skips.append(conditional_write("Predictions","forecasts","Prepare Quantitative request"))
providers=load(base/"first-forecast.json")
for role,after in [("Quantitative","Prepare Fundamental request"),("Fundamental","Prepare Critical request"),
                   ("Critical","Read back forecasts")]:
    prepare="Prepare "+role+" request"
    code(prepare,"const role="+json.dumps(role)+";\n"+js("hourly_request.js"))
    flag="Need "+role+" update?"
    template=next(n for n in nodes if n["name"]=="Any forecasts?")
    conditions=json.loads(json.dumps(template["parameters"]))
    conditions["conditions"]["conditions"][0]["leftValue"]="={{ $json.pending.length }}"
    node(flag,"if",conditions,2.2)
    skips.append((flag,after))
    provider=next(n for n in providers["nodes"] if n["name"]==role+" analyst")
    node("Call "+role,"httpRequest",provider["parameters"],provider["typeVersion"],credentials=provider["credentials"],onError="continueRegularOutput",
         retryOnFail=True,maxTries=4,waitBetweenTries=5000)  # Gemini returned 503 high demand in hosted runs 27 and 37
    validate=js("hourly_validator.cjs").split("module.exports")[0]
    code("Check "+role+" response",validate+"\nreturn [{json:validateHourly($input.first().json,$('"+prepare+"').first().json,new Date().toISOString())}];")
    skips.append(conditional_write("Predictions",role+" updates",after))
read("Predictions","Read back forecasts")
code("Verify hourly run","""const plan=$('Plan hourly forecasts').first().json;
const saved=$input.all().map(i=>i.json).filter(p=>p.roundId===plan.cycleAt);
if(saved.length!==new Set(saved.map(p=>p.forecastId)).size) throw new Error('Duplicate hourly forecasts');
const expected=[...plan.rows];
const failures={};
for(const role of ['Quantitative','Fundamental','Critical']) {
 const check=$('Check '+role+' response');
 if(!check.isExecuted) continue;
 const result=check.first().json;
 expected.push(...result.rows);
 if(result.failure) failures[role]=result.failure;
}
for(const planned of expected) {
 const p=saved.find(p=>p.forecastId===planned.forecastId);
 if(!p || Object.keys(planned).some(k=>p[k]!==planned[k])) throw new Error('Hourly forecast readback failed: '+planned.forecastId);
}
return [{json:{cycleAt:plan.cycleAt,recordedAt:plan.recordedAt,receivedQuestions:plan.receivedQuestions,alreadyPresent:plan.alreadyPresent,
  appended:expected.length,stored:saved.length,abstentions:saved.filter(p=>p.probability===null).length,
  recalculated:saved.filter(p=>p.model==='Historical daily changes (deterministic)' && p.state==='forecast').map(p=>({id:p.questionId,probability:p.probability})),
  providerFailures:failures,queued:plan.queued.filter(q=>!saved.some(p=>p.role===q.role && p.questionId===q.questionId)),unavailable:plan.unavailable,
  retryChanges:plan.retryChanges,reusedReceipts:plan.reusedReceipts}}];""")
edge=lambda name:{"node":name,"type":"main","index":0}
connections={a["name"]:{"main":[[edge(b["name"])]]} for a,b in zip(nodes,nodes[1:])}
for flag,after in skips:connections[flag]["main"].append([edge(after)])
w={"name":"Week 1 hourly forecasting","active":False,"settings":{"executionOrder":"v1","timezone":"America/New_York","saveManualExecutions":True},"nodes":nodes,"connections":connections}
add_schedule(w,"hourly-forecast")
(base/"hourly-forecast.json").write_text(json.dumps(w,indent=2)+"\n",encoding="utf8",newline="\n")
