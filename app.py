from flask import Flask, jsonify, request
import json
from pathlib import Path

app = Flask(__name__)
DATA = Path(__file__).with_name("ucus_log.json")

def load():
    if not DATA.exists(): return []
    d = json.loads(DATA.read_text(encoding="utf-8"))
    return d if isinstance(d, list) else d.get("snapshots", []) if isinstance(d, dict) else []

def team_ids(snaps):
    ids=set()
    for s in snaps:
        for r in (s.get("konumBilgileri") or []):
            try: ids.add(int(r.get("takim_numarasi")))
            except: pass
    return sorted(ids)

def track(snaps, tid):
    pts=[]; valid=0
    for i,s in enumerate(snaps):
        rec = next((r for r in (s.get("konumBilgileri") or []) if str(r.get("takim_numarasi"))==str(tid)), None)
        if not rec: continue
        f=lambda k: (None if rec.get(k) is None else float(rec.get(k)))
        g=lambda k: (None if rec.get(k) is None else int(rec.get(k)))
        p={"snapshot":i,"zaman_farki":g("zaman_farki"),"lat":f("iha_enlem"),"lon":f("iha_boylam"),
           "alt":f("iha_irtifa"),"hiz":f("iha_hizi")}
        pts.append(p); valid += int(all(p[k] is not None for k in ("lat","lon","alt")))
    return pts, len(snaps), valid

@app.get("/api/flights")
def flights():
    ids = team_ids(load())
    return jsonify(ok=True, flight_ids=[str(x) for x in ids], count=len(ids))

@app.post("/api/flight")
def flight():
    fid = str((request.get_json(silent=True) or {}).get("flight_id","")).strip()
    if not fid: return jsonify(ok=False, error="flight_id_required"), 400
    try: tid=int(fid)
    except: return jsonify(ok=False, error="flight_id_must_be_int"), 400
    snaps=load(); ids=set(team_ids(snaps))
    if tid not in ids: return jsonify(ok=False, error="not_found", flight_id=fid), 404
    pts, n, valid = track(snaps, tid)
    v = [p for p in pts if all(p[k] is not None for k in ("lat","lon","alt"))]
    first = {"lat":v[0]["lat"],"lon":v[0]["lon"],"alt":v[0]["alt"]} if v else None
    last  = {"lat":v[-1]["lat"],"lon":v[-1]["lon"],"alt":v[-1]["alt"]} if v else None
    return jsonify(ok=True, flight_id=str(tid), count=len(pts), valid=valid, snapshots=n, first=first, last=last, points=pts)

if __name__=="__main__":
    app.run("127.0.0.1", 5000, debug=True)
