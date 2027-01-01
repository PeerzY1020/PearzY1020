from __future__ import annotations

from dataclasses import dataclass
from math import cos, pi, sin
from typing import Callable

from .model import AlignmentConfig, MotionStage, TrialResult, TrialScenario, VirtualPowerMeter, create_trial


@dataclass
class SearchContext:
    config: AlignmentConfig
    algorithm: str
    stage: MotionStage
    measure: Callable
    trial_id: int
    samples: int = 0
    invalid_measurements: int = 0
    best_power: float = float("-inf")
    best_position: tuple[float, float, float] | None = None
    trajectory: list[tuple[float, float, float, float]] = None

    def __post_init__(self) -> None:
        self.trajectory = []

    fault: str = ""
    consecutive_invalid: int = 0

    def move_and_measure(self, target: tuple[float, float, float], retries: int = 2) -> float | None:
        if self.fault or self.samples >= self.config.max_measurements - 1:
            return None
        self.stage.move_absolute(target)
        for _ in range(retries + 1):
            if self.fault or self.samples >= self.config.max_measurements - 1:
                return None
            measurement = self.measure(self.stage.position)
            self.samples += 1
            if measurement.valid:
                self.consecutive_invalid = 0
                power = float(measurement.power_dbm)
                self.trajectory.append((*self.stage.position, power))
                if power > self.best_power:
                    self.best_power = power
                    self.best_position = self.stage.commanded_position
                return power
            self.invalid_measurements += 1
            self.consecutive_invalid += 1
            if self.consecutive_invalid >= 9:
                self.fault = "signal_dropout"
                break
            if measurement.reason in ("no_light","timeout"):
                self.fault = measurement.reason
                break
        return None

def _linspace(low: float, high: float, count: int) -> list[float]:
    if count <= 1:
        return [(low + high) / 2.0]
    step = (high - low) / (count - 1)
    return [low + i * step for i in range(count)]


def _grid_scan(ctx: SearchContext) -> None:
    # 密集全行程参考网格，覆盖完整 XYZ 行程，精度目标与局部算法一致。
    config = ctx.config
    values = (_linspace(*config.x_limit, 17), _linspace(*config.y_limit, 17), _linspace(*config.z_limit, 9))
    for x in values[0]:
        for y in values[1]:
            for z in values[2]:
                ctx.move_and_measure((x, y, z))
                if ctx.samples >= config.max_measurements:
                    break
            if ctx.samples >= config.max_measurements:
                break
        if ctx.samples >= config.max_measurements:
            break


def _spiral_scan(ctx: SearchContext) -> None:
    # 分层螺旋逐步覆盖 XY 全行程，避免从随机起点出发时整条轨迹被限位截断。
    config = ctx.config
    x_mid = sum(config.x_limit) / 2.0
    y_mid = sum(config.y_limit) / 2.0
    x_radius = (config.x_limit[1] - config.x_limit[0]) / 2.0
    y_radius = (config.y_limit[1] - config.y_limit[0]) / 2.0
    z_layers = _linspace(*config.z_limit, 7)
    for layer_index, z in enumerate(z_layers):
        ctx.move_and_measure((x_mid, y_mid, z))
        for point in range(1, 97):
            fraction = point / 96.0
            angle = point * (2.0 * pi / 12.0) + layer_index * 0.31
            target = (x_mid + x_radius * fraction * cos(angle), y_mid + y_radius * fraction * sin(angle), z)
            ctx.move_and_measure(target)
            if ctx.samples >= config.max_measurements:
                break
        if ctx.samples >= config.max_measurements:
            break
    if ctx.best_position is not None and ctx.samples < config.max_measurements:
        center = ctx.best_position
        for x in _linspace(max(config.x_limit[0], center[0] - 0.22), min(config.x_limit[1], center[0] + 0.22), 5):
            for y in _linspace(max(config.y_limit[0], center[1] - 0.22), min(config.y_limit[1], center[1] + 0.22), 5):
                for z in _linspace(max(config.z_limit[0], center[2] - 0.30), min(config.z_limit[1], center[2] + 0.30), 5):
                    ctx.move_and_measure((x, y, z))


def _hill_climb(ctx: SearchContext) -> None:
    config = ctx.config
    current = ctx.stage.commanded_position
    current_power = ctx.move_and_measure(current)
    if current_power is None:
        current_power = -80.0
    # 低信号无法提供可靠局部梯度时，先做稀疏全行程信号捕获，再执行局部爬山。
    if current_power < -12.0:
        for x in _linspace(*config.x_limit, 4):
            for y in _linspace(*config.y_limit, 4):
                for z in _linspace(*config.z_limit, 4):
                    ctx.move_and_measure((x, y, z))
        if ctx.best_position is not None:
            current = ctx.best_position
            current_power = ctx.best_power
    step = [v*config.step_scale for v in (0.36, 0.36, 0.30)]
    min_step = [0.018, 0.018, 0.025]
    directions = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    rounds_without_gain = 0
    while not ctx.fault and any(s > m for s, m in zip(step, min_step)) and ctx.samples < config.max_measurements-1:
        improved = False
        for direction in directions:
            candidate = tuple(current[i] + direction[i] * step[i] for i in range(3))
            measured = ctx.move_and_measure(candidate)
            if measured is not None and measured > current_power:
                current = ctx.stage.commanded_position
                current_power = measured
                improved = True
                break
        if not improved:
            rounds_without_gain += 1
            step = [max(min_step[i], step[i] * 0.5) for i in range(3)]
        else:
            rounds_without_gain = 0
        if rounds_without_gain >= 3 and current_power < -35.0:
            # 低信号时做一次中心附近恢复，避免起始位置在边界或掉光状态下早停。
            ctx.move_and_measure((0.0, 0.0, 0.0))
            current = ctx.stage.commanded_position
            current_power = ctx.best_power


def _coarse_fine(ctx: SearchContext) -> None:
    config = ctx.config
    coarse = (_linspace(*config.x_limit, 5), _linspace(*config.y_limit, 5), _linspace(*config.z_limit, 5))
    for x in coarse[0]:
        for y in coarse[1]:
            for z in coarse[2]:
                ctx.move_and_measure((x, y, z))
                if ctx.samples >= config.max_measurements:
                    break
            if ctx.samples >= config.max_measurements:
                break
        if ctx.samples >= config.max_measurements:
            break
    if ctx.best_position is not None and ctx.samples < config.max_measurements:
        center = ctx.best_position
        spans = (0.30, 0.30, 0.45)
        for level, scale in enumerate((1.0, 0.45, 0.18)):
            counts = 5 if level < 2 else 3
            axes = tuple(
                _linspace(max(lim[0], center[i] - spans[i] * scale), min(lim[1], center[i] + spans[i] * scale), counts)
                for i, lim in enumerate((config.x_limit, config.y_limit, config.z_limit))
            )
            for x in axes[0]:
                for y in axes[1]:
                    for z in axes[2]:
                        ctx.move_and_measure((x, y, z))
                        if ctx.samples >= config.max_measurements:
                            break
                    if ctx.samples >= config.max_measurements:
                        break
                if ctx.samples >= config.max_measurements:
                    break
            if ctx.best_position is not None:
                center = ctx.best_position
ALGORITHMS: dict[str, Callable[[SearchContext], None]] = {
    "grid": _grid_scan,
    "spiral": _spiral_scan,
    "hill": _hill_climb,
    "coarse_fine": _coarse_fine,
}


def run_search(config: AlignmentConfig, algorithm_key: str, scenario: TrialScenario) -> TrialResult:
    """创建被测设备并运行搜索。算法函数只接收 SearchContext。"""
    if config.max_measurements < 2 or config.step_scale <= 0 or config.sample_time_ms <= 0:
        raise ValueError("采样预算至少为 2，步长和采样周期必须为正")
    plant, stage, meter = create_trial(config, scenario, algorithm_key)
    def sample(position):
        return meter.read(position)
    context = SearchContext(config, algorithm_key, stage, sample, scenario.trial_id)
    context.algorithm = {
        "grid": "全局网格扫描",
        "spiral": "螺旋扫描",
        "hill": "爬山算法",
        "coarse_fine": "粗精两级搜索",
    }[algorithm_key]
    ALGORITHMS[algorithm_key](context)
    # One final return. Evaluate the actual position only after the decision.
    reason = context.fault
    if context.samples >= config.max_measurements-1 and not reason:
        reason = "measurement_limit"
    final = None
    if context.best_position is not None:
        stage.move_absolute(context.best_position)
        for _ in range(min(3, config.max_measurements-context.samples)):
            m = sample(stage.position)
            context.samples += 1
            if m.valid:
                final = m.power_dbm
                context.trajectory.append((*stage.position, final))
                break
            context.invalid_measurements += 1
        if final is None:
            reason = reason or "signal_dropout"
        elif abs(final-context.best_power)>0.5:
            reason = reason or "signal_drift"
    else:
        reason = reason or "signal_dropout"
    ideal = plant.ideal_power_dbm(stage.position)
    loss = config.peak_power_dbm - ideal
    if loss > config.success_loss_db and not reason:
        reason = "convergence_loss_exceeded"
    return TrialResult(context.algorithm, scenario.trial_id, not reason, final, ideal,
                       config.peak_power_dbm, loss, context.samples,
                       stage.movement_ms+context.samples*config.sample_time_ms,
                       stage.limit_events, context.invalid_measurements, stage.position,
                       scenario.optimum, context.trajectory, reason,
                       max((r[3] for r in context.trajectory),default=None),
                       config.noise_db,config.backlash_mm,scenario.initial_command)
