#!/usr/bin/env python3
"""Read-only RIA DATEX II diagnostic; never invent road or speed data."""
import json, pathlib, sys, urllib.request, datetime
URL="https://traffic.api.bg/EsriBg.RIA.DatexII.WebApi/api/Accident/json"
def walk(x):
    if isinstance(x,dict):
        for k,v in x.items():
            yield k,v
            yield from walk(v)
    elif isinstance(x,list):
        for v in x:
            yield from walk(v)
def schema_paths(value, limit=120):
    """Report field names and JSON types only; never publish source values."""
    paths = {}
    def visit(obj, path="$", depth=0):
        if depth > 12 or len(paths) >= limit:
            return
        kind = ("null" if obj is None else "boolean" if isinstance(obj, bool)
                else "object" if isinstance(obj, dict) else "array" if isinstance(obj, list)
                else "number" if isinstance(obj, (int, float)) else "string")
        paths.setdefault(path, set()).add(kind)
        if isinstance(obj, dict):
            for key, child in obj.items():
                key = str(key)
                safe = key if len(key) <= 80 and key.replace("_","").replace("-","").replace(":","").replace(".","").isalnum() and not key.isdigit() else "[field]"
                visit(child, path + "." + safe, depth + 1)
        elif isinstance(obj, list):
            for child in obj[:5]:
                visit(child, path + "[]", depth + 1)
    visit(value)
    return [{"path": p, "types": sorted(t)} for p, t in sorted(paths.items())]
def check():
    out={"source":"АПИ България / DATEX II / Accident","checked_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"schema_version":3,"status":"unavailable","records":None,"speed_limits":None,"hazards_5km":None}
    try:
        req=urllib.request.Request(URL,headers={"Accept":"application/json","User-Agent":"DRIVER2040-diagnostic/1.0"})
        with urllib.request.urlopen(req,timeout=25) as r:
            out["http"]=r.status
            raw=r.read(25_000_001)
        if len(raw)>25_000_000: raise ValueError("response too large")
        data=json.loads(raw)
        if not isinstance(data,(dict,list)): raise ValueError("unexpected JSON")
        records=[]
        recognized=False
        for k,v in walk(data):
            if k.split(":")[-1].lower()=="situationrecord":
                recognized=True
                records.extend(v if isinstance(v,list) else [v] if isinstance(v,dict) else [])
        out["status"]="json_received"
        out["response_schema"]=schema_paths(data)
        out["record_schema"]=schema_paths([x for x in records[:5] if isinstance(x,dict)]) if records else []
        publication=data.get("sitSituationPublication") if isinstance(data,dict) else None
        situations=publication.get("situation") if isinstance(publication,dict) else None
        if isinstance(situations,list):
            out["situation_count"]=len(situations)
        if isinstance(situations,list) and not situations:
            out["records"]=0
            out["message"]="АПИ отговаря. Получен е празен списък със ситуации (0 записа в Accident). Това не потвърждава безопасен маршрут."
        elif recognized and all(isinstance(x,dict) for x in records):
            out["records"]=len(records)
            out["message"]="Получен JSON от АПИ. Разпознати записи; позициите и маршрутът не са проверени."
        else:
            out["message"]="Получен JSON от АПИ. Структурата на записите не е потвърдена."
        # Accident is not a verified source of statutory speed limits.
        # Route-relative hazards remain unknown until matched to a real route."
    except Exception as e:
        out["http"]=getattr(e,"code",out.get("http"))
        out["error"]=type(e).__name__
        out["message"]="Няма реални данни от АПИ."
    return out
if __name__=="__main__":
    result=check()
    print(json.dumps(result,ensure_ascii=False,indent=2))
    sys.exit(0 if result["status"]=="json_received" else 1)
