from pathlib import Path
from engine import ingest
import sys

s = ingest(
    sys.argv[1] if len(sys.argv) > 1 else "cosmos.zip",
    lambda n, f: print(n, f, flush=True) if n % 50 == 0 else None,
)
print(s.audit[["total", "valid", "excluded"]].sum())
print(s.audit[s.audit.issues != ""].head().to_string(index=False))
print(
    s.df.groupby(["phase", "module", "target", "mode", "tilt"])
    .agg(
        {
            "pin": ["size", "min", "max"],
            "date": ["min", "max"],
            "gain": ["min", "max"],
            "flat": "max",
        }
    )
    .to_string()
)
print(s.df.groupby(["phase", "module", "site"]).size())
s.save("study.npz")

