#!/usr/bin/env python3
"""DRIVER 2040: private TomTom reverse-geocode adapter.
Run behind an authenticated HTTPS reverse proxy. Never expose this loopback service
directly to the internet. TOMTOM_API_KEY must be configured on the server only.
"""
import os, json, math, re, urllib.request, urllib.parse, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, timezone

def result(status, http=None, road=None, speed=None, detail=None):
    return {"source":"TomTom","status":status,"upstream_http":http,"road_candidate":road,
            "posted_limit_candidate":speed,"detail":detail,
            "route_verified":False,"upcoming_limit":None,"hazards_5km":None,
            "checked_at":datetime.now(timezone.utc).isoformat()}

def parse_response(data):
    addresses=data.get("addresses")
    if not isinstance(addresses,list) or len(addresses)!=1:
        return result("unavailable",200,detail="NO_UNAMBIGUOUS_RESULT")
    item=addresses[0]
    if not isinstance(item,dict) or not isinstance(item.get("address"),dict):
        return result("unavailable",200,detail="NO_ADDRESS")
    a=item["address"]
    if item.get("matchType") not in ("AddressPoint","HouseNumberRange","Street"):
        return result("unavailable",200,detail="NO_STREET_MATCH")
    road=a.get("streetName") or a.get("street")
    if not isinstance(road,str) or not road.strip():
        return result("unavailable",200,detail="NO_STREET_NAME")
    raw=a.get("speedLimit")
    m=re.fullmatch(r"(\d{1,3}\.\d{2})(KPH|MPH)",raw) if isinstance(raw,str) else None
    speed={"value":float(m[1]),"unit":m[2]} if m and float(m[1])>0 else None
    return result("candidate_only",200,road,speed,"REVERSE_GEOCODE_NOT_ROUTE_MATCH")

def lookup(body):
    try:
        lat,lon,acc=(body[k] for k in ("lat","lon","accuracy"))
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (lat,lon,acc)):
            raise ValueError()
        if not (-90<=lat<=90 and -180<=lon<=180 and 0<acc<=25):
            return result("unavailable",detail="GPS_ACCURACY_OR_COORDINATES")
        heading=body.get("heading")
        params={"returnSpeedLimit":"true","returnMatchType":"true","radius":str(max(10,min(30,math.ceil(acc))))}
        if isinstance(heading,(int,float)) and not isinstance(heading,bool) and math.isfinite(heading) and 0<=heading<360:
            params["heading"]=str(round(heading,1))
    except (KeyError,TypeError,ValueError):
        return result("unavailable",detail="INVALID_INPUT")
    key=os.environ.get("TOMTOM_API_KEY","").strip()
    if not key:
        return result("unavailable",detail="TOMTOM_API_KEY_NOT_CONFIGURED")
    params["key"]=key
    url="https://api.tomtom.com/search/2/reverseGeocode/{:.6f},{:.6f}.json?".format(lat,lon)+urllib.parse.urlencode(params)
    try:
        req=urllib.request.Request(url,headers={"Accept":"application/json"})
        with urllib.request.urlopen(req,timeout=8) as response:
            raw=response.read(1000001)
            if len(raw)>1000000:
                return result("unavailable",response.status,detail="RESPONSE_TOO_LARGE")
            data=json.loads(raw)
        if not isinstance(data,dict):
            return result("unavailable",200,detail="UNEXPECTED_SCHEMA")
        return parse_response(data)
    except urllib.error.HTTPError as e:
        return result("unavailable",e.code,detail="TOMTOM_HTTP_"+str(e.code))
    except (OSError,ValueError,TypeError):
        return result("unavailable",detail="UPSTREAM_NETWORK_OR_JSON_ERROR")

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def reply(self,status,data):
        payload=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        if self.path!="/health":
            self.reply(404,{"error":"NOT_FOUND"})
            return
        self.reply(200,{"service":"driver2040-road","key_configured":bool(os.environ.get("TOMTOM_API_KEY","").strip()),"upstream_verified":False})
    def do_POST(self):
        if self.path!="/road":
            self.reply(404,{"error":"NOT_FOUND"})
            return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=1024 or self.headers.get_content_type()!="application/json":
                raise ValueError()
            body=json.loads(self.rfile.read(n))
            if not isinstance(body,dict):
                raise ValueError()
        except (ValueError,TypeError):
            self.reply(400,result("unavailable",detail="INVALID_INPUT"))
            return
        self.reply(200,lookup(body))

if __name__=="__main__":
    HTTPServer(("127.0.0.1",8765),Handler).serve_forever()
