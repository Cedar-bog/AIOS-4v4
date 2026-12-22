"""场景生成。

场景文件是实验的唯一事实来源：每个请求的到达时间、服务时间、故障类型都在
这里一次算好并写盘。不同策略跑同一份场景时，每个请求的耗时完全一致。

服务时间有两种来源：
1. 推导模式，默认。按模型固定开销、输入 token、输出 token 计算，再乘一个对数正态抖动。
2. 固定模式，在配置里给每个请求的 service_ms，主要用于正确性测试和精确对照。

负载有两种配置方式：
- 固定速率：arrival.pattern + arrival.rate_per_sec，兼容原有实验。
- 目标利用率：arrival.utilization（乘以 max_concurrency 换算成到达率），
  先生成服务时间再反推到达率，便于直接控制稳态/过载强度。
"""

import copy
import json
import math
import random
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover - 仓库本身依赖 pyyaml
    yaml = None


DEFAULTS: Dict[str, Any] = {
    "name": "scenario",
    "seed": 0,
    "num_tasks": 20,
    "max_concurrency": 4,
    "steps": {"min": 1, "max": 1, "gap_ms": 200.0},
    "arrival": {"pattern": "uniform", "rate_per_sec": 20.0, "jitter": 0.5},
    "burst": {"size": 10, "gap_ms": 300.0},
    "prompt": {"tokens_min": 50, "tokens_max": 1000, "distribution": "uniform"},
    "output": {"median_tokens": 60, "sigma": 0.8, "min_tokens": 1, "cap_mode": "clamp"},
    "max_tokens": 512,
    "max_tokens_tiers": None,
    "model": {
        "base_ms": 20.0,
        "prefill_ms_per_token": 0.02,
        "decode_ms_per_token": 5.0,
        "jitter_sigma": 0.15,
    },
    "faults": {
        "error_rate": 0.0,
        "timeout_rate": 0.0,
        "slow_rate": 0.0,
        "slow_extra_ms": 3000.0,
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: Optional[str] = None) -> Dict[str, Any]:
    """读取 YAML 配置并和默认值合并。"""
    data: Dict[str, Any] = {}
    if path:
        if yaml is None:
            raise RuntimeError("读取 YAML 需要 pyyaml")
        with open(path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    return _deep_merge(DEFAULTS, data)


def _arrival_offsets(
    rng: random.Random, count: int, config: Dict[str, Any], rate_override: Optional[float] = None
) -> List[float]:
    """返回每个任务的到达偏移，单位毫秒。"""
    arrival = config["arrival"]
    pattern = arrival.get("pattern", "uniform")
    rate = float(rate_override if rate_override is not None else arrival.get("rate_per_sec", 20.0))
    jitter = float(arrival.get("jitter", 0.5))

    if rate <= 0:
        raise ValueError("arrival.rate_per_sec 必须大于 0")

    offsets: List[float] = []
    now = 0.0

    if pattern == "all_at_once":
        return [0.0] * count

    if pattern == "uniform":
        for _ in range(count):
            offsets.append(now * 1000.0)
            factor = rng.uniform(max(0.0, 1.0 - jitter), 1.0 + jitter)
            now += factor / rate
        return offsets

    if pattern == "poisson":
        for _ in range(count):
            offsets.append(now * 1000.0)
            now += rng.expovariate(rate)
        return offsets

    if pattern == "burst":
        burst = config["burst"]
        size = max(1, int(burst.get("size", 10)))
        gap = float(burst.get("gap_ms", 300.0)) / 1000.0
        for index in range(count):
            base = (index // size) * gap
            offsets.append((base + rng.uniform(0.0, 0.01)) * 1000.0)
        return offsets

    raise ValueError(f"未知的到达模式: {pattern}")


def _sample_prompt_tokens(rng: random.Random, config: Dict[str, Any]) -> int:
    prompt = config["prompt"]
    low = max(1, int(prompt.get("tokens_min", 50)))
    high = max(low, int(prompt.get("tokens_max", 1000)))
    if str(prompt.get("distribution", "uniform")).lower() == "lognormal":
        median = max(1.0, float(prompt.get("median_tokens", math.sqrt(low * high))))
        sigma = max(0.0, float(prompt.get("sigma", 0.8)))
        value = median * math.exp(sigma * rng.gauss(0.0, 1.0))
        return int(min(high, max(low, round(value))))
    return rng.randint(low, high)


def _sample_output_tokens(
    rng: random.Random, config: Dict[str, Any], cap_override: Optional[int] = None
) -> int:
    output = config["output"]
    median = max(1.0, float(output.get("median_tokens", 60)))
    sigma = float(output.get("sigma", 0.8))
    floor = int(output.get("min_tokens", 1))
    cap = int(cap_override if cap_override is not None else config.get("max_tokens", 512))
    cap = max(floor, cap)

    if str(output.get("cap_mode", "clamp")).lower() == "resample":
        # 仍然按原始分布抽样，只保留不超过 max_tokens 的样本，避免在截断点堆积。
        for _ in range(100):
            value = median * math.exp(sigma * rng.gauss(0.0, 1.0))
            if floor <= value <= cap:
                return int(round(value))
        return cap

    value = median * math.exp(sigma * rng.gauss(0.0, 1.0))
    return int(min(cap, max(floor, round(value))))


def _service_ms(rng: random.Random, config: Dict[str, Any], prompt_tokens: int, output_tokens: int) -> float:
    model = config["model"]
    base = float(model.get("base_ms", 20.0))
    prefill = float(model.get("prefill_ms_per_token", 0.02))
    decode = float(model.get("decode_ms_per_token", 5.0))
    jitter_sigma = float(model.get("jitter_sigma", 0.0))

    value = base + prefill * prompt_tokens + decode * output_tokens
    if jitter_sigma > 0:
        value *= math.exp(jitter_sigma * rng.gauss(0.0, 1.0))
    return max(1.0, value)


def _pick_fault(rng: random.Random, config: Dict[str, Any]) -> str:
    faults = config["faults"]
    error_rate = float(faults.get("error_rate", 0.0))
    timeout_rate = float(faults.get("timeout_rate", 0.0))
    slow_rate = float(faults.get("slow_rate", 0.0))

    draw = rng.random()
    if draw < error_rate:
        return "error"
    if draw < error_rate + timeout_rate:
        return "timeout"
    if draw < error_rate + timeout_rate + slow_rate:
        return "slow"
    return "ok"


def _parse_tiers(config: Dict[str, Any], seed: int):
    """解析 max_tokens_tiers，返回 (档位取值列表, 权重列表, 抽档 rng)。

    每个档位是一个请求显式设置的最大输出长度，比例只影响档位分布；
    真正耗时仍由输出长度对数正态分布和输入长度共同决定，服务时间连续。
    没有配置时返回 None。
    """
    tiers_cfg = config.get("max_tokens_tiers")
    if not tiers_cfg:
        return None
    if not isinstance(tiers_cfg, list):
        raise ValueError("max_tokens_tiers 必须是列表")
    values: List[int] = []
    weights: List[float] = []
    for entry in tiers_cfg:
        if not isinstance(entry, dict):
            raise ValueError("max_tokens_tiers 每项必须是 {max_tokens, ratio} 字典")
        value = int(entry.get("max_tokens", config.get("max_tokens", 512)))
        weight = max(0.0, float(entry.get("ratio", 0.0)))
        if value < 1:
            raise ValueError("max_tokens 档位必须大于 0")
        values.append(value)
        weights.append(weight)
    total = sum(weights)
    if total <= 0:
        raise ValueError("max_tokens_tiers 至少需要一个大于 0 的 ratio")
    weights = [weight / total for weight in weights]
    return values, weights, random.Random(f"tiers:{seed}")


def _parse_classes(config: Dict[str, Any], seed: int):
    """解析可选的 classes 配置块，返回 (类名列表, 归一化权重, 各类 max_tokens, 抽类 rng)。

    配置形如 classes: {short: {ratio: 0.5, max_tokens: 16}, ...}。ratio 按权重
    归一化，不要求之和为 1；类名可以是任意字符串。抽类用同一 seed 独立派生
    的随机数发生器，不占用主 rng 的抽样序列，保证开启 classes 前后
    prompt_tokens、service_ms、output_tokens 等字段逐位一致。没有 classes
    配置时返回 None。
    """
    classes_cfg = config.get("classes")
    if not classes_cfg:
        return None

    names = list(classes_cfg.keys())
    weights: List[float] = []
    max_tokens_map: Dict[str, int] = {}
    default_max_tokens = int(config.get("max_tokens", 512))
    for name in names:
        entry = classes_cfg.get(name) or {}
        weights.append(max(0.0, float(entry.get("ratio", 0.0))))
        max_tokens_map[name] = int(entry.get("max_tokens", default_max_tokens))

    total = sum(weights)
    if total <= 0:
        raise ValueError("classes 配置至少需要一个大于 0 的 ratio")
    weights = [weight / total for weight in weights]

    return names, weights, max_tokens_map, random.Random(f"classes:{seed}")


def _target_rate(rows: List[Dict[str, Any]], num_tasks: int, config: Dict[str, Any]) -> float:
    """按目标利用率反推任务到达率（任务/秒）。"""
    utilization = float(config["arrival"].get("utilization", 0.0))
    if utilization <= 0:
        raise ValueError("arrival.utilization 必须大于 0")
    capacity = max(1, int(config.get("max_concurrency", 4)))
    total_work_s = sum(float(row["service_ms"]) for row in rows) / 1000.0
    mean_work_per_task = total_work_s / max(1, num_tasks)
    if mean_work_per_task <= 0:
        raise ValueError("生成的服务时间必须大于 0")
    return utilization * capacity / mean_work_per_task


def generate(config: Dict[str, Any], path: Optional[str] = None) -> List[Dict[str, Any]]:
    """生成场景并返回请求列表。给出 path 时同时写成 JSONL。"""
    seed = int(config.get("seed", 0))
    rng = random.Random(seed)
    num_tasks = int(config.get("num_tasks", 20))
    steps_cfg = config["steps"]
    step_min = max(1, int(steps_cfg.get("min", 1)))
    step_max = max(step_min, int(steps_cfg.get("max", step_min)))
    step_gap_ms = float(steps_cfg.get("gap_ms", 0.0))

    max_tokens = int(config.get("max_tokens", 512))

    slow_extra_ms = float(config["faults"].get("slow_extra_ms", 3000.0))
    utilization_mode = float(config["arrival"].get("utilization", 0.0) or 0.0) > 0
    if utilization_mode:
        offsets = [0.0] * num_tasks
    else:
        offsets = _arrival_offsets(rng, num_tasks, config)

    class_plan = _parse_classes(config, seed)
    if class_plan is not None:
        class_names, class_weights, class_max_tokens_map, class_rng = class_plan
    else:
        class_names = None

    tier_plan = _parse_tiers(config, seed) if class_plan is None else None
    if tier_plan is not None:
        tier_values, tier_weights, tier_rng = tier_plan
    else:
        tier_values = None

    rows: List[Dict[str, Any]] = []
    for task_index in range(num_tasks):
        task_id = f"t{task_index:05d}"
        num_steps = rng.randint(step_min, step_max)
        prompt_tokens = _sample_prompt_tokens(rng, config)

        # 同一任务的所有步骤共用同一个请求类别。
        prompt_class: Optional[str] = None
        if class_names is not None:
            prompt_class = class_rng.choices(class_names, weights=class_weights, k=1)[0]

        task_max_tokens = max_tokens
        if prompt_class is not None:
            task_max_tokens = class_max_tokens_map[prompt_class]
        elif tier_values is not None:
            task_max_tokens = tier_rng.choices(tier_values, weights=tier_weights, k=1)[0]

        for step_index in range(num_steps):
            if step_index > 0:
                prompt_tokens += rng.randint(20, 200)
            prompt_tokens = min(prompt_tokens, 32000)

            if prompt_class is None and tier_values is None:
                output_tokens = _sample_output_tokens(rng, config)
            else:
                output_tokens = _sample_output_tokens(rng, config, task_max_tokens)
            service_ms = _service_ms(rng, config, prompt_tokens, output_tokens)
            fault = _pick_fault(rng, config)
            if fault == "slow":
                service_ms += slow_extra_ms

            row: Dict[str, Any] = {
                "request_id": f"{task_id}-s{step_index}",
                "task_id": task_id,
                "step_index": step_index,
                "num_steps": num_steps,
                "arrival_offset_ms": offsets[task_index] if step_index == 0 else None,
                "step_gap_ms": step_gap_ms if step_index > 0 else None,
                "prompt_tokens": prompt_tokens,
                "max_tokens": task_max_tokens if (prompt_class is not None or tier_values is not None) else max_tokens,
                "output_tokens": output_tokens,
                "service_ms": round(service_ms, 3),
                "fault": fault,
            }
            if prompt_class is not None:
                row["prompt_class"] = prompt_class
            rows.append(row)

    if utilization_mode:
        rate = _target_rate(rows, num_tasks, config)
        # 用独立 rng，避免改变服务时间抽样序列。
        offsets = _arrival_offsets(random.Random(f"arrival:{seed}"), num_tasks, config, rate_override=rate)
        for row in rows:
            if row["step_index"] == 0:
                task_index = int(row["task_id"][1:])
                row["arrival_offset_ms"] = offsets[task_index]

    if path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    return rows


def load_scenario(path: str) -> List[Dict[str, Any]]:
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows
