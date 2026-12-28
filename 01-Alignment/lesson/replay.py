"""Generate the lesson from a verified local baseline. No instrument I/O."""
import csv, hashlib, json, math, platform, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "runs" / "baseline-01"
sys.path.insert(0, str(BASE))
import alignment as model

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()

expected = {
    "alignment.py": "4B2D3C0D7C6E450799ECE10CB73C5644BD0BFAD1EFF3F2F63D8A35F9630422A2",
    "results.csv": "1977BE8EFA0E14C52A54BA6056BD0294B08794C9A3A0B8B304AD0793EB0A9BC4"
}
for file, sha in expected.items():
    if digest(BASE / file) != sha:
        raise ValueError(f"Baseline changed: {file}")
with (BASE / "results.csv").open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
ref = {(int(r["case"]), r["method"]): r for r in rows}
assert len(rows) == 4000 and set(ref) == {(i,m) for i in range(1000) for m in model.METHODS}

def capture(i, method, sigma=.002):
    b = model.Bench(model.case(i), 903000+i, noise=sigma)
    points = []
    def read(cmd):
        val = b.read(cmd)
        points.append([*cmd,*b.pos,val,b.ms])
        return val
    try:
        model.search(read, method)
    except RuntimeError as err:
        if str(err) != 'no reliable signal':
            raise
        loss, state = None, 'no_signal'
    else:
        loss = -10*math.log10(model.power(b.pos,b.target))
        state = 'pass' if loss<=model.TOL else 'miss'
    if sigma == .002:
        r = ref[i,method]
        assert [b.count,round(b.ms,3),None if loss is None else round(loss,6),state] == [
            int(r["readings"]),float(r["sim_ms"]),float(r["true_loss_dB"]) if r["true_loss_dB"] else None,r["status"]]
    return dict(target=b.target, points=points, state=state, loss=loss)

data = {str(i):{m:capture(i,m) for m in model.METHODS} for i in (2,0,384)}
data['2']['clean'] = capture(2,'climb',0)
meter = model.Bench(model.case(2),903002)
samples = [meter.read(model.ORIGIN) for _ in range(12)]
print('12 readings:',samples)
meta = dict(python=platform.python_version(),sha256=expected,rows=len(rows),
            seed_target="412000 + case",seed_noise="903000 + case",noise_mW=.002,gap_um=.18,
            waist_um=model.W,wavelength_um=model.WAVELENGTH,loss_limit_dB=model.TOL,
            verified_traces=12,origin_true_mW=model.power(model.ORIGIN,model.case(2)))
(BASE / 'verification.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
page = (ROOT/'lesson.tpl').read_text(encoding="utf8")
(ROOT/'第一课-自动耦合.html').write_text(page.replace('__TRACES__',json.dumps(data,separators=(',',':'))).replace('__SAMPLES__',json.dumps(samples)),encoding='utf8')
print("Verified 12 traces; added noise-free control for case 2.")
