"""Read only. Reconstruct signed residuals from PhotonLab 01's deterministic target."""
import csv, random, json, hashlib, math
from pathlib import Path
ROOT = Path(__file__).resolve().parent
W, WL = 4.6, 1.31
ZR = math.pi * W**2 / WL

def extract():
    path = ROOT / 'input/upstream/independent.csv'
    plan = json.loads(path.with_name('plan.json').read_text(encoding='utf-8-sig'))
    assert (plan['preselected'], plan['budget'], plan['target_seed_base'], plan['limit_dB']) == ('hybrid',200,412000,.2)
    out = []
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['method'] != 'hybrid' or int(r['cap']) != 200: continue
            i = int(r['case'])
            if r['status'] != 'pass' or i != 20000+len(out): raise ValueError('Unexpected upstream case or failure')
            rng = random.Random(412000+i)
            x,y,z = [float(r[k+'_um'])-rng.uniform(-a,a) for k,a in zip('xyz',(10,10,40))]
            q=1+(z/(2*ZR))**2
            error=abs(10/math.log(10)*(math.log(q)+(x*x+y*y)/W**2/q)-float(r['true_loss_dB']))
            if error>5.1e-9: raise ValueError(f'01 replay mismatch {i}')
            out.append([i,x,y,z,r['true_loss_dB'],error])
    if len(out)!=1000: raise ValueError('Need 1000 upstream cases')
    with (ROOT/'input/residuals.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['case','rx_um','ry_um','rz_um','loss01_db','replay_abs_error_db'])
        w.writerows(out)
    meta = dict(source='input/upstream/independent.csv',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                plan=plan,n=len(out),max_error=max(a[-1] for a in out))
    (ROOT/'input/origin.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print(meta)
if __name__=='__main__': extract()

