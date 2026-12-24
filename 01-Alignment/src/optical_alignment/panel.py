"""Entry point for the custom LabVIEW System Exec node."""
import json
import sys
from .native import run


def main(model, seed, noise, scan):
    path = run(seed=int(seed), scan=scan == "1", noise=float(noise), model=model, panel=True)
    result = json.loads((path / "result.json").read_text(encoding="utf-8"))
    x, y, z = result["final_um"]
    print(f"{model.upper()}  |  {'PASS' if result['success'] else 'FAIL'}  |  {result['positions']} positions  |  {result['readings']} readings  |  {result['seconds']:.2f} s")
    print(f"X {x:+.4f} um      Y {y:+.4f} um      Z {z:+.4f} um")
    print(f"Power {result['final_dbm']:.5f} dBm    Efficiency {100 * result['final_'+model]:.4f}%    Ideal loss {result['ideal_loss_db']:.6f} dB")
    print(f"outputs/{path.parent.name}/{path.name}/result.json")
    return 0 if result["success"] else 2


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
