"""Six independent launches through the actual LabVIEW controller. Requires a free VI."""
import csv
import json
import subprocess
from optical_alignment.native import ROOT

def main():
    output=ROOT/"outputs"/"panel_trials.csv"
    with output.open("w", newline="", encoding="utf-8-sig") as f:
        writer=csv.writer(f)
        writer.writerow(["seed","noise_db","result","loss_db","positions","seconds","passed"])
        for index in range(6):
            seed=73001+index
            noise=[.015,.035,.050][index%3]
            process=subprocess.run([str(ROOT/"labview"/"Control.exe"),"--run","POP",str(seed),str(noise),"0"],
                                   cwd=ROOT,capture_output=True,timeout=180)
            if process.returncode not in (0,2):
                raise RuntimeError((process.stdout,process.stderr))
            report=next(line for line in process.stdout.decode("ascii").splitlines() if line.startswith("outputs/pop/"))
            data=json.loads((ROOT/report).read_text(encoding="utf-8"))
            assert data["seed"]==seed and data["panel"] and data["noise_db"]==noise
            assert "FiberPeakStep.vi" in data["labview"] and data["positions"]==113
            assert data["success"]==(process.returncode==0)
            row=[seed,noise,report,data["loss_db"],data["positions"],data["seconds"],data["success"]]
            writer.writerow(row)
            print(row,flush=True)
            f.flush()

if __name__=="__main__":
    main()
