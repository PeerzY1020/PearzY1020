"""Line protocol to the two installed engineering applications. All positions in µm here."""
import csv
import json
import math
import random
import subprocess
import threading
import time
from contextlib import ExitStack, contextmanager
from datetime import datetime
from itertools import product
from pathlib import Path
from queue import Empty, Queue

ROOT = Path(__file__).resolve().parents[2]
LIMITS = (12, 12, 120)


@contextmanager
def worker(program, *args):
    answers = Queue()
    with subprocess.Popen([str(ROOT / program), *map(str, args)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        def read():
            try:
                for line in proc.stdout:
                    answers.put(line.decode("utf-8", errors="replace").strip())
            finally:
                answers.put(None)

        def exchange(command=None):
            if command is not None:
                proc.stdin.write((command + "\n").encode("ascii"))
                proc.stdin.flush()
            try:
                answer = answers.get(timeout=60 if command is None else 10)
            except Empty:
                raise TimeoutError(f"{program} 响应超时") from None
            if answer is None:
                raise RuntimeError(f"{program} 已退出，请检查安装、授权和错误日志")
            return answer

        thread = threading.Thread(target=read, daemon=True)
        thread.start()
        try:
            yield exchange, exchange()
        finally:
            if proc.poll() is None:
                proc.stdin.close()
                try:
                    proc.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            thread.join(2)


def vector(values):
    return ",".join(map(str, values))


def seek(initial, read, fit, drift_limit=0.2):
    """Only commanded coordinates, returned observations and curve fitting are available."""
    point = initial
    peak = read(point, "initial")
    for p in product(range(-12, 13, 6), range(-12, 13, 6), (-80, 0, 80)):
        power = read(p, "capture")
        if power > peak:
            point, peak = p, power
    if peak < -45:
        raise RuntimeError("未捕获光信号")
    for steps in [(2.0, 2.0, 25.0), (0.65, 0.65, 8.0)]:
        for axis, step in enumerate(steps):
            tag = "XYZ"[axis]
            radius = LIMITS[axis]
            mid = max(-radius + 2*step, min(radius - 2*step, point[axis]))
            def candidate(u):
                return (*point[:axis], mid + step*u, *point[axis+1:])
            samples = []
            best_sample_point, best_sample_power = None, float("-inf")
            for i in range(-2, 3):
                cand = candidate(i)
                val = read(cand, tag)
                samples.append(val)
                if val > best_sample_power:
                    best_sample_point, best_sample_power = cand, val
            u = fit(tag, samples)
            proposal = candidate(u)
            score = read(proposal, "fit_" + tag)
            if score > peak:
                point, peak = proposal, score
            if best_sample_power > peak:
                point, peak = best_sample_point, best_sample_power
    final = read(point, "verify")
    if peak - final > drift_limit:
        raise RuntimeError(f"回位后功率下降超过 {drift_limit:g} dB，疑似漂移")
    return point, final


def run(seed=20261224, notify=lambda *args: None, scan=True, noise=0.02, model="ficl", panel=False):
    if model not in ("pop", "ficl"):
        raise ValueError("未知光学模型")
    if not math.isfinite(noise) or noise < 0:
        raise ValueError("噪声标准差必须为非负有限值")
    dest = ROOT / "outputs" / ("pop" if model=="pop" else "joint") / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest.mkdir(parents=True)
    try:
        return _execute(dest, seed, notify, scan, noise, model, panel)
    except Exception as exc:
        report=dict(seed=seed, model=model, panel=panel, noise_db=noise, scan=scan,
                    status="cancelled" if isinstance(exc, InterruptedError) else "error",
                    error_type=type(exc).__name__, detail=str(exc))
        (dest/"failure.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),encoding="utf8")
        raise


def _execute(dest, seed, notify, scan, noise, model, panel):
    pop = model == "pop"
    notify("path", dest)
    rng = random.Random(seed)
    target, initial = [tuple(rng.uniform(-0.8*v, 0.8*v) for v in LIMITS) for _ in range(2)]
    fits, trace = [], []
    notify("status", "正在连接 OpticStudio 和 LabVIEW")
    with ExitStack() as stack:
        zos, zv = stack.enter_context(worker("zemax/Pop.exe", dest/"Asphere.zmx",128) if pop else worker("zemax/Optics.exe", dest/"FiberRelay.zmx"))
        lv, lvversion = stack.enter_context(worker("labview/Signal.exe"))
        if not (zv.startswith("ZOS-") and lvversion.startswith("LabVIEW-")):
            raise RuntimeError("应用握手失败")
        def efficiency(p):
            return float(zos(" ".join(str((x-y)/1000) for x,y in zip(p, target, strict=True))))
        def fit(axis, y):
            coeff = list(map(float, lv("fit -2,-1,0,1,2 " + vector(y)).split()))
            c,b,a = coeff
            vertex = float(lv("vertex "+vector((a,b)))) if a < -1e-9 else float(y.index(max(y))-2)
            if a < -1e-9 and not math.isclose(vertex, -b/(2*a), abs_tol=1e-10):
                raise RuntimeError("LabVIEW 顶点回读校验失败")
            vertex = max(-2.0, min(2.0, vertex))
            fits.append(dict(axis=axis, dbm=y, coefficients=coeff, vertex_steps=vertex, vertex_vi=a < -1e-9))
            return vertex
        log = stack.enter_context((dest/"trace.csv").open("w", newline="", encoding="utf-8-sig"))
        writer = csv.writer(log)
        writer.writerow(["step","phase","x_um","y_um","z_um",model,"lv_dbm","p1_dbm","p2_dbm","p3_dbm"])
        def read(p, phase):
            if any(abs(x)>lim+1e-9 for x,lim in zip(p,LIMITS,strict=True)):
                raise ValueError("平台超限")
            eta = efficiency(p)
            ideal = 10*math.log10(max(eta,1e-15))
            raw = [ideal + rng.gauss(0,noise) for _ in range(3)]
            signal = float(lv("mean "+vector(raw)))
            if not math.isfinite(signal) or abs(signal - sum(raw)/3)>1e-8:
                raise RuntimeError("VI 均值回读校验失败")
            row = (len(trace)+1,phase,*p,eta,signal,*raw)
            writer.writerow(row)
            log.flush()
            trace.append(row)
            if panel:
                progress = f"{model.upper()}   {phase}   {len(trace):03d}/113    |    XYZ (um)   {p[0]:+.3f}   {p[1]:+.3f}   {p[2]:+.3f}    |    P {signal:.4f} dBm    |    Peak {max(t[6] for t in trace):.4f} dBm    |    {eta*100:.3f}%"
                if lv("display "+progress) == "stop":
                    raise InterruptedError("VI stopped")
            notify("sample",row)
            return signal
        start = time.perf_counter()
        point, final = seek(initial, read, fit, drift_limit=max(0.2, 4 * noise / (3 ** 0.5)))
        elapsed = time.perf_counter()-start
        ref = efficiency(target)
        if ref <= 0.8:
            raise RuntimeError("同轴参考效率异常")
        loss = 10*math.log10(ref/max(trace[-1][5],1e-15))
        ideal_loss = -10*math.log10(max(trace[-1][5],1e-15))
        peak_row = max(trace, key=lambda r:r[6])
        result = dict(ideal_loss_db=ideal_loss, peak_measured_um=peak_row[2:5], peak_step=peak_row[0], seed=seed, zemax=zv, labview=lvversion, noise_db=noise,
                      initial_um=initial, final_um=point, final_dbm=final,
                      peak_measured_dbm=max(r[6] for r in trace), model=model, panel=panel,
                      **{"reference_"+model:ref,"final_"+model:trace[-1][5]}, loss_db=loss, success=ideal_loss<=0.2,
                      positions=len(trace), readings=3*len(trace), seconds=elapsed,
                      fits=fits, reference_um_after_run=target)
        if scan:
            notify("status","搜索结束，正在用 Zemax 扫描最终 Z 平面")
            with (dest/"map.csv").open("w",encoding="utf-8",newline="") as f:
                grid = csv.writer(f)
                grid.writerow(["x_um","y_um","z_um",model])
                for y in range(-12,13):
                    for x in range(-12,13):
                        grid.writerow([x,y,point[2],efficiency((x,y,point[2]))])
                    if panel and lv(f"display {model.upper()}  |  XY map    {25*(y+13)}/625    |    Ideal loss {ideal_loss:.6f} dB") == "stop":
                        raise InterruptedError("VI stopped")
                    notify("map", y+13)
            result["map_points"] = 625
    pending = dest/"result.tmp"
    pending.write_text(json.dumps(result,ensure_ascii=False,indent=2), encoding="utf-8")
    pending.replace(dest/"result.json")
    notify("done",dest)
    return dest


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=20261224)
    parser.add_argument("--no-map", action="store_true")
    parser.add_argument("--model", choices=["pop","ficl"], default="ficl")
    opts = parser.parse_args()
    path = run(opts.seed, lambda k,v: print(v,flush=True) if k!="sample" else None, not opts.no_map, model=opts.model)
    print((path/"result.json").read_text(encoding="utf-8"))



