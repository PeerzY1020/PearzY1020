"""Compare POP sampling on-axis and at independent offsets in micrometres."""
import json
import math
from optical_alignment.native import ROOT,worker


def check():
    dest=ROOT / "outputs" / "pop_check"
    offsets=[(0,0,0),(5,0,0),(-5,0,0),(0,5,0),(0,-5,0),(0,0,100),(0,0,-100),(6,-3,80)]
    rows=[]
    for n in (128,256,512):
        folder=dest/str(n)
        folder.mkdir(parents=True,exist_ok=True)
        with worker("zemax/Pop.exe",folder/"Asphere.zmx",n) as (pop,version):
            assert version.endswith(f"POP {n}")
            eta=[float(pop(" ".join(str(x/1000) for x in point))) for point in offsets]
        print(n,eta,flush=True)
        assert .8 < eta[0] <= 1 and all(0 < e < eta[0] for e in eta[1:])
        assert max(eta[1:5])-min(eta[1:5])<.001
        rows.append(eta)
    delta=[max(abs(10*math.log10(a/b)) for a,b in zip(row,rows[-1])) for row in rows[:-1]]
    (dest/"check.json").write_text(json.dumps(dict(offsets_um=offsets,eta=dict(zip([128,256,512],rows)),max_abs_db_vs_512=delta),indent=2),encoding="utf-8")
    print("max delta dB vs 512",delta)
    assert max(delta)<.02


if __name__=="__main__":
    check()
