"""请求耗时估计。

按模型、输入长度和输出上限分组，用已完成请求的服务时长滑动均值估计。
冷启动阶段使用配置的固定值，之后只使用真实完成的请求更新估计。

输入长度用字符数除以 4 粗估，不依赖具体分词器。估计器只读取请求本身的字段，
不读取场景文件里的真实服务时间，避免把答案泄露给调度器。
"""

import threading
from collections import defaultdict, deque
from typing import Any, Deque, Dict, Tuple


class DurationPredictor:
    """按请求特征分组的滑动均值估计器。"""

    def __init__(
        self,
        model_name: str = "default",
        window: int = 32,
        cold_start_ms: float = 500.0,
        token_bucket: int = 256,
    ) -> None:
        self.model_name = model_name
        self.window = max(1, int(window))
        self.cold_start_ms = max(1.0, float(cold_start_ms))
        self.token_bucket = max(1, int(token_bucket))

        self._lock = threading.Lock()
        self._samples: Dict[Tuple[str, int, int], Deque[float]] = defaultdict(
            lambda: deque(maxlen=self.window)
        )
        self._global: Deque[float] = deque(maxlen=self.window * 4)

    @staticmethod
    def _prompt_tokens(syscall: Any) -> int:
        query = getattr(syscall, "query", None)
        messages = getattr(query, "messages", None) or []
        chars = 0
        for message in messages:
            chars += len(str(message.get("content", "")))
        return max(1, chars // 4)

    @staticmethod
    def _max_tokens_bucket(max_tokens: int) -> int:
        """把连续的最大输出长度归入 2 的幂档位，避免每个取值单独成组。"""
        if max_tokens <= 0:
            return 0
        return 1 << (max_tokens - 1).bit_length()

    def key(self, syscall: Any) -> Tuple[str, int, int]:
        query = getattr(syscall, "query", None)
        prompt_tokens = self._prompt_tokens(syscall)
        max_tokens = int(getattr(query, "max_new_tokens", 0) or 0)
        bucket = prompt_tokens // self.token_bucket
        return self.model_name, bucket, self._max_tokens_bucket(max_tokens)

    def predict(self, syscall: Any) -> float:
        key = self.key(syscall)
        with self._lock:
            samples = self._samples.get(key)
            if samples:
                return sum(samples) / len(samples)
            if self._global:
                return sum(self._global) / len(self._global)
        return self.cold_start_ms

    def observe(self, syscall: Any, service_ms: float) -> None:
        value = max(1.0, float(service_ms))
        key = self.key(syscall)
        with self._lock:
            self._samples[key].append(value)
            self._global.append(value)

    def sample_count(self) -> int:
        with self._lock:
            return len(self._global)


class CalibratedPredictor:
    """离线标定先验 + 在线收缩的线性估计器。

    先验是 service ≈ intercept[档位] + slope * prompt_tokens，系数由离线标定给出；
    在线按 (输入分桶, 输出上限档位) 收集真实完成的样本，预测为样本均值与先验的加权
    平均，权重由 prior_strength 控制。样本不足时退回先验，避免冷启动阶段被全局均值
    带偏；样本充足后先验的影响自动衰减。

    只读取请求本身的字段与离线标定系数，不读取场景文件里的真实服务时间。
    """

    def __init__(
        self,
        intercepts: Dict[int, float],
        slope: float = 0.0,
        default_intercept: float = 500.0,
        prior_strength: float = 4.0,
        window: int = 32,
        model_name: str = "default",
        token_bucket: int = 256,
    ) -> None:
        if prior_strength < 0:
            raise ValueError("prior_strength 不能为负")
        self.intercepts = {int(key): float(value) for key, value in intercepts.items()}
        self.slope = float(slope)
        self.default_intercept = max(1.0, float(default_intercept))
        self.prior_strength = float(prior_strength)
        self.window = max(1, int(window))
        self.model_name = model_name
        self.token_bucket = max(1, int(token_bucket))

        self._lock = threading.Lock()
        self._samples: Dict[Tuple[str, int, int], Deque[float]] = defaultdict(
            lambda: deque(maxlen=self.window)
        )
        self._global: Deque[float] = deque(maxlen=self.window * 4)

    @staticmethod
    def _prompt_tokens(syscall: Any) -> int:
        return DurationPredictor._prompt_tokens(syscall)

    @staticmethod
    def _tier(max_tokens: int) -> int:
        return DurationPredictor._max_tokens_bucket(max_tokens)

    def key(self, syscall: Any) -> Tuple[str, int, int]:
        query = getattr(syscall, "query", None)
        prompt_tokens = self._prompt_tokens(syscall)
        max_tokens = int(getattr(query, "max_new_tokens", 0) or 0)
        return self.model_name, prompt_tokens // self.token_bucket, self._tier(max_tokens)

    def prior(self, syscall: Any) -> float:
        query = getattr(syscall, "query", None)
        prompt_tokens = self._prompt_tokens(syscall)
        max_tokens = int(getattr(query, "max_new_tokens", 0) or 0)
        intercept = self.intercepts.get(self._tier(max_tokens), self.default_intercept)
        return max(1.0, intercept + self.slope * prompt_tokens)

    def predict(self, syscall: Any) -> float:
        key = self.key(syscall)
        prior = self.prior(syscall)
        with self._lock:
            samples = self._samples.get(key)
            if not samples:
                return prior
            total = sum(samples)
            count = len(samples)
        return max(1.0, (total + self.prior_strength * prior) / (count + self.prior_strength))

    def observe(self, syscall: Any, service_ms: float) -> None:
        value = max(1.0, float(service_ms))
        key = self.key(syscall)
        with self._lock:
            self._samples[key].append(value)
            self._global.append(value)

    def sample_count(self) -> int:
        with self._lock:
            return len(self._global)


class ConstantPredictor:
    """不使用任何分组信息的基线估计器。"""

    def __init__(self, value_ms: float = 500.0) -> None:
        self.value_ms = max(1.0, float(value_ms))

    def predict(self, syscall: Any) -> float:
        return self.value_ms

    def observe(self, syscall: Any, service_ms: float) -> None:
        return None


class OraclePredictor:
    """直接读取场景预置耗时，只用于估计准确度上界分析。

    真实请求没有 bench_service_ms 字段，此时退回到固定值。
    """

    def __init__(self, fallback_ms: float = 500.0) -> None:
        self.fallback_ms = max(1.0, float(fallback_ms))

    def predict(self, syscall: Any) -> float:
        query = getattr(syscall, "query", None)
        value = getattr(query, "bench_service_ms", None)
        if value is None:
            return self.fallback_ms
        return max(1.0, float(value))

    def observe(self, syscall: Any, service_ms: float) -> None:
        return None
