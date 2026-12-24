from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .algorithms import ALGORITHMS, run_search
from .experiment import run_benchmark, summarize
from .model import AlignmentConfig, create_scenario
from .report import write_csv, write_html, write_json


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="光纤自动耦合与光功率闭环控制系统")
    sub = parser.add_subparsers(dest="command", required=False)
    experiment = sub.add_parser("experiment", help="运行算法对比实验")
    experiment.add_argument("--trials", type=int, default=1000)
    experiment.add_argument("--seed", type=int, default=20261224)
    experiment.add_argument("--output", type=Path, default=Path("outputs"))
    experiment.add_argument("--max-measurements", type=int, default=3200)
    demo = sub.add_parser("demo", help="运行单组演示实验")
    demo.add_argument("--algorithm", choices=sorted(ALGORITHMS), default="coarse_fine")
    demo.add_argument("--seed", type=int, default=20261224)
    demo.add_argument("--output", type=Path, default=Path("outputs"))
    sub.add_parser("gui", help="打开 PySide6 可视化界面")
    return parser


def run_experiment(args: argparse.Namespace) -> int:
    if args.trials < 1:
        raise ValueError("--trials 必须大于等于 1")
    config = AlignmentConfig(max_measurements=args.max_measurements)
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    results = run_benchmark(config, args.trials, args.seed, vary=True)
    elapsed = time.perf_counter() - start
    metadata = {"trials": args.trials, "seed": args.seed, "elapsed_seconds": elapsed, "success_loss_db": config.success_loss_db, "algorithms": list(ALGORITHMS)}
    write_csv(output / "benchmark_results.csv", results)
    write_json(output / "benchmark_results.json", results, metadata)
    write_html(output / "benchmark_report.html", results, metadata)
    print(json.dumps({"metadata": metadata, "summary": summarize(results)}, ensure_ascii=False, indent=2))
    print(f"报告已写入：{output.resolve()}")
    return 0


def run_demo(args: argparse.Namespace) -> int:
    config = AlignmentConfig()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    scenario = create_scenario(config, 0, args.seed)
    result = run_search(config, args.algorithm, scenario)
    write_json(output / "demo_result.json", [result], {"trials": 1, "seed": args.seed})
    print(json.dumps({"algorithm": result.algorithm, "success": result.success, "loss_db": result.loss_db, "samples": result.samples, "final_position": result.final_position, "optimum_position_for_evaluation": result.optimum_position}, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        args = parser.parse_args(["experiment"])
    command = args.command or "experiment"
    if command == "experiment":
        return run_experiment(args)
    if command == "demo":
        return run_demo(args)
    if command == "gui":
        from .gui import launch_gui
        launch_gui()
        return 0
    parser.error(f"未知命令：{command}")
    return 2

