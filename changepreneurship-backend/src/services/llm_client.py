import os
import time
import logging
from typing import Optional, Dict, Any, List
from urllib.parse import urlsplit

from src.utils.llm_audit_logger import LLMAuditLogger
from src.utils.llm_cache import LLMCache
from src.utils.operator_safety_stop import AI_PROVIDER, require_capability_enabled
from src.utils.production_config import is_production_environment
from src.services.ai_guardrails import AIGuardrails

logger = logging.getLogger(__name__)


def _ollama_generate_url(base_url: str) -> str:
    """Return the Ollama generate endpoint for an explicit HTTP(S) base URL."""
    if (
        not isinstance(base_url, str)
        or not base_url
        or base_url != base_url.strip()
        or "\\" in base_url
        or any(ord(char) < 0x20 for char in base_url)
    ):
        raise RuntimeError("OLLAMA_URL must be an HTTP(S) URL with a hostname")

    try:
        parsed = urlsplit(base_url)
        parsed.port
    except ValueError as exc:
        raise RuntimeError("OLLAMA_URL must be an HTTP(S) URL with a hostname") from exc
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            "OLLAMA_URL must use HTTP(S) without credentials, query, or fragment"
        )
    return f"{base_url.rstrip('/')}/api/generate"


class LLMClient:
    """
    Thin abstraction over multiple LLM providers. Keeps one public method: generate(prompt, system, options).
    Providers supported via env: LLM_PROVIDER=openai|azure-openai|anthropic|ollama|groq|gemini|mistral|mock
    Set LLM_PROVIDER_CHAIN=groq,gemini,mistral for automatic fallback between providers.
    """

    def __init__(self, provider: Optional[str] = None, model: Optional[str] = None):
        """
        provider/model: explicit per-instance overrides. When `provider` is passed,
        this instance is PINNED to that single provider and LLM_PROVIDER_CHAIN is
        ignored entirely — needed by callers that want N distinct provider clients
        (e.g. llm_consensus.py, ai_consensus.py) without mutating process-wide env
        vars, which would leak into other requests on the same worker.
        """
        self.provider = (provider or os.getenv("LLM_PROVIDER", "groq")).strip()
        self.model = (model or os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")).strip()
        self.timeout = int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
        self.fallback_timeout = int(os.getenv("LLM_FALLBACK_TIMEOUT_SECONDS", "10"))
        self.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "1200"))
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self.mistral_api_key = os.getenv("MISTRAL_API_KEY", "")
        self.azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
        self.azure_api_key = os.getenv("AZURE_OPENAI_API_KEY", "")
        self.azure_api_version = (
            os.getenv("AZURE_OPENAI_API_VERSION")
            or os.getenv("OPENAI_API_VERSION", "")
        ).strip()
        self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")

        # Use mock client if key is 'mock-' prefixed or provider is 'mock'
        if self.provider == "mock" or (self.api_key and self.api_key.startswith("mock-")):
            self.provider = "mock"

        # Build provider chain: an explicit `provider` argument pins this instance
        # to exactly that provider. Otherwise LLM_PROVIDER_CHAIN overrides the
        # single LLM_PROVIDER env var.
        if provider:
            self.provider_chain: List[str] = [self.provider]
        else:
            chain_env = os.getenv("LLM_PROVIDER_CHAIN", "").strip()
            if chain_env:
                self.provider_chain = [p.strip() for p in chain_env.split(",") if p.strip()]
            else:
                self.provider_chain = [self.provider]

        # Initialize audit logger and cache
        self.audit_logger = LLMAuditLogger()
        self.cache = LLMCache()

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        if "mock" in self.provider_chain and not self._mock_provider_allowed():
            logger.warning("[LLM] Mock provider blocked outside explicit non-production test helpers")
            return ""

        # Live providers need a user-bound pricing and credit reservation. This
        # generic client has no billing context, so only deterministic test
        # calls may use it; the metered insights route owns live provider use.
        if any(provider != "mock" for provider in self.provider_chain):
            logger.warning("[LLM] Unmetered provider call blocked")
            return ""

        # Check cache first (keyed on primary provider)
        primary = self.provider_chain[0] if self.provider_chain else self.provider
        cached_response = self.cache.get(primary, self.model, prompt, system)
        if cached_response:
            if not self._output_passes_guardrails(cached_response):
                return ""
            return cached_response

        # Log request
        request_id = self.audit_logger.log_request(
            provider=primary,
            model=self.model,
            prompt=prompt,
            system_message=system,
            options=options or {}
        )

        start_time = time.time()
        last_error_type: Optional[str] = None
        response = ""

        # Try each provider in chain
        for provider in self.provider_chain:
            try:
                logger.info(f"[LLM] Trying provider: {provider}")
                response = self._try_provider(provider, prompt, system, options)
                if response:
                    if not self._output_passes_guardrails(response):
                        latency_ms = int((time.time() - start_time) * 1000)
                        self.audit_logger.log_response(
                            request_id=request_id,
                            response_text="",
                            latency_ms=latency_ms,
                            error="AI_OUTPUT_BLOCKED",
                        )
                        return ""
                    # Cache only successful responses
                    self.cache.set(
                        provider=provider,
                        model=self.model,
                        prompt=prompt,
                        system=system,
                        response=response,
                        metadata={"request_id": request_id, "used_provider": provider}
                    )
                    latency_ms = int((time.time() - start_time) * 1000)
                    self.audit_logger.log_response(
                        request_id=request_id,
                        response_text=response,
                        latency_ms=latency_ms,
                        error=None
                    )
                    return response
            except Exception as exc:
                last_error_type = type(exc).__name__
                logger.warning(
                    "[LLM] Provider '%s' failed error_type=%s; trying next",
                    provider,
                    last_error_type,
                )
                continue

        # All providers failed
        error_msg = (
            f"All LLM providers failed ({last_error_type})"
            if last_error_type
            else "All LLM providers failed"
        )
        logger.error(
            "[LLM] All providers exhausted last_error_type=%s",
            last_error_type or "unknown",
        )
        latency_ms = int((time.time() - start_time) * 1000)
        self.audit_logger.log_response(
            request_id=request_id,
            response_text="",
            latency_ms=latency_ms,
            error=error_msg
        )
        return ""

    @staticmethod
    def _output_passes_guardrails(response: str) -> bool:
        """Reject flagged model output before it can enter cache or callers."""
        if not isinstance(response, str):
            logger.warning("[LLM] Non-text provider output blocked")
            return False
        passed, _flags = AIGuardrails().check_output(
            response,
            task_type="llm_client",
        )
        return passed

    def _try_provider(self, provider: str, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        if provider != "mock":
            require_capability_enabled(AI_PROVIDER)
        if provider == "mock":        return self._generate_mock(prompt, system, options)
        if provider == "groq":        return self._generate_groq(prompt, system, options)
        if provider == "gemini":      return self._generate_gemini(prompt, system, options)
        if provider == "mistral":     return self._generate_mistral(prompt, system, options)
        if provider == "openai":      return self._generate_openai(prompt, system, options)
        if provider == "azure-openai":return self._generate_azure_openai(prompt, system, options)
        if provider == "anthropic":   return self._generate_anthropic(prompt, system, options)
        if provider == "ollama":      return self._generate_ollama(prompt, system, options)
        raise ValueError(f"Unsupported LLM provider: {provider}")

    @staticmethod
    def _mock_provider_allowed() -> bool:
        return (
            not is_production_environment()
            and os.getenv("ENABLE_TEST_HELPERS", "false").lower() in {"1", "true", "yes"}
        )

    def get_provider_status(self) -> dict:
        """Return redacted configuration status without contacting providers."""
        statuses = {provider: self._provider_is_configured(provider) for provider in self.provider_chain}
        active = next((p for p, ok in statuses.items() if ok), None)
        return {"providers": statuses, "active_provider": active}

    def _provider_is_configured(self, provider: str) -> bool:
        if provider == "mock":
            return self._mock_provider_allowed()
        if provider == "groq":
            return bool(self.groq_api_key)
        if provider == "gemini":
            return bool(self.gemini_api_key)
        if provider == "mistral":
            return bool(self.mistral_api_key)
        if provider == "openai":
            return bool(self.api_key or self.openai_api_key)
        if provider == "azure-openai":
            return bool(
                self.azure_endpoint and self.azure_api_key and self.azure_api_version
            )
        if provider == "anthropic":
            return bool(self.api_key or self.anthropic_api_key)
        if provider == "ollama":
            return bool(self.ollama_url)
        return False

    def _generate_mock(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        """Use mock client for testing without real API calls."""
        from .mock_llm_client import MockLLMClient
        mock = MockLLMClient()
        return mock.generate(prompt, system, options)

    def _generate_groq(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        """Use Groq's ultra-fast inference API with Llama 3.1 70B."""
        try:
            from groq import Groq
        except Exception:
            raise RuntimeError("Groq client not installed. Add 'groq' to requirements.txt.")
        
        if not self.groq_api_key:
            raise RuntimeError("Missing GROQ_API_KEY environment variable")
        
        client = Groq(api_key=self.groq_api_key)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        
        temperature = (options or {}).get("temperature", self.temperature)
        max_tokens = (options or {}).get("max_tokens", self.max_tokens)
        
        start = time.time()
        resp = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if time.time() - start > self.timeout:
            raise TimeoutError("LLM request exceeded timeout")
        return (resp.choices[0].message.content or "").strip()

    # Provider implementations are minimal and import lazily to avoid hard deps
    def _sdk_timeout(self) -> float:
        """Bound SDK I/O; this is not a whole-operation monotonic deadline."""
        if type(self.timeout) is not int or self.timeout <= 0:
            raise RuntimeError("LLM_TIMEOUT_SECONDS must be a positive integer")
        return float(self.timeout)

    def _generate_openai(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("OpenAI client not installed. Add 'openai' to requirements.txt.") from exc
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        temperature = (options or {}).get("temperature", self.temperature)
        max_tokens = (options or {}).get("max_tokens", self.max_tokens)
        with OpenAI(
            api_key=self.api_key or self.openai_api_key or None,
            timeout=self._sdk_timeout(),
            max_retries=0,
        ) as client:
            resp = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return (resp.choices[0].message.content or "").strip()

    def _generate_azure_openai(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        try:
            from openai import AzureOpenAI
        except ImportError as exc:
            raise RuntimeError("Azure OpenAI client not installed. Add 'openai' to requirements.txt.") from exc
        if not self.azure_endpoint or not self.azure_api_key or not self.azure_api_version:
            raise RuntimeError(
                "Missing Azure OpenAI env: AZURE_OPENAI_ENDPOINT, "
                "AZURE_OPENAI_API_KEY, AZURE_OPENAI_API_VERSION (or OPENAI_API_VERSION)"
            )
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        temperature = (options or {}).get("temperature", self.temperature)
        max_tokens = (options or {}).get("max_tokens", self.max_tokens)
        with AzureOpenAI(
            api_key=self.azure_api_key,
            azure_endpoint=self.azure_endpoint,
            api_version=self.azure_api_version,
            timeout=self._sdk_timeout(),
            max_retries=0,
        ) as client:
            resp = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return (resp.choices[0].message.content or "").strip()

    def _generate_anthropic(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        try:
            import anthropic
        except ImportError as exc:
            raise RuntimeError("Anthropic client not installed. Add 'anthropic' to requirements.txt.") from exc
        if (
            any(name in (options or {}) for name in ("temperature", "top_p", "top_k"))
            or "LLM_TEMPERATURE" in os.environ
        ):
            raise RuntimeError(
                "Anthropic SDK 1.x does not support sampling options or "
                "LLM_TEMPERATURE; remove the explicit setting for this provider"
            )
        max_tokens = (options or {}).get("max_tokens", self.max_tokens)
        sys_msg = system or ""
        with anthropic.Anthropic(
            api_key=self.api_key or self.anthropic_api_key or None,
            timeout=self._sdk_timeout(),
            max_retries=0,
            open_telemetry=False,
        ) as client:
            resp = client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=sys_msg,
                messages=[{"role": "user", "content": prompt}],
            )
            # Never expose reasoning/tool blocks as founder-facing text.
            parts = resp.content or []
            return "\n".join(p.text for p in parts if p.type == "text").strip()

    def _generate_ollama(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        import json
        import urllib.request

        payload = {
            "model": self.model,
            "prompt": (system + "\n\n" if system else "") + prompt,
            "options": {
                "temperature": (options or {}).get("temperature", self.temperature),
            },
            "stream": False,
        }
        req = urllib.request.Request(
            url=_ollama_generate_url(self.ollama_url),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # The URL is constrained above to an explicit HTTP(S) origin.
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # nosec B310
            data = json.loads(resp.read().decode("utf-8"))
            return (data.get("response") or "").strip()

    def _generate_gemini(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        """Google Gemini Flash — free tier (1500 req/day). No extra libraries needed."""
        import json
        import urllib.request
        import urllib.error

        key = self.gemini_api_key
        if not key:
            raise RuntimeError("Missing GEMINI_API_KEY")

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-1.5-flash:generateContent?key={key}"
        )
        combined = f"{system}\n\n{prompt}" if system else prompt
        payload = json.dumps({
            "contents": [{"parts": [{"text": combined}]}],
            "generationConfig": {
                "temperature": (options or {}).get("temperature", self.temperature),
                "maxOutputTokens": (options or {}).get("max_tokens", self.max_tokens),
            },
        }).encode()
        req = urllib.request.Request(
            url, data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.fallback_timeout) as resp:
                data = json.loads(resp.read().decode())
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini HTTP {e.code}: {body[:200]}")

    def _generate_mistral(self, prompt: str, system: Optional[str], options: Optional[Dict[str, Any]]) -> str:
        """Mistral free tier — open-mistral-7b. No extra libraries needed."""
        import json
        import urllib.request
        import urllib.error

        key = self.mistral_api_key
        if not key:
            raise RuntimeError("Missing MISTRAL_API_KEY")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = json.dumps({
            "model": "open-mistral-7b",
            "messages": messages,
            "max_tokens": (options or {}).get("max_tokens", self.max_tokens),
            "temperature": (options or {}).get("temperature", self.temperature),
        }).encode()
        req = urllib.request.Request(
            "https://api.mistral.ai/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.fallback_timeout) as resp:
                data = json.loads(resp.read().decode())
            return data["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Mistral HTTP {e.code}: {body[:200]}")
