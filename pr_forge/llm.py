"""
Multi-provider LLM client with token usage tracking for PR Forge.
"""

from dataclasses import dataclass
import os
import time
from typing import Dict, Optional
import requests


@dataclass
class TokenUsage:
    """Cumulative token usage across an agent run."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    calls: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, prompt_toks: int, completion_toks: int) -> None:
        self.prompt_tokens += max(0, prompt_toks)
        self.completion_tokens += max(0, completion_toks)
        self.calls += 1


class UnifiedLLM:
    """Routes prompts to Gemini, Anthropic, OpenAI, OpenRouter, DeepSeek, NVIDIA, or Ollama."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 90,
    ):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.usage = TokenUsage()
        self.provider, self.model = self._resolve_provider_and_model(provider, model)
        self._resolve_api_key()

    def _resolve_provider_and_model(self, provider: Optional[str], model: Optional[str]) -> tuple:
        if provider:
            p = provider.lower()
            return p, model or self._default_model_for_provider(p)

        m = (model or "").lower()
        if "claude" in m:
            return "anthropic", model
        if any(x in m for x in ["gpt", "o1", "o3", "o4", "chatgpt"]):
            return "openai", model
        if "gemini" in m:
            return "gemini", model
        if "deepseek" in m:
            return "deepseek", model
        if "nemotron" in m or "nvidia" in m:
            return "nvidia", model

        # Auto-detect from explicit api_key prefix before falling back to env vars
        key = self.api_key or ""
        if key.startswith(("AIza", "AQ.")):
            return "gemini", model or "gemini-3-flash-preview"
        if key.startswith("sk-ant-"):
            return "anthropic", model or "claude-sonnet-4-20250514"
        if key.startswith("sk-or-"):
            return "openrouter", model or "anthropic/claude-sonnet-4"
        if key.startswith("sk-"):
            return "openai", model or "gpt-4o"

        env_defaults = [
            ("GEMINI_API_KEY", "gemini", "gemini-3-flash-preview"),
            ("ANTHROPIC_API_KEY", "anthropic", "claude-sonnet-4-20250514"),
            ("OPENAI_API_KEY", "openai", "gpt-4o"),
            ("OPENROUTER_API_KEY", "openrouter", "anthropic/claude-sonnet-4"),
            ("DEEPSEEK_API_KEY", "deepseek", "deepseek-chat"),
        ]
        for env_key, prov, default_m in env_defaults:
            if os.getenv(env_key):
                return prov, model or default_m

        return "gemini", model or "gemini-3-flash-preview"

    def _default_model_for_provider(self, provider: str) -> str:
        defaults: Dict[str, str] = {
            "gemini": "gemini-3-flash-preview",
            "openai": "gpt-4o",
            "anthropic": "claude-sonnet-4-20250514",
            "openrouter": "anthropic/claude-sonnet-4",
            "deepseek": "deepseek-chat",
            "nvidia": "nvidia/nemotron-4-340b-instruct",
            "ollama": "qwen2.5-coder:14b",
        }
        return defaults.get(provider, "gemini-3-flash-preview")

    def _resolve_api_key(self) -> None:
        if self.api_key:
            return
        key_map = {
            "gemini": "GEMINI_API_KEY",
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
            "deepseek": "DEEPSEEK_API_KEY",
            "nvidia": "NVIDIA_API_KEY",
        }
        env_var = key_map.get(self.provider)
        if env_var:
            self.api_key = os.getenv(env_var)

    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> str:
        if self.provider == "gemini":
            return self._call_gemini(prompt, system_instruction)
        if self.provider == "anthropic":
            return self._call_anthropic(prompt, system_instruction)
        return self._call_openai_compatible(prompt, system_instruction)

    def _record_estimated(self, prompt: str, system_instruction: Optional[str], response: str) -> None:
        in_chars = len(prompt) + len(system_instruction or "")
        self.usage.add(max(1, in_chars // 4), max(1, len(response) // 4))

    def _call_gemini(self, prompt: str, system_instruction: Optional[str]) -> str:
        models_to_try = list(dict.fromkeys([
            self.model,
            "gemini-3-flash-preview",
            "gemini-3.1-flash-lite",
            "gemini-3.1-pro-preview",
        ]))
        last_error: Optional[object] = None
        for model_name in models_to_try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={self.api_key}"
            payload: Dict[str, object] = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": 16384},
            }
            if system_instruction:
                payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

            for _ in range(2):
                try:
                    resp = requests.post(url, json=payload, timeout=self.timeout)
                    if resp.status_code == 200:
                        data = resp.json()
                        parts = (
                            data.get("candidates", [{}])[0]
                            .get("content", {})
                            .get("parts", [])
                        )
                        text = "\n".join(
                            p.get("text", "")
                            for p in parts
                            if not p.get("thought") and p.get("text")
                        ) or (parts[0].get("text", "") if parts else "")
                        meta = data.get("usageMetadata", {})
                        if meta:
                            self.usage.add(
                                int(meta.get("promptTokenCount", 0)),
                                int(meta.get("candidatesTokenCount", 0)),
                            )
                        else:
                            self._record_estimated(prompt, system_instruction, text)
                        return text
                    if resp.status_code in (429, 503):
                        time.sleep(2)
                        continue
                    last_error = f"{model_name} HTTP {resp.status_code}: {resp.text[:160]}"
                    break
                except Exception as exc:
                    last_error = exc
        raise RuntimeError(f"Gemini request failed: {last_error}")

    def _call_anthropic(self, prompt: str, system_instruction: Optional[str]) -> str:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key or "",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload: Dict[str, object] = {
            "model": self.model,
            "max_tokens": 16384,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_instruction:
            payload["system"] = system_instruction

        resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic HTTP {resp.status_code}: {resp.text[:160]}")
        data = resp.json()
        text = data.get("content", [{}])[0].get("text", "")
        usage = data.get("usage", {})
        if usage:
            self.usage.add(int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)))
        else:
            self._record_estimated(prompt, system_instruction, text)
        return text

    def _call_openai_compatible(self, prompt: str, system_instruction: Optional[str]) -> str:
        base_map = {
            "openai": "https://api.openai.com/v1",
            "openrouter": "https://openrouter.ai/api/v1",
            "deepseek": "https://api.deepseek.com/v1",
            "nvidia": "https://integrate.api.nvidia.com/v1",
            "ollama": "http://localhost:11434/v1",
        }
        base = (self.base_url or base_map.get(self.provider, "https://api.openai.com/v1")).rstrip("/")
        url = f"{base}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        resp = requests.post(
            url,
            headers=headers,
            json={"model": self.model, "messages": messages},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"{self.provider} HTTP {resp.status_code}: {resp.text[:160]}")
        data = resp.json()
        text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage = data.get("usage", {})
        if usage:
            self.usage.add(int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)))
        else:
            self._record_estimated(prompt, system_instruction, text)
        return text
