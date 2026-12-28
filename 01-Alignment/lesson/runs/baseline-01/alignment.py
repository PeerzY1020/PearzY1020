"""Offline single-mode fiber alignment experiment. Python 3.12, no dependencies."""
import csv, json, math, random, statistics, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W, WAVELENGTH = 4.6, 1.31  # um, waist radius and free-space wavelength
ZR = math.pi * W**2 / WAVELENGTH
LIMIT = (12, 12, 60)
ORIGIN = (0., 0., 0.)
TOL = 0.2

def power(pos, target):
    x, y, z = [a-b for a,b in zip(pos,target)]
    q = 1+(z/(2*ZR))**2
    return math.exp(-(x*x+y*y)/(W**2*q))/q  # mW, 1 mW at optimum

def shift(p, axis, delta):
    v = list(p)
    v[axis] = min(LIMIT[axis], max(-LIMIT[axis], v[axis]+delta))
    return tuple(v)

class Bench:
    def __init__(self, target, seed, noise=.002, gap=.18, fault='', trace=False):
        self.target, self.rng, self.noise, self.gap = target, random.Random(seed), noise, gap
        self.pos = self.cmd = ORIGIN
        self.count = self.ms = 0
        self.log, self.trace, self.fault = [], trace, fault

    def read(self, cmd):
        if not all(abs(v)<=m for v,m in zip(cmd,LIMIT)):
            raise ValueError('travel limit')
        if self.fault=='timeout' and self.count==2:
            raise TimeoutError('meter timeout')
        # Axis play operator: during reversal, the slider holds until slack is taken up.
        actual=[]
        for i,v in enumerate(cmd):
            h = self.gap*(4 if i==2 else 1)/2
            actual.append(max(v-h,min(self.pos[i],v+h)))
        self.ms += 6+max(abs(a-b) for a,b in zip(self.cmd,cmd))*2
        self.cmd,self.pos = cmd,tuple(actual)
        self.count += 1
        raw = 0 if self.fault=='dark' else power(self.pos,self.target)
        measured = max(1e-6, raw + self.rng.gauss(0,self.noise))
        if self.trace:
            self.log.append([*cmd,round(10*math.log10(measured),4)])
        return measured

def search(read, method):
    # This layer only receives a meter callable. No access to the target or the evaluator.
    value, best = -1, ORIGIN
    def probe(p):
        nonlocal best, value
        r = read(p)
        if r>value:
            best,value = p,r
        return r
    probe(ORIGIN)
    if method=='grid':
        for z in (-40,-20,0,20,40):
            for i,y in enumerate(range(-12,13,2)):
                for x in range(-12,13,2):
                    probe((x if i%2==0 else -x,y,z))
    elif method=='spiral':
        for n in range(1,161):
            t = math.sqrt(n)*2.1
            r = 1.23*math.sqrt(n)
            x,y=r*math.cos(t),r*math.sin(t)
            if abs(x)<=12 and abs(y)<=12 and probe((x,y,0))>.55:
                break
    elif method=='hybrid':
        for j,y in enumerate(range(-10,11,5)):
            for x in range(-10,11,5):
                probe((x if j%2==0 else -x,y,0))
    elif method!='climb':
        raise ValueError(method)
    if method!='grid':
        steps=[(2,20),(1,10),(.5,5),(.25,2.5)]
        if method=='climb':
            steps=[(1,10),(.5,5),(.25,2.5)]
        for xy,z in steps:
            for _ in range(14):
                prev=best
                for i,step in enumerate((xy,xy,z)):
                    anchor=best
                    for sign in (-1,1):
                        probe(shift(anchor,i,sign*step))
                if best==prev:
                    break
    if value<.015:
        raise RuntimeError('no reliable signal')
    read(best)
    return best

METHODS={'hybrid':'粗精搜索','spiral':'螺旋捕获＋精调','climb':'局部爬山','grid':'网格扫描'}
def case(n):
    rng=random.Random(412000+n)
    return tuple(rng.uniform(-a,a) for a in (10,10,40))

def run(n,method,trace=False):
    b=Bench(case(n),903000+n,trace=trace)
    try:
        search(b.read,method)
        loss=-10*math.log10(power(b.pos,b.target))
        state='pass' if loss<=TOL else 'miss'
    except RuntimeError:
        loss=None
        state='no_signal'
    return [n,method,b.count,round(b.ms,3),round(loss,6) if loss is not None else None,state],b.log

class Checks(unittest.TestCase):
    def test_formula(self):
        for q,v in [(ORIGIN,1),((W,0,0),math.exp(-1)),((0,0,2*ZR),.5)]:
            self.assertAlmostEqual(power(q,ORIGIN),v)
    def test_repeat(self):
        self.assertEqual(run(8,'hybrid',True),run(8,'hybrid',True))
    def test_slack(self):
        b=Bench(ORIGIN,5,noise=0,gap=.2)
        b.read((1,0,0)); b.read((.9,0,0))
        self.assertAlmostEqual(b.pos[0],.9)
        b.read((.6,0,0))
        self.assertAlmostEqual(b.pos[0],.7)
    def test_limit(self):
        with self.assertRaises(ValueError): Bench(ORIGIN,0).read((13,0,0))
    def test_signal(self):
        with self.assertRaises(RuntimeError): search(Bench(ORIGIN,7,noise=0,fault='dark').read,'hybrid')
    def test_timeout(self):
        with self.assertRaises(TimeoutError): search(Bench(ORIGIN,7,fault='timeout').read,'hybrid')
    def test_clean(self):
        b=Bench((7,-3,23),8,noise=0,gap=0)
        search(b.read,'hybrid')
        self.assertLess(-10*math.log10(power(b.pos,b.target)),.02)

def main():
    if not unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks)).wasSuccessful():
        sys.exit(1)
    N=1000
    results,summary,examples=[],[],[]
    for m,label in METHODS.items():
        rows=[run(n,m)[0] for n in range(N)]
        results.extend(rows)
        summary.append([label,sum(a[-1]=='pass' for a in rows),round(statistics.mean(a[2] for a in rows),1),round(statistics.mean(a[3] for a in rows),1),sum(a[-1]=='no_signal' for a in rows)])
    for n in [0,1,2,3,4,5,6,7,8,9]:
        examples.append([case(n),[run(n,m,True) for m in METHODS]])
    with (ROOT/'results.csv').open('w',newline='',encoding='utf-8-sig') as f:
        out=csv.writer(f)
        out.writerow(['case','method','readings','sim_ms','true_loss_dB','status'])
        out.writerows(results)
    print(summary)
    if (ROOT/'view.tpl').exists():
        data=json.dumps([summary,examples,W,ZR],ensure_ascii=False)
        (ROOT/'01-耦合实验.html').write_text((ROOT/'view.tpl').read_text(encoding='utf-8').replace('EXPERIMENT_DATA',data),encoding='utf-8')

if __name__=='__main__':
    main()
