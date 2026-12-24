"""Reconcile raw records and summary tables, with no dependency on the controller."""
import csv
import json
import math
import statistics
import numpy as np
from pathlib import Path
from collections import defaultdict

out=Path(__file__).resolve().parents[1]/"outputs"
batch=out/"verified_1000"
data=json.loads((batch/"benchmark_results.json").read_text(encoding="utf-8"))
with (batch/"benchmark_results.csv").open(encoding="utf-8-sig") as f:
    csvrows=list(csv.DictReader(f))
assert len(data["results"])==len(csvrows)==4000
groups=defaultdict(list)
pair=defaultdict(set)
for r,row in zip(data['results'],csvrows,strict=True):
    assert r["algorithm"]==row["algorithm"] and r["samples"]==int(row["samples"])
    assert r["loss_db"]==float(row["loss_db"])
    pair[r['trial_id']].add((tuple(r['initial_position']),tuple(r['optimum_position']),r['noise_db'],r['backlash_mm']))
    d=sum(((x-y)/s)**2 for x,y,s in zip(r["final_position"],r["optimum_position"],(.2,.2,.42)))
    loss=min(150,5*d/math.log(10))
    assert abs(loss-r["loss_db"])<1e-9
    assert (loss<=.2 and not r["failure_reason"])==r["success"]
    groups[r["algorithm"]].append(r)
assert len(pair)==1000 and all(len(v)==1 for v in pair.values())
for s in data["summary"]:
    rr=groups[s["algorithm"]]
    assert len({r["trial_id"] for r in rr})==1000
    for k in ("loss_db","samples","time_ms"):
        assert math.isclose(statistics.mean(r[k] for r in rr),s["average_"+k])
    assert sum(r["success"] for r in rr)==round(s["success_rate"]*1000)
    print(s["algorithm"],s["success_rate"],s["average_samples"])
joint=[]
for path in sorted((out/"joint").glob("*/result.json")):
    d=json.loads(path.read_text(encoding="utf-8"))
    assert "LabVIEW-" in d["labview"] and "FICL" in d["zemax"]
    with (path.parent/"trace.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==d["positions"]==113 and d["readings"]==339
    assert rows[-1]["phase"]=="verify" and float(rows[-1]["ficl"])==d["final_ficl"]
    assert tuple(float(rows[-1][axis+"_um"]) for axis in "xyz")==tuple(d["final_um"])
    for row in rows:
        avg=statistics.mean(float(row[k]) for k in ("p1_dbm","p2_dbm","p3_dbm"))
        assert abs(avg-float(row["lv_dbm"]))<1e-9
    assert len(d["fits"])==6
    for f in d["fits"]:
        assert np.allclose(np.polynomial.polynomial.polyfit(np.arange(-2,3),f["dbm"],2),f["coefficients"],atol=1e-10)
    if d.get("map_points"):
        grid=np.loadtxt(path.parent/"map.csv",delimiter=",",skiprows=1)
        assert grid.shape==(625,4) and np.all((grid[:,3]>=0)&(grid[:,3]<=1))
    assert math.isclose(10*math.log10(d["reference_ficl"]/d["final_ficl"]),d["loss_db"])
    assert d["success"]==(d.get("ideal_loss_db",d["loss_db"])<=.2)
    if "ideal_loss_db" in d:
        assert math.isclose(d["ideal_loss_db"], -10*math.log10(d.get("final_pop",d.get("final_ficl"))))
        best=max(rows,key=lambda r:float(r["lv_dbm"]))
        assert [float(best[t+"_um"]) for t in "xyz"]==d["peak_measured_um"]
    joint.append([path.parent.name,d["seed"],*d["final_um"],d["positions"],d["readings"],d["final_ficl"],d["loss_db"],d["success"],d["seconds"],d.get("map_points",0)])
assert joint
with (out/"joint_summary.csv").open("w",encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f)
    w.writerow("run seed x_um y_um z_um positions readings final_ficl loss_db passed search_seconds map_points".split())
    w.writerows(joint)
print("Joint runs",len(joint),"passed",sum(r[-3] for r in joint))
print("Mean search (s)",statistics.mean(r[-2] for r in joint))
pop_runs = []
for path in sorted((out/"pop").glob("*/result.json")):
    d = json.loads(path.read_text(encoding="utf-8"))
    assert "POP 128" in d["zemax"] and "LabVIEW-" in d["labview"]
    with (path.parent/"trace.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==d["positions"]==113 and d["readings"]==339
    for r in rows:
        assert math.isclose(statistics.mean(float(r[k]) for k in ("p1_dbm","p2_dbm","p3_dbm")),float(r["lv_dbm"]),abs_tol=1e-10)
    assert float(rows[-1]["pop"])==d["final_pop"] and rows[-1]["phase"]=="verify"
    assert math.isclose(10*math.log10(d["reference_pop"]/d["final_pop"]),d["loss_db"])
    assert d["success"]==(d.get("ideal_loss_db",d["loss_db"])<=.2)
    if "ideal_loss_db" in d:
        assert math.isclose(d["ideal_loss_db"], -10*math.log10(d.get("final_pop",d.get("final_ficl"))))
        best=max(rows,key=lambda r:float(r["lv_dbm"]))
        assert [float(best[t+"_um"]) for t in "xyz"]==d["peak_measured_um"]
    assert len(d["fits"])==6
    for fit in d["fits"]:
        c,b,a=np.polynomial.polynomial.polyfit(np.arange(-2,3),fit["dbm"],2)
        assert np.allclose([c,b,a],fit["coefficients"],atol=1e-10)
        if fit.get("vertex_vi"):
            assert "FiberPeakStep.vi" in d["labview"] and a < -1e-9
            assert math.isclose(np.clip(-b/(2*a),-2,2),fit["vertex_steps"],abs_tol=1e-9)
    directory=path.parent
    counts=sum(line.startswith("# ") for line in (directory/"headers.txt").read_text(encoding="utf8").splitlines())
    assert counts==114+d.get("map_points",0)
    if d.get("map_points"):
        data=np.loadtxt(directory/"map.csv",delimiter=",",skiprows=1)
        assert data.shape==(625,4) and np.all((data[:,3]>=0)&(data[:,3]<=1))
    assert np.loadtxt(directory/"irradiance.csv",delimiter=",").shape==(128,128)
    pop_runs.append(d)
assert any(r["panel"] and r["success"] and r.get("map_points")==625 and all(f.get("vertex_vi") for f in r["fits"]) for r in pop_runs)
print("POP runs",len(pop_runs),"including verified custom VI run")
check=json.loads((out/"pop_check"/"check.json").read_text(encoding="utf8"))
for n in ("128","256"):
    delta=np.max(np.abs(10*np.log10(np.array(check["eta"][n])/check["eta"]["512"])))
    assert delta < .02
    print("POP vs 512",n,delta)



with (out/"panel_trials.csv").open(encoding="utf-8-sig") as f:
    panel_rows=list(csv.DictReader(f))
assert len(panel_rows)==6 and len({r["seed"] for r in panel_rows})==6
ideal=[]
for r in panel_rows:
    d=json.loads((out.parent/r["result"]).read_text(encoding="utf8"))
    assert d["panel"] and d["seed"]==int(r["seed"]) and d["noise_db"]==float(r["noise_db"])
    assert math.isclose(d["loss_db"],float(r["loss_db"]))
    assert d["positions"]==int(r["positions"]) and d["success"]==(r["passed"]=="True")
    ideal.append(-10*math.log10(d["final_pop"]))
    r["ideal_loss_db"]=ideal[-1]
    r["efficiency"]=d["final_pop"]
    r["peak_dbm"]=d["peak_measured_dbm"]
    r["absolute_pass"]=ideal[-1]<=.2
    r["final_xyz_um"]=d["final_um"]
with (out/"panel_summary.csv").open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.DictWriter(f,fieldnames=list(panel_rows[0]))
    w.writeheader()
    w.writerows(panel_rows)
print("Panel runs",len(ideal),"passed",sum(x<=.2 for x in ideal),"mean/max ideal loss",statistics.mean(ideal),max(ideal),"s",statistics.mean(float(r["seconds"]) for r in panel_rows))
