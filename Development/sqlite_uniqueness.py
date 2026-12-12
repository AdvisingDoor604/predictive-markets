"""Inspect or install Week 1 uniqueness constraints on an explicitly selected n8n SQLite project."""
import argparse
import json
from pathlib import Path
import re
import sqlite3

# The scheduled and manual workflows write these keys. Only verified outcomes are final.
RULES = [
    ("Predictions", ("forecastId",), None),
    ("Predictions", ("roundId","questionId","role"), None),
    ("Evidence", ("evidenceId",), None),
    ("Outcomes", ("questionId",), "verified"),
    ("Questions", ("questionId",), None),
    ("Companies", ("company",), None),
]


def inspect(db, project, apply=False):
    report=[]
    db.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
    try:
        for title, keys, status in RULES:
            ids=db.execute("SELECT id FROM data_table WHERE name=? AND projectId=?",(title,project)).fetchall()
            if len(ids)!=1 or not re.fullmatch(r"[A-Za-z0-9_-]+",ids[0][0]):
                raise ValueError(f"Expected exactly one {title} table in this project")
            table="data_table_user_"+ids[0][0]
            name="week1_unique_"+ids[0][0]+"_"+"_".join(keys)
            columns={r[1] for r in db.execute(f'PRAGMA table_info("{table}")')}
            if set(keys)-columns or (status and "status" not in columns):
                raise ValueError(f"Unexpected {title} schema")
            fields=",".join(f'"{k}"' for k in keys)
            predicate='"status"=\'verified\'' if status else "1"
            duplicate=db.execute(f'SELECT 1 FROM "{table}" WHERE {predicate} GROUP BY {fields} HAVING count(*)>1 LIMIT 1').fetchone()
            missing=" OR ".join(f'"{k}" IS NULL OR trim("{k}")=\'\'' for k in keys)
            invalid=db.execute(f'SELECT 1 FROM "{table}" WHERE {predicate} AND ({missing}) LIMIT 1').fetchone()
            if duplicate or invalid:
                raise ValueError(f"{title} has duplicate or missing {keys}. No records have been changed.")
            sql=f'CREATE UNIQUE INDEX "{name}" ON "{table}" ({fields})'
            if status:
                sql+=" WHERE "+predicate
            stored=db.execute("SELECT sql FROM sqlite_master WHERE name=?",(name,)).fetchone()
            if stored and stored[0]!=sql:
                raise ValueError("Unexpected existing index definition for "+name)
            if apply and not stored:
                db.execute(sql)
            report.append(dict(table=title,columns=list(keys),state="present" if stored else "created" if apply else "absent"))
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database",type=Path)
    p.add_argument("project",help="Exact n8n project ID")
    p.add_argument("--apply",action="store_true",help="Create missing indexes in one SQLite transaction")
    args=p.parse_args()
    mode="rw" if args.apply else "ro"
    connection=sqlite3.connect(args.database.resolve(strict=True).as_uri()+"?mode="+mode,uri=True,timeout=15)
    try:
        print(json.dumps(inspect(connection,args.project,args.apply),indent=2))
    finally:
        connection.close()
