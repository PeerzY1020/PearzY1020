from __future__ import annotations

from dataclasses import dataclass, field
from math import exp, isfinite, log10, sqrt
from random import Random
from typing import Optional


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True)
class AlignmentConfig:
    """仿真参数。功率模型是单峰高斯耦合，坐标单位为 mm。"""

    x_limit: tuple[float, float] = (-1.5, 1.5)
    y_limit: tuple[float, float] = (-1.5, 1.5)
    z_limit: tuple[float, float] = (-1.2, 1.2)
    peak_power_dbm: float = 0.0
    sigma_xy_mm: float = 0.20
    sigma_z_mm: float = 0.42
    noise_db: float = 0.035
    drift_db_per_sample: float = 0.0002
    dropout_probability: float = 0.006
    backlash_mm: float = 0.018
    move_time_ms_per_mm: float = 5.0
    sample_time_ms: float = 8.0
    success_loss_db: float = 0.2
    max_measurements: int = 3200
    blackout: bool = False
    timeout_ms: float = 50.0
    step_scale: float = 1.0


@dataclass(frozen=True)
class TrialScenario:
    trial_id: int
    optimum: tuple[float, float, float]
    initial_command: tuple[float, float, float]
    seed: int


@dataclass
class Measurement:
    power_dbm: Optional[float]
    valid: bool
    reason: str = ""
    sample_index: int = 0


@dataclass
class MotionStage:
    config: AlignmentConfig
    command: list[float]
    physical: list[float]
    initial_flank: list[int] = field(default_factory=lambda: [0, 0, 0])
    movement_ms: float = 0.0
    limit_events: int = 0

    @property
    def position(self) -> tuple[float, float, float]:
        return tuple(self.physical)

    @property
    def commanded_position(self) -> tuple[float, float, float]:
        return tuple(self.command)

    def move_absolute(self, target: tuple[float, float, float]) -> tuple[float, float, float]:
        if len(target) != 3 or not all(map(isfinite, target)):
            raise ValueError("需要三个有限的轴坐标")
        gap = self.config.backlash_mm
        if not 0 <= gap < float("inf"):
            raise ValueError("回差必须是有限非负数")
        limits = (self.config.x_limit, self.config.y_limit, self.config.z_limit)
        for axis, value in enumerate(target):
            bounded = clamp(value, *limits[axis])
            if bounded != value:
                self.limit_events += 1
            delta = bounded - self.command[axis]
            direction = 0 if abs(delta) < 1e-12 else (1 if delta > 0 else -1)
            # Start loaded on the first travel flank. The slider stays inside
            # the play interval, including between successive partial reversals.
            if not self.initial_flank[axis] and direction:
                self.initial_flank[axis] = direction
            if self.initial_flank[axis] >= 0:
                low, high = bounded, bounded + gap
            else:
                low, high = bounded - gap, bounded
            actual = clamp(self.physical[axis], low, high)
            self.command[axis] = bounded
            self.physical[axis] = clamp(actual, *limits[axis])
            self.movement_ms += abs(delta) * self.config.move_time_ms_per_mm
        return self.position

    def move_relative(self, delta: tuple[float, float, float]) -> tuple[float, float, float]:
        return self.move_absolute(tuple(x + dx for x, dx in zip(self.command, delta, strict=True)))


@dataclass
class OpticalPlant:
    config: AlignmentConfig
    optimum: tuple[float, float, float]

    def ideal_power_dbm(self, position: tuple[float, float, float]) -> float:
        dx = (position[0] - self.optimum[0]) / self.config.sigma_xy_mm
        dy = (position[1] - self.optimum[1]) / self.config.sigma_xy_mm
        dz = (position[2] - self.optimum[2]) / self.config.sigma_z_mm
        efficiency = exp(-0.5 * (dx * dx + dy * dy + dz * dz))
        return self.config.peak_power_dbm + 10.0 * log10(max(efficiency, 1e-15))


@dataclass
class VirtualPowerMeter:
    config: AlignmentConfig
    plant: OpticalPlant
    rng: Random
    sample_index: int = 0

    def read(self, position: tuple[float, float, float]) -> Measurement:
        self.sample_index += 1
        if self.config.sample_time_ms > self.config.timeout_ms:
            return Measurement(None, False, "timeout", self.sample_index)
        if self.config.blackout:
            return Measurement(None, False, "no_light", self.sample_index)
        if self.rng.random() < self.config.dropout_probability:
            return Measurement(None, False, "signal_dropout", self.sample_index)
        base = self.plant.ideal_power_dbm(position)
        drift = self.config.drift_db_per_sample * self.sample_index
        noise = self.rng.gauss(0.0, self.config.noise_db)
        return Measurement(base + drift + noise, True, "", self.sample_index)


@dataclass
class TrialResult:
    algorithm: str
    trial_id: int
    success: bool
    final_power_dbm: float | None
    ideal_final_power_dbm: float
    optimum_power_dbm: float
    loss_db: float
    samples: int
    time_ms: float
    limit_events: int
    invalid_measurements: int
    final_position: tuple[float, float, float]
    optimum_position: tuple[float, float, float]
    trajectory: list[tuple[float, float, float, float]] = field(default_factory=list)
    failure_reason: str = ""
    peak_measured_dbm: float | None = None
    noise_db: float = 0
    backlash_mm: float = 0
    initial_position: tuple = ()


def create_scenario(config: AlignmentConfig, trial_id: int, seed: int) -> TrialScenario:
    rng = Random(seed)
    optimum = (
        rng.uniform(*config.x_limit),
        rng.uniform(*config.y_limit),
        rng.uniform(*config.z_limit),
    )
    initial = (
        rng.uniform(*config.x_limit),
        rng.uniform(*config.y_limit),
        rng.uniform(*config.z_limit),
    )
    return TrialScenario(trial_id, optimum, initial, seed)


def create_trial(config: AlignmentConfig, scenario: TrialScenario, algorithm: str):
    plant = OpticalPlant(config, scenario.optimum)
    stage = MotionStage(config, list(scenario.initial_command), list(scenario.initial_command))
    meter = VirtualPowerMeter(config, plant, Random(scenario.seed + 7919))
    return plant, stage, meter

