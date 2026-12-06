"""真实 LLM 后端。

与 mock_backend.py 对称：只替换最底层的一次模型调用，调度器、队列、线程池、
syscall 通知全部走原代码。区别在于服务时间由远端模型决定，不可预知。

与上游 LLMAdapter._get_model_response 的差别：
- 直接调用 litellm，以便在 backend_done 事件上附带 token 用量和 finish_reason；
- 显式传 timeout 和 max_retries=0。litellm 底层的 OpenAI 客户端默认会重试 2 次，
  会把 429 藏起来；实验要观察限流本身，所以关闭重试；
- 异常原样上抛，复用上游 _handle_completion_error 的状态码映射（429/408/5xx）；
- 默认关闭 GLM 的思考模式，否则短请求的 token 会全部被推理消耗、正文为空。

密钥只从环境变量读取，名称由 api_key_env 指定，不写日志、不写文件。
"""

import os
from typing import Any, Dict, List, Optional, Tuple, Union

import litellm

from aios.llm_core.adapter import LLMAdapter, LLMConfig
from aios.utils import probe

DEFAULT_API_BASE = "https://open.bigmodel.cn/api/coding/paas/v4"
DEFAULT_MODEL = "glm-5.3-flash"
DEFAULT_BACKEND = "openai"


class RealLLMAdapter(LLMAdapter):
    """调用真实 LLM API 的 LLMAdapter。"""

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        backend: str = DEFAULT_BACKEND,
        api_base: Optional[str] = DEFAULT_API_BASE,
        api_key_env: str = "ZHIPUAI_API_KEY",
        timeout: float = 120.0,
        temperature: float = 0.0,
        thinking: str = "disabled",
        log_mode: str = "silent",
    ) -> None:
        if thinking not in ("disabled", "enabled"):
            raise ValueError("thinking 只能是 disabled 或 enabled")
        key = os.environ.get(api_key_env)
        if not key:
            raise RuntimeError(f"环境变量 {api_key_env} 未设置，真实后端需要它提供 API key")

        self.model_name = model
        self.backend_name = backend
        self.api_base = api_base
        self.api_key_env = api_key_env
        self.api_key = key
        self.timeout = timeout
        self.temperature = temperature
        self.thinking = thinking
        self.litellm_model = f"{backend}/{model}"

        super().__init__(
            llm_configs=[{"name": model, "backend": backend, "hostname": api_base}],
            log_mode=log_mode,
        )

    def describe(self) -> Dict[str, Any]:
        """写进 run_meta 的模型信息，不含 key。"""
        return {
            "backend": "real",
            "llm_backend": self.backend_name,
            "model": self.model_name,
            "litellm_model": self.litellm_model,
            "api_base": self.api_base,
            "api_key_env": self.api_key_env,
            "timeout_s": self.timeout,
            "temperature": self.temperature,
            "thinking": self.thinking,
            "max_retries": 0,
        }

    def _setup_api_keys(self) -> None:
        """key 已在 __init__ 里从环境变量读出，这里不做任何检查或打印。"""
        return None

    def _initialize_llms(self) -> None:
        """跳过联网探测，直接登记一个模型。"""
        self.llm_configs = [
            LLMConfig(name=self.model_name, backend=self.backend_name, hostname=self.api_base)
        ]
        self.llms = [self.litellm_model]
        self.available_llm_names = [self.model_name]

    def _get_model_response(
        self,
        model_name: str,
        model: Union[str, Any],
        messages: List[Dict],
        tools: Optional[List],
        llm_syscall,
        api_base: Optional[str] = None,
        message_return_type: Optional[str] = "text",
        response_format: Optional[Dict] = None,
        temperature: float = 1.0,
        max_tokens: int = 1000,
    ) -> Tuple[Union[str, List, Dict], bool]:
        if tools:
            raise NotImplementedError("benchmark 真实后端不支持工具调用")
        if message_return_type == "json" or response_format:
            raise NotImplementedError("benchmark 真实后端不支持 JSON 模式")

        kwargs: Dict[str, Any] = {
            "model": self.litellm_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "timeout": self.timeout,
            "num_retries": 0,
            "max_retries": 0,
            "api_key": self.api_key,
        }
        if self.api_base:
            kwargs["api_base"] = self.api_base
        if self.thinking == "disabled":
            kwargs["extra_body"] = {"thinking": {"type": "disabled"}}

        probe.emit("backend_start", syscall=llm_syscall, real=True)
        try:
            response = litellm.completion(**kwargs)
        except Exception as exc:  # 交给上游 _handle_completion_error 映射状态码
            probe.emit(
                "backend_done",
                syscall=llm_syscall,
                real=True,
                error=type(exc).__name__,
                error_text=str(exc)[:200],
            )
            raise

        usage = getattr(response, "usage", None)
        choice = (getattr(response, "choices", None) or [None])[0]
        message = getattr(choice, "message", None) if choice else None
        content = getattr(message, "content", None) if message else None

        probe.emit(
            "backend_done",
            syscall=llm_syscall,
            real=True,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            finish_reason=getattr(choice, "finish_reason", None),
            content_chars=len(content) if isinstance(content, str) else None,
        )
        return content, True
