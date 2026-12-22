"""等待队列的选择规则。

所有规则接收等待列表和当前单调时钟，返回下一个要执行的请求下标。
同分时按到达顺序，也就是列表中的先后顺序。
"""

import time
from typing import Any, Callable, Dict, List, Optional

from .duration import DurationPredictor

Selection = Callable[[List[Any], float], int]


def fifo(waiting: List[Any], now: float) -> int:
    return 0


def _wait_seconds(syscall: Any, now_mono: float) -> float:
    """等待时长。

    优先使用调度器入队时记录的单调时钟；没有该字段时退回 created_time 墙钟差。
    """
    entered = getattr(syscall, "_scheduler_enqueue_monotonic", None)
    if entered is not None:
        return max(0.0, now_mono - entered)
    created = getattr(syscall, "created_time", None)
    if created is None:
        return 0.0
    return max(0.0, time.time() - created)


def make_shortest_first(predictor: DurationPredictor) -> Selection:
    def select(waiting: List[Any], now: float) -> int:
        best = 0
        best_value = None
        for index, syscall in enumerate(waiting):
            value = predictor.predict(syscall)
            if best_value is None or value < best_value:
                best = index
                best_value = value
        return best

    return select


def make_hrrn(predictor: DurationPredictor) -> Selection:
    """最高响应比优先。

    响应比 = 1 + 等待时长 / 预计耗时。等待越久、预计越短的请求得分越高。
    等待时长在分子里持续增长，长期等待的长请求不会一直输给新来的短请求。
    """

    def select(waiting: List[Any], now: float) -> int:
        best = 0
        best_score = None
        for index, syscall in enumerate(waiting):
            predicted = max(1.0, predictor.predict(syscall))
            wait = _wait_seconds(syscall, now)
            score = 1.0 + wait * 1000.0 / predicted
            if best_score is None or score > best_score:
                best = index
                best_score = score
        return best

    return select


def make_aging_shortest(predictor: DurationPredictor, max_wait_seconds: float = 5.0) -> Selection:
    """优先短请求；等待达到阈值的请求先派发，避免长请求饥饿。"""
    if max_wait_seconds <= 0:
        raise ValueError("等待阈值必须大于零")
    shortest = make_shortest_first(predictor)

    def select(waiting: List[Any], now: float) -> int:
        oldest = max(range(len(waiting)), key=lambda index: _wait_seconds(waiting[index], now))
        if _wait_seconds(waiting[oldest], now) >= max_wait_seconds:
            return oldest
        return shortest(waiting, now)

    return select


def make_mlfq_shortest(predictor: DurationPredictor, max_wait_seconds: float = 5.0, aging_steps: int = 4) -> Selection:
    """简化多级反馈队列：按等待时间把请求提升到更高的优先队列。

    每个队列内仍按预计耗时从短到长选择；等待每满 max_wait_seconds/aging_steps
    提升一级，最高级不再看预计耗时，只按到达顺序。
    """
    if max_wait_seconds <= 0 or aging_steps < 1:
        raise ValueError("等待阈值必须大于零，级数必须至少为 1")
    step_seconds = max_wait_seconds / aging_steps

    def select(waiting: List[Any], now: float) -> int:
        best = 0
        best_key = None
        for index, syscall in enumerate(waiting):
            wait = _wait_seconds(syscall, now)
            level = min(aging_steps, int(wait / step_seconds))
            # level 越大优先级越高；最高级按到达顺序，其余按预计耗时。
            predicted = 0.0 if level >= aging_steps else predictor.predict(syscall)
            key = (-level, predicted, index)
            if best_key is None or key < best_key:
                best = index
                best_key = key
        return best

    return select


def make_ratio_threshold(predictor: DurationPredictor, k: float = 1.0) -> Selection:
    """阈值化响应比：把“最短优先”与“最高响应比”统一成一个参数族。

    等待/预计耗时比值最大的请求一旦达到 k 就按最大比值派发（与 HRRN 等价，
    因为加常数不改变 argmax）；否则按预计耗时最短派发。k=0 退化为 HRRN，
    k→∞ 退化为纯最短优先。阈值是无量纲的，因此不随负载的服务时间尺度漂移，
    这正是绝对秒数阈值（`make_aging_shortest`）做不到的。
    """

    if k < 0:
        raise ValueError("比值阈值不能为负")

    def select(waiting: List[Any], now: float) -> int:
        best_ratio_index = 0
        best_ratio = None
        best_short_index = 0
        best_predicted = None
        for index, syscall in enumerate(waiting):
            predicted = max(1.0, predictor.predict(syscall))
            wait = _wait_seconds(syscall, now)
            ratio = wait * 1000.0 / predicted
            if best_ratio is None or ratio > best_ratio:
                best_ratio = ratio
                best_ratio_index = index
            if best_predicted is None or predicted < best_predicted:
                best_predicted = predicted
                best_short_index = index
        if best_ratio is not None and best_ratio >= k:
            return best_ratio_index
        return best_short_index

    return select


def make_selection(
    policy: str, predictor: DurationPredictor, params: Optional[Dict[str, Any]] = None
) -> Selection:
    policy = (policy or "fifo").lower()
    params = params or {}
    if policy == "fifo":
        return fifo
    if policy in ("shortest", "shortest_first"):
        return make_shortest_first(predictor)
    if policy in ("hrrn", "response_ratio"):
        return make_hrrn(predictor)
    if policy == "aging_shortest":
        return make_aging_shortest(predictor, float(params.get("max_wait_seconds", 5.0)))
    if policy == "mlfq":
        return make_mlfq_shortest(
            predictor,
            float(params.get("max_wait_seconds", 5.0)),
            int(params.get("aging_steps", 4)),
        )
    if policy in ("ratio_threshold", "ratio"):
        return make_ratio_threshold(predictor, float(params.get("k", 1.0)))
    raise ValueError(f"未知的选择策略: {policy}")
