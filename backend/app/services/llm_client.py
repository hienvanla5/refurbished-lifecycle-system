from __future__ import annotations

import http.client
import json
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Sequence
from types import TracebackType
from typing import Any, Self
from urllib.parse import urlparse

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI

from app.core.config import Settings, settings
from app.schemas.ai import (
    LLMMessage,
    LLMProviderName,
    LLMTokenUsage,
    LLMToolCall,
    LLMToolMode,
    LLMToolSpec,
    LLMTurnResult,
)

DEFAULT_LLM_TIMEOUT_SECONDS = 5.0
MAX_LLM_TIMEOUT_SECONDS = 5.0
MAX_DEV_GATEWAY_TIMEOUT_SECONDS = 30.0
MIN_REMAINING_BUDGET_SECONDS = 0.05

_SHARED_OPENAI_CLIENTS_LOCK = threading.Lock()
_SHARED_OPENAI_CLIENTS: dict[tuple[str, str | None], OpenAI] = {}


def _get_shared_openai_client(api_key: str, base_url: str | None) -> OpenAI:
    """Tái sử dụng pool kết nối TCP/TLS keep-alive của OpenAI SDK giữa các request."""
    cache_key = (api_key, base_url)
    with _SHARED_OPENAI_CLIENTS_LOCK:
        client = _SHARED_OPENAI_CLIENTS.get(cache_key)
        if client is None:
            client = OpenAI(
                api_key=api_key,
                timeout=MAX_DEV_GATEWAY_TIMEOUT_SECONDS,
                max_retries=0,
                base_url=base_url,
            )
            _SHARED_OPENAI_CLIENTS[cache_key] = client
        return client


def clear_shared_llm_clients() -> None:
    """Đóng toàn bộ pool kết nối dùng chung (dùng cho shutdown hoặc cleanup test)."""
    with _SHARED_OPENAI_CLIENTS_LOCK:
        for client in _SHARED_OPENAI_CLIENTS.values():
            client.close()
        _SHARED_OPENAI_CLIENTS.clear()


class LLMClientError(Exception):
    """Ngoại lệ gốc khi gọi dịch vụ LLM bên ngoài (dùng để kích hoạt Fallback 5s)."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        reason_code: str,
        detail: str = "",
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.reason_code = reason_code
        self.detail = detail


class LLMMissingApiKeyError(LLMClientError):
    """Chưa cấu hình API Key hợp lệ cho provider trong backend/.env."""

    def __init__(self, provider: str) -> None:
        env_var = "GEMINI_API_KEY" if provider == "gemini" else "OPENAI_API_KEY"
        super().__init__(
            f"Chưa cấu hình {env_var} trong backend/.env",
            provider=provider,
            reason_code="missing_api_key",
        )


class LLMTimeoutError(LLMClientError):
    """Vượt ngưỡng thời gian chờ phản hồi LLM (mặc định 5.0s theo NFR-07, tối đa 30.0s)."""

    def __init__(self, provider: str, detail: str = "") -> None:
        super().__init__(
            "Quá thời gian chờ phản hồi từ dịch vụ LLM",
            provider=provider,
            reason_code="timeout_fallback",
            detail=detail,
        )


class LLMUpstreamError(LLMClientError):
    """Lỗi HTTP trả về từ nhà cung cấp LLM (429, 503, 500, 400...)."""

    def __init__(self, provider: str, status_code: int, detail: str = "") -> None:
        reason = "quota_exceeded_429" if status_code == 429 else f"http_error_{status_code}"
        super().__init__(
            f"Dịch vụ LLM trả về mã lỗi HTTP {status_code}",
            provider=provider,
            reason_code=reason,
            detail=detail[:300],
        )
        self.status_code = status_code

    @property
    def is_rate_limited(self) -> bool:
        return self.status_code == 429


class LLMNetworkError(LLMClientError):
    """Lỗi kết nối mạng / TLS / socket tới endpoint LLM."""

    def __init__(self, provider: str, detail: str = "") -> None:
        super().__init__(
            "Không thể kết nối tới máy chủ LLM",
            provider=provider,
            reason_code="network_fallback",
            detail=detail[:300],
        )


class LLMInvalidResponseError(LLMClientError):
    """Phản hồi từ LLM rỗng hoặc không đúng định dạng JSON chuẩn."""

    def __init__(self, provider: str, detail: str = "") -> None:
        super().__init__(
            "Phản hồi từ dịch vụ LLM không hợp lệ",
            provider=provider,
            reason_code="invalid_response",
            detail=detail[:300],
        )


class MonotonicDeadline:
    """Quản lý ngân sách thời gian tổng bằng đồng hồ đơn điệu time.monotonic()."""

    def __init__(
        self,
        timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS,
        *,
        max_timeout_seconds: float = MAX_LLM_TIMEOUT_SECONDS,
    ) -> None:
        if timeout_seconds <= 0.0:
            raise ValueError("timeout_seconds phải lớn hơn 0")
        ceiling = min(float(max_timeout_seconds), MAX_DEV_GATEWAY_TIMEOUT_SECONDS)
        self.timeout_seconds = min(float(timeout_seconds), ceiling)
        self._started_at = time.monotonic()
        self._deadline_at = self._started_at + self.timeout_seconds

    def elapsed_ms(self) -> float:
        return round((time.monotonic() - self._started_at) * 1000.0, 2)

    def remaining_seconds(self) -> float:
        return max(0.0, self._deadline_at - time.monotonic())

    def require_remaining(
        self,
        provider: str,
        *,
        min_seconds: float = MIN_REMAINING_BUDGET_SECONDS,
    ) -> float:
        remaining = self._deadline_at - time.monotonic()
        if remaining <= min_seconds:
            raise LLMTimeoutError(
                provider=provider,
                detail=f"Ngân sách thời gian còn lại {max(0.0, remaining):.3f}s không đủ",
            )
        return remaining


class BaseLLMClient(ABC):
    """Giao diện LLM Client trừu tượng dùng chung cho Gemini keep-alive và OpenAI (AI-004)."""

    provider: LLMProviderName

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS,
        max_output_tokens: int = 260,
        temperature: float = 0.2,
        allow_extended_timeout: bool = False,
    ) -> None:
        max_allowed = (
            MAX_DEV_GATEWAY_TIMEOUT_SECONDS
            if allow_extended_timeout
            else MAX_LLM_TIMEOUT_SECONDS
        )
        if timeout_seconds <= 0.0 or timeout_seconds > max_allowed:
            raise ValueError(
                f"timeout_seconds phải nằm trong khoảng (0, {max_allowed}] giây"
            )
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.timeout_seconds = float(timeout_seconds)
        self.max_allowed_timeout_seconds = float(max_allowed)
        self.max_output_tokens = int(max_output_tokens)
        self.temperature = float(temperature)

    def start_deadline(self, timeout_seconds: float | None = None) -> MonotonicDeadline:
        effective = self.timeout_seconds if timeout_seconds is None else timeout_seconds
        return MonotonicDeadline(
            min(effective, self.max_allowed_timeout_seconds),
            max_timeout_seconds=self.max_allowed_timeout_seconds,
        )

    @abstractmethod
    def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolSpec] = (),
        tool_mode: LLMToolMode = "auto",
        deadline: MonotonicDeadline | None = None,
    ) -> LLMTurnResult:
        """Thực thi một lượt gọi LLM trong ngân sách thời gian deadline <= 5.0s."""

    @abstractmethod
    def close(self) -> None:
        """Giải phóng kết nối mạng keep-alive khi kết thúc phiên."""

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()


class GeminiKeepAliveLLMClient(BaseLLMClient):
    """Gemini REST Client giữ kết nối HTTP keep-alive & thinkingLevel=minimal (AI-003 Spike)."""

    provider: LLMProviderName = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS,
        max_output_tokens: int = 260,
        temperature: float = 0.2,
        base_url: str = "https://generativelanguage.googleapis.com",
        allow_extended_timeout: bool = False,
    ) -> None:
        super().__init__(
            api_key=api_key,
            model=model,
            timeout_seconds=timeout_seconds,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
            allow_extended_timeout=allow_extended_timeout,
        )
        parsed = urlparse(base_url)
        self._scheme = parsed.scheme or "https"
        self._host = parsed.hostname or "generativelanguage.googleapis.com"
        self._port = parsed.port or (443 if self._scheme == "https" else 80)
        self._base_path = parsed.path.rstrip("/")
        self._conn: http.client.HTTPConnection | None = None

    def _ensure_conn(self, timeout_seconds: float) -> http.client.HTTPConnection:
        timeout = max(MIN_REMAINING_BUDGET_SECONDS, timeout_seconds)
        if self._conn is None:
            if self._scheme == "https":
                self._conn = http.client.HTTPSConnection(
                    self._host,
                    self._port,
                    timeout=timeout,
                )
            else:
                self._conn = http.client.HTTPConnection(
                    self._host,
                    self._port,
                    timeout=timeout,
                )
        else:
            self._conn.timeout = timeout
            if self._conn.sock is not None:
                self._conn.sock.settimeout(timeout)
        return self._conn

    def _post_json(
        self,
        path: str,
        payload: dict[str, Any],
        deadline: MonotonicDeadline,
    ) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        full_path = f"{self._base_path}{path}"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
            "Connection": "keep-alive",
        }

        for attempt in range(2):
            remaining = deadline.require_remaining(self.provider)
            conn = self._ensure_conn(remaining)
            try:
                conn.request("POST", full_path, body=body, headers=headers)
                read_remaining = deadline.require_remaining(self.provider)
                if conn.sock is not None:
                    conn.sock.settimeout(max(MIN_REMAINING_BUDGET_SECONDS, read_remaining))
                resp = conn.getresponse()
                raw = resp.read().decode("utf-8", errors="replace")
                if resp.status >= 400:
                    raise LLMUpstreamError(self.provider, resp.status, raw[:300])
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise LLMInvalidResponseError(self.provider, str(exc)) from exc
                if not isinstance(data, dict):
                    raise LLMInvalidResponseError(
                        self.provider,
                        "JSON trả về từ Gemini không phải object",
                    )
                return data
            except (http.client.RemoteDisconnected, ConnectionResetError) as exc:
                self.close()
                if attempt == 1:
                    raise LLMNetworkError(self.provider, str(exc)) from exc
            except TimeoutError as exc:
                self.close()
                raise LLMTimeoutError(self.provider, str(exc)) from exc
            except LLMClientError:
                raise
            except (OSError, http.client.HTTPException) as exc:
                self.close()
                raise LLMNetworkError(self.provider, str(exc)) from exc

        raise LLMNetworkError(self.provider, "Không thể thiết lập kết nối keep-alive tới Gemini")

    @staticmethod
    def _encode_messages(messages: Sequence[LLMMessage]) -> list[dict[str, Any]]:
        contents: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == "user":
                contents.append({"role": "user", "parts": [{"text": msg.text}]})
            elif msg.role == "assistant":
                if msg.raw_content is not None:
                    contents.append(msg.raw_content)
                    continue
                parts: list[dict[str, Any]] = []
                if msg.text:
                    parts.append({"text": msg.text})
                for call in msg.tool_calls:
                    parts.append(
                        {
                            "functionCall": {
                                "name": call.name,
                                "args": call.arguments,
                            }
                        }
                    )
                if parts:
                    contents.append({"role": "model", "parts": parts})
            elif msg.role == "tool":
                response_parts = [
                    {
                        "functionResponse": {
                            "name": result.name,
                            "response": result.content,
                        }
                    }
                    for result in msg.tool_results
                ]
                if response_parts:
                    contents.append({"role": "user", "parts": response_parts})
        return contents

    def _build_generation_config(self) -> dict[str, Any]:
        config: dict[str, Any] = {
            "temperature": self.temperature,
            "maxOutputTokens": self.max_output_tokens,
        }
        lower_model = self.model.lower()
        if "flash-lite" in lower_model and not lower_model.endswith("-tts"):
            config["thinkingConfig"] = {"thinkingLevel": "minimal"}
        return config

    @staticmethod
    def _build_tool_config(
        tools: Sequence[LLMToolSpec],
        tool_mode: LLMToolMode,
    ) -> dict[str, Any] | None:
        if not tools:
            return None
        if tool_mode == "any":
            return {
                "functionCallingConfig": {
                    "mode": "ANY",
                    "allowedFunctionNames": [tool.name for tool in tools],
                }
            }
        if tool_mode == "none":
            return {"functionCallingConfig": {"mode": "NONE"}}
        return {"functionCallingConfig": {"mode": "AUTO"}}

    def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolSpec] = (),
        tool_mode: LLMToolMode = "auto",
        deadline: MonotonicDeadline | None = None,
    ) -> LLMTurnResult:
        if not self.api_key:
            raise LLMMissingApiKeyError(self.provider)

        active_deadline = deadline or self.start_deadline()
        turn_started = time.monotonic()

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": self._encode_messages(messages),
            "generationConfig": self._build_generation_config(),
        }
        if tools:
            payload["tools"] = [
                {"functionDeclarations": [tool.to_gemini_declaration() for tool in tools]}
            ]
            tool_config = self._build_tool_config(tools, tool_mode)
            if tool_config is not None:
                payload["toolConfig"] = tool_config

        path = f"/v1beta/models/{self.model}:generateContent"
        response_json = self._post_json(path, payload, active_deadline)

        usage_meta = response_json.get("usageMetadata") or {}
        usage = LLMTokenUsage(
            prompt_tokens=int(usage_meta.get("promptTokenCount", 0) or 0),
            output_tokens=int(usage_meta.get("candidatesTokenCount", 0) or 0),
            total_tokens=int(usage_meta.get("totalTokenCount", 0) or 0),
        )

        candidates = response_json.get("candidates") or []
        if not candidates or not isinstance(candidates[0], dict):
            raise LLMInvalidResponseError(self.provider, "Gemini trả về candidates rỗng")

        model_content = candidates[0].get("content") or {}
        parts = model_content.get("parts") or []
        tool_calls: list[LLMToolCall] = []
        text_chunks: list[str] = []

        for idx, part in enumerate(parts, start=1):
            if not isinstance(part, dict):
                continue
            if "functionCall" in part and isinstance(part["functionCall"], dict):
                fc = part["functionCall"]
                raw_args = fc.get("args")
                args_dict = raw_args if isinstance(raw_args, dict) else {}
                tool_calls.append(
                    LLMToolCall(
                        call_id=f"gemini-call-{idx}",
                        name=str(fc.get("name", "")),
                        arguments=args_dict,
                    )
                )
            elif part.get("text"):
                text_chunks.append(str(part["text"]))

        return LLMTurnResult(
            provider=self.provider,
            model=self.model,
            text="\n".join(text_chunks).strip(),
            tool_calls=tool_calls,
            usage=usage,
            latency_ms=round((time.monotonic() - turn_started) * 1000.0, 2),
            raw_model_content=model_content if isinstance(model_content, dict) else None,
        )

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


class OpenAILLMClient(BaseLLMClient):
    """OpenAI / OpenAI-compatible Gateway Client (hỗ trợ DeepSeek/Proxy) với deadline <= 5.0s."""

    provider: LLMProviderName = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
        timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS,
        max_output_tokens: int = 260,
        temperature: float = 0.2,
        base_url: str | None = None,
        disable_thinking: bool = True,
        reuse_connection_pool: bool = False,
        allow_extended_timeout: bool = False,
    ) -> None:
        super().__init__(
            api_key=api_key,
            model=model,
            timeout_seconds=timeout_seconds,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
            allow_extended_timeout=allow_extended_timeout,
        )
        self._base_url = base_url.strip() if base_url and base_url.strip() else None
        self.disable_thinking = bool(disable_thinking)
        self._reuse_connection_pool = bool(reuse_connection_pool)
        self._client: OpenAI | None = None

    def _get_client(self) -> OpenAI:
        if self._reuse_connection_pool:
            return _get_shared_openai_client(self.api_key, self._base_url)
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key,
                timeout=self.timeout_seconds,
                max_retries=0,
                base_url=self._base_url,
            )
        return self._client

    @staticmethod
    def _encode_messages(
        system_prompt: str,
        messages: Sequence[LLMMessage],
    ) -> list[dict[str, Any]]:
        encoded: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for msg in messages:
            if msg.role == "user":
                encoded.append({"role": "user", "content": msg.text})
            elif msg.role == "assistant":
                item: dict[str, Any] = {"role": "assistant", "content": msg.text or ""}
                if msg.raw_content and msg.raw_content.get("reasoning_content"):
                    item["reasoning_content"] = msg.raw_content["reasoning_content"]
                if msg.tool_calls:
                    item["tool_calls"] = [
                        {
                            "id": call.call_id,
                            "type": "function",
                            "function": {
                                "name": call.name,
                                "arguments": json.dumps(call.arguments, ensure_ascii=False),
                            },
                        }
                        for call in msg.tool_calls
                    ]
                encoded.append(item)
            elif msg.role == "tool":
                for result in msg.tool_results:
                    encoded.append(
                        {
                            "role": "tool",
                            "tool_call_id": result.call_id,
                            "content": json.dumps(result.content, ensure_ascii=False),
                        }
                    )
        return encoded

    @staticmethod
    def _build_tool_choice(
        tools: Sequence[LLMToolSpec],
        tool_mode: LLMToolMode,
    ) -> Any:
        if tool_mode == "none":
            return "none"
        if tool_mode == "any":
            if len(tools) == 1:
                return {"type": "function", "function": {"name": tools[0].name}}
            return "required"
        return "auto"

    def _build_disable_thinking_extra_body(self) -> dict[str, Any] | None:
        if not self.disable_thinking:
            return None
        lower_model = self.model.lower()
        if "deepseek" in lower_model:
            return {"thinking": {"type": "disabled"}}
        if "qwen" in lower_model:
            return {"enable_thinking": False, "thinking": {"type": "disabled"}}
        return None

    def _request_completion(
        self,
        kwargs: dict[str, Any],
        active_deadline: MonotonicDeadline,
    ) -> Any:
        remaining = active_deadline.require_remaining(self.provider)
        try:
            return self._get_client().with_options(
                timeout=max(MIN_REMAINING_BUDGET_SECONDS, remaining)
            ).chat.completions.create(**kwargs)
        except APITimeoutError as exc:
            raise LLMTimeoutError(self.provider, str(exc)) from exc
        except APIStatusError as exc:
            # Nếu gateway trung gian từ chối extra_body/parallel_tool_calls (HTTP 400/422),
            # tự động thử lại ngay 1 lần với tập tham số OpenAI tối giản trong deadline còn lại.
            optional_keys = {"extra_body", "parallel_tool_calls"}
            if (
                exc.status_code in (400, 422)
                and any(key in kwargs for key in optional_keys)
                and active_deadline.remaining_seconds() > MIN_REMAINING_BUDGET_SECONDS
            ):
                retry_kwargs = {k: v for k, v in kwargs.items() if k not in optional_keys}
                return self._request_completion(retry_kwargs, active_deadline)
            raise LLMUpstreamError(self.provider, exc.status_code, str(exc)) from exc
        except APIConnectionError as exc:
            raise LLMNetworkError(self.provider, str(exc)) from exc
        except TimeoutError as exc:
            raise LLMTimeoutError(self.provider, str(exc)) from exc

    def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolSpec] = (),
        tool_mode: LLMToolMode = "auto",
        deadline: MonotonicDeadline | None = None,
    ) -> LLMTurnResult:
        if not self.api_key:
            raise LLMMissingApiKeyError(self.provider)

        active_deadline = deadline or self.start_deadline()
        active_deadline.require_remaining(self.provider)
        turn_started = time.monotonic()

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": self._encode_messages(system_prompt, messages),
            "temperature": self.temperature,
            "max_tokens": self.max_output_tokens,
        }
        if tools:
            kwargs["tools"] = [tool.to_openai_schema() for tool in tools]
            kwargs["tool_choice"] = self._build_tool_choice(tools, tool_mode)
            if tool_mode == "any":
                kwargs["parallel_tool_calls"] = False
        extra_body = self._build_disable_thinking_extra_body()
        if extra_body is not None:
            kwargs["extra_body"] = extra_body

        completion = self._request_completion(kwargs, active_deadline)

        if not completion.choices:
            raise LLMInvalidResponseError(self.provider, "OpenAI trả về choices rỗng")

        usage = LLMTokenUsage()
        if completion.usage is not None:
            usage = LLMTokenUsage(
                prompt_tokens=int(completion.usage.prompt_tokens or 0),
                output_tokens=int(completion.usage.completion_tokens or 0),
                total_tokens=int(completion.usage.total_tokens or 0),
            )

        message = completion.choices[0].message
        tool_calls: list[LLMToolCall] = []
        if message.tool_calls:
            for tc in message.tool_calls:
                try:
                    parsed_args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    parsed_args = {}
                if not isinstance(parsed_args, dict):
                    parsed_args = {}
                tool_calls.append(
                    LLMToolCall(
                        call_id=tc.id,
                        name=tc.function.name,
                        arguments=parsed_args,
                    )
                )

        model_extra = getattr(message, "model_extra", None)
        reasoning_content = (
            model_extra.get("reasoning_content")
            if isinstance(model_extra, dict)
            else None
        )
        raw_model_content = (
            {"reasoning_content": reasoning_content}
            if isinstance(reasoning_content, str) and reasoning_content
            else None
        )

        return LLMTurnResult(
            provider=self.provider,
            model=self.model,
            text=(message.content or "").strip(),
            tool_calls=tool_calls,
            usage=usage,
            latency_ms=round((time.monotonic() - turn_started) * 1000.0, 2),
            raw_model_content=raw_model_content,
        )

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


def create_llm_client(
    app_settings: Settings | None = None,
    *,
    provider: LLMProviderName | None = None,
    model: str | None = None,
    api_key: str | None = None,
    timeout_seconds: float | None = None,
    max_output_tokens: int | None = None,
    temperature: float | None = None,
    base_url: str | None = None,
    disable_thinking: bool | None = None,
) -> BaseLLMClient:
    """Khởi tạo LLM Client đúng provider (gemini/openai) từ backend/.env với timeout <= 5.0s."""
    cfg = app_settings or settings
    target_provider: LLMProviderName = provider or cfg.LLM_PROVIDER
    resolved_model = (model or cfg.resolve_llm_model(target_provider)).strip()
    resolved_api_key = (
        cfg.resolve_llm_api_key(target_provider) if api_key is None else api_key.strip()
    )
    allow_extended = (
        timeout_seconds is None
        and cfg.APP_ENV != "production"
        and cfg.LLM_DEV_GATEWAY_TIMEOUT_SECONDS is not None
    )
    resolved_timeout = (
        cfg.effective_llm_timeout_seconds if timeout_seconds is None else float(timeout_seconds)
    )
    resolved_max_tokens = (
        cfg.LLM_MAX_OUTPUT_TOKENS if max_output_tokens is None else int(max_output_tokens)
    )
    resolved_temperature = (
        cfg.LLM_TEMPERATURE if temperature is None else float(temperature)
    )
    resolved_disable_thinking = (
        cfg.OPENAI_DISABLE_THINKING if disable_thinking is None else bool(disable_thinking)
    )

    if target_provider == "gemini":
        return GeminiKeepAliveLLMClient(
            api_key=resolved_api_key,
            model=resolved_model,
            timeout_seconds=resolved_timeout,
            max_output_tokens=resolved_max_tokens,
            temperature=resolved_temperature,
            base_url=(base_url or cfg.GEMINI_API_BASE_URL).strip(),
            allow_extended_timeout=allow_extended,
        )
    if target_provider == "openai":
        return OpenAILLMClient(
            api_key=resolved_api_key,
            model=resolved_model,
            timeout_seconds=resolved_timeout,
            max_output_tokens=resolved_max_tokens,
            temperature=resolved_temperature,
            base_url=base_url if base_url is not None else cfg.OPENAI_API_BASE_URL,
            disable_thinking=resolved_disable_thinking,
            reuse_connection_pool=True,
            allow_extended_timeout=allow_extended,
        )
    raise ValueError(f"LLM provider không được hỗ trợ: {target_provider}")
