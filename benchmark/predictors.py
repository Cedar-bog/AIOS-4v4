"""实验用估计器：离线标定、零信息基线与信息质量旋钮。

这里的估计器只用于实验分析，不改变调度器接口（都实现 predict/observe）：

- `fit_calibration` 在一份 held-out 数据上拟合"档位截距 + 共享 prompt 斜率"的固定效应
  回归，系数交给 `aios.scheduler.duration.CalibratedPredictor`；
- `GlobalMeanPredictor` 是零信息基线，只用已完成请求的全局均值；
- `NoisyServicePredictor` 用场景里的计划服务时间乘以对数正态噪声，σ 越大预测越差，
  σ=0 时退化为 oracle。它故意读取 `bench_service_ms`，只用于"预测准确度 → 策略收益"
  的敏感性分析，不能出现在任何声称可部署的结论里。
"""

import math
import random
import threading
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence

from aios.scheduler.duration import (
    CalibratedPredictor,
    ConstantPredictor,
    DurationPredictor,
    OraclePredictor,
)

from .workload import _build_messages


def visible_prompt_tokens(row: Dict[str, Any]) -> int:
    """估计器看到的输入长度：与 DurationPredictor 一致的字符数除以 4。"""
    messages = _build_messages(int(row["prompt_tokens"]), row.get("prompt_class"))
    chars = sum(len(str(message.get("content", ""))) for message in messages)
    return max(1, chars // 4)


def fit_calibration(rows: Sequence[Dict[str, Any]], service_field: str = "service_ms") -> Dict[str, Any]:
    """固定效应回归：每个输出上限档位一个截距，prompt 斜率共享。"""
    groups: Dict[int, List[Any]] = {}
    for row in rows:
        tier = DurationPredictor._max_tokens_bucket(int(row["max_tokens"]))
        groups.setdefault(tier, []).append(
            (visible_prompt_tokens(row), float(row[service_field]))
        )
    if not groups:
        raise ValueError("标定数据为空")

    numerator = 0.0
    denominator = 0.0
    for items in groups.values():
        mean_prompt = fmean(prompt for prompt, _ in items)
        mean_service = fmean(service for _, service in items)
        for prompt, service in items:
            numerator += (prompt - mean_prompt) * (service - mean_service)
            denominator += (prompt - mean_prompt) ** 2
    slope = numerator / denominator if denominator > 0 else 0.0

    intercepts = {
        tier: fmean(service for _, service in items)
        - slope * fmean(prompt for prompt, _ in items)
        for tier, items in groups.items()
    }
    everything = [item for items in groups.values() for item in items]
    default_intercept = (
        fmean(service for _, service in everything)
        - slope * fmean(prompt for prompt, _ in everything)
    )
    return {
        "intercepts": intercepts,
        "slope": slope,
        "default_intercept": default_intercept,
        "samples": len(everything),
    }


def build_calibrated_predictor(
    calibration: Dict[str, Any],
    prior_strength: float = 4.0,
    window: int = 32,
    model_name: str = "default",
) -> CalibratedPredictor:
    return CalibratedPredictor(
        intercepts=calibration["intercepts"],
        slope=calibration.get("slope", 0.0),
        default_intercept=calibration["default_intercept"],
        prior_strength=prior_strength,
        window=window,
        model_name=model_name,
    )


class GlobalMeanPredictor:
    """零信息基线：只返回已完成请求的全局滑动均值。"""

    def __init__(self, cold_start_ms: float = 500.0, window: int = 128) -> None:
        self.cold_start_ms = max(1.0, float(cold_start_ms))
        self._lock = threading.Lock()
        self._samples: List[float] = []
        self._window = max(1, int(window))

    def predict(self, syscall: Any) -> float:
        with self._lock:
            if not self._samples:
                return self.cold_start_ms
            return fmean(self._samples)

    def observe(self, syscall: Any, service_ms: float) -> None:
        with self._lock:
            self._samples.append(max(1.0, float(service_ms)))
            if len(self._samples) > self._window:
                self._samples.pop(0)

    def sample_count(self) -> int:
        with self._lock:
            return len(self._samples)


class NoisyServicePredictor:
    """计划服务时间乘以对数正态噪声；σ=0 等价于 oracle。只用于信息质量分析。"""

    def __init__(self, sigma: float, seed: int = 0, fallback_ms: float = 500.0) -> None:
        if sigma < 0:
            raise ValueError("sigma 不能为负")
        self.sigma = float(sigma)
        self.fallback_ms = max(1.0, float(fallback_ms))
        self._random = random.Random(f"noisy-service:{seed}")
        self._lock = threading.Lock()

    def predict(self, syscall: Any) -> float:
        query = getattr(syscall, "query", None)
        planned = getattr(query, "bench_service_ms", None)
        if planned is None:
            return self.fallback_ms
        value = max(1.0, float(planned))
        if self.sigma <= 0:
            return value
        with self._lock:
            noise = self._random.gauss(0.0, self.sigma)
        return max(1.0, value * math.exp(noise))

    def observe(self, syscall: Any, service_ms: float) -> None:
        return None


def make_predictor(
    mode: str,
    model_name: str = "default",
    cold_start_ms: float = 500.0,
    window: int = 32,
    params: Optional[Dict[str, Any]] = None,
) -> Any:
    """按模式构造估计器；未知模式直接报错，避免静默回退。"""
    params = params or {}
    if mode == "constant":
        return ConstantPredictor(cold_start_ms)
    if mode == "global_mean":
        return GlobalMeanPredictor(cold_start_ms=cold_start_ms)
    if mode == "sliding":
        return DurationPredictor(
            model_name=model_name, window=window, cold_start_ms=cold_start_ms
        )
    if mode == "calibrated":
        return build_calibrated_predictor(
            params["calibration"],
            prior_strength=float(params.get("prior_strength", 4.0)),
            window=window,
            model_name=model_name,
        )
    if mode == "noisy_service":
        return NoisyServicePredictor(
            sigma=float(params["sigma"]), seed=int(params.get("seed", 0))
        )
    if mode == "oracle":
        return OraclePredictor(cold_start_ms)
    raise ValueError(f"未知的估计器模式: {mode}")
