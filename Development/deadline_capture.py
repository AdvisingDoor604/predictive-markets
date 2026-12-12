"""Capture the two Friday settlement sources once, or verify an existing capture offline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from bs4 import BeautifulSoup
import requests
from audit_threshold_settlements import WEIGHTS, token_shares

VIDEO = "https://artificialanalysis.ai/video/leaderboard/text-to-video"
FRIDAY = "2026-12-11T15:00:00+00:00"
TARGET = "2026-12-10"
HEADERS = ("Date", "Age", "Cache-Control", "ETag", "Last-Modified", "X-Vercel-Cache", "Content-Type")
FILES = {"weights":"weights.json", "video":"leaderboard.html"}


def sources(day):
    date.fromisoformat(day)
    return {"weights":f"{WEIGHTS}&from={day}&to={day}", "video":VIDEO}


def extract(key, body, day):
    if key == "weights":
        shares = token_shares(json.loads(body,parse_float=Decimal))
        if set(shares) != {day}:
            raise ValueError("Missing or unexpected token-volume date")
        return {"day":day, "openSharePercent":str(shares[day])}
    soup = BeautifulSoup(body, "html.parser")
    choices = [b.get_text(" ",strip=True) for b in soup.select('button[role=radio][aria-checked=true]')]
    categories = [b.get_text(" ",strip=True) for b in soup.select('button[aria-haspopup=dialog]')]
    if sorted(choices) != ["All","With Audio"] or sum(bool(re.fullmatch(r"Category\s*:\s*Overall",c)) for c in categories)!=1:
        raise ValueError("Unverified leaderboard filters")
    tables = soup.select("table")
    if len(tables)!=1:
        raise ValueError("Ambiguous leaderboard")
    headings = [h.get_text(" ",strip=True) for h in tables[0].select("thead th")]
    if headings[1:4] != ["Range","Model","Elo"]:
        raise ValueError("Unexpected leaderboard columns")
    ranks = []
    names = set()
    leaders = []
    for tr in tables[0].select("tbody tr"):
        cells = tr.find_all("td",recursive=False)
        if len(cells)<4:
            raise ValueError("Incomplete rank row")
        rank = int(cells[0].get_text(strip=True))
        name = cells[2].get_text(" ",strip=True)
        creators = cells[2].select('img[alt$=" logo"]')
        if rank<1 or (ranks and rank<ranks[-1]) or not name or name in names or len(creators)!=1:
            raise ValueError("Unverified rank order or model identity")
        ranks.append(rank)
        names.add(name)
        if rank==1:
            leaders.append({"model":name,"creator":creators[0]["alt"].removesuffix(" logo")})
    if not leaders or len(leaders)==len(ranks):
        raise ValueError("No confirmed boundary after first place")
    return {"mode":"With Audio", "category":"Overall", "weights":"All",
            "publishedRows":len(ranks), "leaders":leaders}


def now():
    return datetime.now(timezone.utc).isoformat()


def collect(source, day):
    key,url = source
    receipt = {"url":url,"requestedAt":now()}
    body = None
    try:
        response = requests.get(url, timeout=(5,20), allow_redirects=False)
        body = response.content
        receipt.update(receivedAt=now(), status=response.status_code,
                       headers={h:response.headers[h] for h in HEADERS if h in response.headers},
                       sha256=hashlib.sha256(body).hexdigest(), bytes=len(body))
        if response.status_code!=200:
            raise ValueError(f"HTTP {response.status_code}")
        receipt["observation"] = extract(key,body,day)
    except (requests.RequestException, ValueError, KeyError, TypeError, ArithmeticError) as error:
        receipt.setdefault("receivedAt",now())
        receipt["error"] = str(error)
    return key,receipt,body


def capture(path, day):
    if path.exists():
        raise FileExistsError(path)
    with ThreadPoolExecutor(max_workers=2) as pool:
        captured = list(pool.map(lambda s:collect(s,day),sources(day).items()))
    manifest = {"sourceDay":day,"registeredDeadline":FRIDAY,"sources":{k:r for k,r,_ in captured}}
    # Build the archive before opening the final path; later runs cannot replace a prior observation.
    buf = BytesIO()
    with ZipFile(buf,"w",ZIP_DEFLATED) as archive:
        for key,_,body in captured:
            if body is not None:
                archive.writestr(FILES[key],body)
        archive.writestr("manifest.json",json.dumps(manifest,indent=2))
    with path.open("xb") as out:
        out.write(buf.getvalue())
    return verify(path)


def verify(path):
    with ZipFile(path) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("Duplicate archive entries")
        manifest=json.loads(archive.read("manifest.json"))
        day=manifest["sourceDay"]
        urls=sources(day)
        if set(manifest["sources"]) != set(urls) or manifest["registeredDeadline"] != FRIDAY:
            raise ValueError("Invalid manifest sources or deadline")
        for key,r in manifest["sources"].items():
            start,end = [datetime.fromisoformat(r[k]) for k in ["requestedAt","receivedAt"]]
            if start.utcoffset() is None or end.utcoffset() is None or start>end or r["url"] != urls[key]:
                raise ValueError("Invalid receipt time or source")
            if "sha256" in r:
                body=archive.read(FILES[key])
                if hashlib.sha256(body).hexdigest()!=r["sha256"] or len(body)!=r["bytes"]:
                    raise ValueError("Archived source differs from receipt")
            elif not r.get("error") or FILES[key] in archive.namelist():
                raise ValueError("Missing response identity")
            if "observation" in r:
                if "error" in r or r.get("status")!=200 or "sha256" not in r or extract(key,body,day)!=r["observation"]:
                    raise ValueError("Source does not reproduce the observation")
            elif not r.get("error"):
                raise ValueError("Missing observation state")
            deadline=datetime.fromisoformat(FRIDAY)
            r["timing"]="before deadline" if end<deadline else "after deadline" if start>deadline else "request spans deadline"
        return manifest


def threshold_draft(manifest):
    receipt = manifest["sources"]["weights"]
    if manifest["sourceDay"] != TARGET or "observation" not in receipt:
        raise ValueError("The draft needs the registered Dec 10 token-volume row")
    if receipt["timing"] == "before deadline":
        raise ValueError("A pre-deadline observation cannot supply the closing extract")
    share = receipt["observation"]["openSharePercent"]
    return {"evidenceId":"weights|"+receipt["receivedAt"]+"|"+receipt["sha256"],
            "question":"P01-P03","source":"Pending settlement review",
            "url":"https://vercel.com/ai-gateway/leaderboards/models?group=weights",
            "observed":receipt["receivedAt"],"retrieved":receipt["receivedAt"],
            "fact":"Open weight share of token volume (%)",
            "value":json.dumps({"sourceDay":TARGET,"openSharePercent":share,
                "extract":f"Dec 10 token volume, Open Weights share {share}%.",
                "sourceUrl":receipt["url"],"responseSHA256":receipt["sha256"],
                "requestedAt":receipt["requestedAt"],"receivedAt":receipt["receivedAt"],
                "headers":receipt["headers"],"timing":receipt["timing"]})}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest="cmd",required=True)
    take=cmd.add_parser("capture")
    take.add_argument("archive",type=Path)
    take.add_argument("--day",default=TARGET)
    read=cmd.add_parser("verify")
    read.add_argument("archive",type=Path)
    draft=cmd.add_parser("threshold-draft")
    draft.add_argument("archive",type=Path)
    args=parser.parse_args()
    manifest=capture(args.archive,args.day) if args.cmd=="capture" else verify(args.archive)
    print(json.dumps(threshold_draft(manifest) if args.cmd=="threshold-draft" else manifest,indent=2))
    raise SystemExit(int(any("error" in r for r in manifest["sources"].values())))
