"""Add the Week 1 timed entry while keeping the existing manual workflow entry."""
from copy import deepcopy
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

# The n8n cron format has six fields and no year. The guard bounds actual work to Week 1.
RULES = {
    "collection": ["0 0 * 8-12 12 *"],
    "hourly-forecast": ["0 5 * 8-12 12 *"],
    "evaluation": ["0 5 10 11 12 *", "0 5 0 13 12 *"],
}


def add_schedule(workflow, kind):
    manual = next(n for n in workflow["nodes"] if n["type"]=="n8n-nodes-base.manualTrigger")
    schedule = "Week 1 schedule"
    guard = "Check Week 1 dates"
    end = "2026-12-13T00:15:00-05:00" if kind=="evaluation" else "2026-12-13T00:00:00-05:00"
    def node(name, node_type, version, position, params):
        return dict(name=name,type="n8n-nodes-base."+node_type,typeVersion=version,position=position,
                    id=str(uuid5(NAMESPACE_URL,"week1/"+kind+"/"+name)),parameters=params)
    workflow["nodes"]=[n for n in workflow["nodes"] if n["name"] not in {schedule,guard}]
    workflow["nodes"].extend([
        node(schedule,"scheduleTrigger",1.2,[-240,260],{"rule":{"interval":[
            {"field":"cronExpression","expression":value} for value in RULES[kind]]}}),
        node(guard,"code",2,[0,260],{"jsCode":
            "const time = Date.now();\n"
            "const start = Date.parse('2026-12-08T00:00:00-05:00');\n"
            f"const end = Date.parse('{end}');\n"
            "return time >= start && time < end ? $input.all() : [];"}),
    ])
    workflow["connections"][schedule]={"main":[[{"node":guard,"type":"main","index":0}]]}
    workflow["connections"][guard]=deepcopy(workflow["connections"][manual["name"]])
    workflow["settings"]["timezone"]="America/New_York"
    workflow["active"]=False


if __name__=="__main__":
    path=Path(__file__).with_name("collection.json")
    workflow=json.loads(path.read_text(encoding="utf-8-sig"))
    add_schedule(workflow,"collection")
    path.write_text(json.dumps(workflow,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
