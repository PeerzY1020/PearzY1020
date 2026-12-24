from __future__ import annotations

from dataclasses import asdict, replace
from statistics import mean, quantiles
from typing import Iterable

from .algorithms import ALGORITHMS, run_search
from .model import AlignmentConfig, TrialResult, create_scenario


def run_algorithm(config: AlignmentConfig, algorithm_key: str, scenario) -> TrialResult:
    return run_search(config, algorithm_key, scenario)


def run_benchmark(config: AlignmentConfig, trials: int = 1000, seed: int = 20261224, algorithms: Iterable[str] | None = None, vary=False) -> list[TrialResult]:
    selected = list(algorithms or ALGORITHMS.keys())
    results: list[TrialResult] = []
    for trial_id in range(trials):
        scenario = create_scenario(config, trial_id, seed + trial_id * 104729)
        active = replace(config, noise_db=(0.015,0.035,0.050)[trial_id%3],
                         backlash_mm=(0.004,0.012,0.018)[(trial_id//3)%3]) if vary else config
        for key in selected:
            row = run_algorithm(active, key, scenario)
            if trial_id>0:
                row.trajectory = []
            results.append(row)
    return results


def summarize(results: list[TrialResult]) -> list[dict]:
    grouped: dict[str, list[TrialResult]] = {}
    for result in results:
        grouped.setdefault(result.algorithm, []).append(result)
    summary = []
    for algorithm, rows in grouped.items():
        times = [r.time_ms for r in rows]
        losses = [r.loss_db for r in rows]
        samples = [r.samples for r in rows]
        summary.append({
            "algorithm": algorithm,
            "trials": len(rows),
            "success_rate": sum(r.success for r in rows) / len(rows),
            "average_samples": mean(samples),
            "p95_samples": quantiles(samples, n=20)[18] if len(samples) >= 2 else samples[0],
            "average_loss_db": mean(losses),
            "p95_loss_db": quantiles(losses, n=20)[18] if len(losses) >= 2 else losses[0],
            "average_time_ms": mean(times),
            "average_invalid_measurements": mean(r.invalid_measurements for r in rows),
            "limit_events": sum(r.limit_events for r in rows),
        })
    return summary


def result_to_dict(result: TrialResult) -> dict:
    data = asdict(result)
    data["trajectory"] = [list(p) for p in result.trajectory]
    return data

