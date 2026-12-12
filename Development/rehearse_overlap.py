"""Run overlapping native n8n Data Table writes on copies of a Week 1 SQLite database."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from uuid import uuid4

from sqlite_uniqueness import inspect

ROOT=Path(__file__).resolve().parents[1]


def make_fixture(label, probability):
    source=json.loads((ROOT/"Development/hourly-forecast.json").read_text())
    names=["Manual hourly run","Open Predictions","Read Predictions","Append forecasts"]
    nodes=[next(n for n in source["nodes"] if n["name"]==name) for name in names]
    row=dict(forecastId="overlap|Quantitative|P05",roundId="overlap",role="Quantitative",questionId="P05",
             probability=probability,state="forecast",model="Synthetic writer "+label)
    code="""
const rows=$input.all().map(i=>i.json);
const readAt=new Date().toISOString();
const row=ROW;
if(rows.some(r=>r.forecastId===row.forecastId)) return [];
await new Promise(resolve=>setTimeout(resolve,8000));
return [{json:{...row,asOf:readAt,recordedAt:new Date().toISOString()}}];
""".replace("ROW",json.dumps(row))
    nodes.insert(3,dict(id=str(uuid4()),name="Wait after observing empty slot",type="n8n-nodes-base.code",
                        typeVersion=2,position=[0,400],parameters=dict(jsCode=code)))
    return dict(id="WeekRaceWriter"+label,name="Synthetic overlapping writer "+label,active=False,nodes=nodes,
                settings=dict(executionOrder="v1"),connections={
                a["name"]:{"main":[[{"node":b["name"],"type":"main","index":0}]]} for a,b in zip(nodes,nodes[1:])})


def run(cli,folder,port,args,log):
    env=dict(os.environ,N8N_USER_FOLDER=str(folder),N8N_DIAGNOSTICS_ENABLED="false",
             N8N_RUNNERS_BROKER_LISTEN_ADDRESS="127.0.0.1",N8N_RUNNERS_BROKER_PORT=str(port))
    with log.open("wb") as out:
        return subprocess.run(["node",str(cli),*args],env=env,stdout=out,stderr=subprocess.STDOUT,timeout=90).returncode


def trace(path):
    text=path.read_text(encoding="utf-8",errors="replace").replace("\r\n","\n")
    begin=text.find('{\n  "data"')
    if begin<0:
        raise ValueError("Execution trace unavailable in "+str(path))
    obj=json.JSONDecoder().raw_decode(text[begin:])[0]
    result=obj["data"]["resultData"]
    runs=result["runData"]
    proposed=runs["Wait after observing empty slot"][0]["data"]["main"][0]
    error=result.get("error") or {}
    return dict(status=obj["status"],proposal=proposed[0]["json"] if proposed else None,
                error=error.get("message"),detail=error.get("description"))


def experiment(cli,source,project,base_port,guarded):
    # Use an empty n8n user directory for each trial; never run the experiment on its source.
    folder=Path(tempfile.mkdtemp(prefix="predictive-write-race-"))
    db_path=folder/".n8n/database.sqlite"
    db_path.parent.mkdir()
    origin=sqlite3.connect(source.resolve(strict=True).as_uri()+"?mode=ro",uri=True)
    db=sqlite3.connect(db_path)
    try:
        origin.backup(db)
        if db.execute("select count(*) from credentials_entity").fetchone()[0]:
            raise ValueError("The rehearsal requires a credential-free local fixture")
        tid=db.execute("select id from data_table where projectId=? and name='Predictions'",(project,)).fetchone()[0]
        config=inspect(db,project,apply=guarded)
        if not guarded and any(r["state"]!="absent" for r in config):
            raise ValueError("The control fixture already has Week 1 constraints")
        workflows=folder/"workflows.json"
        workflows.write_text(json.dumps([make_fixture("A",.2),make_fixture("B",.8)]))
        if run(cli,folder,base_port,["import:workflow","--input="+str(workflows)],folder/"import.log"):
            raise ValueError("Import failed in "+str(folder))
        def execute(label,port,suffix):
            log=folder/(label+suffix+".log")
            run(cli,folder,port,["execute","--id=WeekRaceWriter"+label,"--rawOutput"],log)
            return trace(log)
        with ThreadPoolExecutor(2) as pool:
            a=pool.submit(execute,"A",base_port,"")
            b=pool.submit(execute,"B",base_port+1,"")
            writers=[a.result(),b.result()]
        rows=lambda:db.execute(f'SELECT id,model,probability,asOf,recordedAt FROM "data_table_user_{tid}" WHERE forecastId=? ORDER BY id',("overlap|Quantitative|P05",)).fetchall()
        saved=rows()
        proposals=[w["proposal"] for w in writers]
        if not all(proposals) or max(datetime.fromisoformat(p["asOf"]) for p in proposals)>=min(datetime.fromisoformat(p["recordedAt"]) for p in proposals):
            raise ValueError("The two reads did not overlap")
        successes=sum(w["status"]=="success" for w in writers)
        if len(saved)!=(1 if guarded else 2) or successes!=len(saved):
            raise ValueError(f"Unexpected writer results in {folder}: {writers}")
        replay=execute("B",base_port,"-replay") if guarded else None
        if guarded and (replay["status"]!="success" or replay["proposal"] is not None or saved!=rows()):
            raise ValueError("Retry changed the stored forecast")
        return dict(constraints=config,overlapConfirmed=True,writers=writers,stored=saved,replay=replay)
    finally:
        db.close()
        origin.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cli",type=Path)
    p.add_argument("source",type=Path)
    p.add_argument("project")
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=15810)
    args=p.parse_args()
    report=dict(environment="Isolated copies of credential-free local n8n SQLite data. Synthetic forecasts.")
    for guarded in (False,True):
        report["guarded" if guarded else "control"]=experiment(args.cli,args.source,args.project,args.port,guarded)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,indent=2)
        out.write("\n")
    print("Two concurrent writers verified, with and without constraints.")
