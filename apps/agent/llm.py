"""لایه انتزاعی LLM — Mock و OpenAI-سازگار (GLM/Z.ai، DeepSeek، OpenAI، Ollama محلی…).

مقاوم‌سازی:
- retry خودکار روی خطای شبکه/تایم‌اوت/5xx
- پشتیبانی «تفکر» مدل‌های reasoning (مثل GLM) با LLM_EXTRA_BODY
- سقف طول پاسخ با LLM_MAX_TOKENS؛ اگر مدل به سقف خورد، یک بار خودکار ادامه می‌گیرد
  تا پاسخ وسط جمله قطع نشود (finish_reason=length → continuation)
- استخراج امن پاسخ از انواع ساختار خروجی (content / reasoning_content)
- خطای LLMError — فراخوان‌ها خودشان fallback دارند و چت هرگز نمی‌شکند
"""
import json
import os
import time

import httpx


class LLMError(Exception):
    """خطای ارتباط/پاسخ LLM."""


class BaseProvider:
    is_mock = False
    name = "base"

    def chat(self, system: str, messages, temperature: float = 0.2, json_mode: bool = False) -> str:
        """messages: لیست تاپل‌های (role, content) با role در {user, assistant}."""
        raise NotImplementedError


class OpenAICompatProvider(BaseProvider):
    name = "openai_compat"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 90, retries: int = 2, max_tokens: int = 4096):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.retries = retries
        # سقف طول پاسخ (توکن). پیش‌فرض 4096؛ با مدل تفکری (thinking) بالاتر ببرید،
        # چون بخشی از این بودجه صرف reasoning می‌شود — مثلا LLM_MAX_TOKENS=8192
        self.max_tokens = max_tokens
        # پارامترهای اضافه دلخواه — برای فعال‌کردن تفکر GLM:
        #   LLM_EXTRA_BODY={"thinking": {"type": "enabled"}}
        self.extra_body = {}
        raw = os.getenv("LLM_EXTRA_BODY", "").strip()
        if raw:
            try:
                self.extra_body = json.loads(raw)
            except ValueError:
                raise LLMError("LLM_EXTRA_BODY باید JSON معتبر باشد، مثلا: {\"thinking\": {\"type\": \"enabled\"}}")

    def chat(self, system, messages, temperature=0.2, json_mode=False):
        base_msgs = [{"role": "system", "content": system}] + [
            {"role": r, "content": c} for r, c in messages
        ]

        def build_payload(extra_msgs=None):
            payload = {
                "model": self.model,
                "temperature": temperature,
                "messages": base_msgs + extra_msgs if extra_msgs else base_msgs,
            }
            if self.max_tokens and self.max_tokens > 0:
                payload["max_tokens"] = self.max_tokens
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            payload.update(self.extra_body)
            return payload

        def call_once(payload):
            last_err = None
            for attempt in range(1, self.retries + 2):
                try:
                    resp = httpx.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        timeout=self.timeout,
                    )
                    if resp.status_code >= 500:
                        raise LLMError(f"HTTP {resp.status_code}")
                    resp.raise_for_status()
                    data = resp.json()
                    return self._extract(data), self._finish_reason(data)
                except (httpx.TimeoutException, httpx.HTTPError, LLMError, ValueError, KeyError) as exc:
                    last_err = exc
                    if attempt <= self.retries:
                        time.sleep(0.8 * attempt)  # backoff کوتاه
            raise LLMError(f"پاسخ از مدل دریافت نشد ({type(last_err).__name__}: {last_err})")

        text, finish = call_once(build_payload())

        # ضدقطع‌شدن: اگر مدل به سقف max_tokens خورد (finish_reason=length)،
        # یک بار با همان زمینه «ادامه بده» می‌پرسیم و متن را می‌چسبانیم.
        # برای پاسخ JSON ادامه نمی‌گیریم (ساختار می‌شکند؛ فراخوان خودش retry دارد).
        if finish == "length" and not json_mode:
            try:
                cont_payload = build_payload([
                    {"role": "assistant", "content": text},
                    {"role": "user", "content":
                        "پاسخ قبلی‌ات ناقص ماند. دقیقاً از همان‌جا که قطع شد ادامه بده؛ "
                        "هیچ‌چیز را تکرار نکن و مقدمه/توضیح اضافه نچسبان."},
                ])
                more, _ = call_once(cont_payload)
                if more:
                    sep = "" if text.endswith("\n") else " "
                    text = text.rstrip() + sep + more.lstrip()
            except LLMError:
                pass  # ادامه نگرفتیم؛ همان متن فعلی را می‌دهیم (بهتر از خطا)
        return text

    @staticmethod
    def _finish_reason(data) -> str:
        """دلیل پایان تولید مدل — length یعنی به سقف توکن خورده و متن ناقص است."""
        return (data.get("choices") or [{}])[0].get("finish_reason") or ""

    @staticmethod
    def _extract(data) -> str:
        """استخراج متن پاسخ؛ reasoning-modelها گاهی ساختار متفاوت دارند."""
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = (msg.get("content") or "").strip()
        if content:
            return content
        # برخی سرویس‌ها فقط reasoning_content می‌دهند
        reasoning = (msg.get("reasoning_content") or "").strip()
        if reasoning:
            return reasoning
        # fallback: متن در delta
        delta = ((choice.get("delta") or {}).get("content") or "").strip()
        if delta:
            return delta
        raise ValueError("ساختار پاسخ مدل قابل خواندن نبود")


class MockProvider(BaseProvider):
    """برای تست کل خط لوله بدون کلید API — فلوها در حالت mock جواب اسکریپتی می‌سازند."""

    is_mock = True
    name = "mock"

    def chat(self, system, messages, temperature=0.2, json_mode=False):
        return "(پاسخ Mock)"


_provider = None


def get_provider() -> BaseProvider:
    """ساخت یک‌باره provider و کش آن (در تست‌ها می‌توان _provider را دستی عوض کرد)."""
    global _provider
    if _provider is not None:
        return _provider
    kind = os.getenv("LLM_PROVIDER", "openai_compat").lower()
    if kind == "mock":
        _provider = MockProvider()
        return _provider
    api_key = os.getenv("LLM_API_KEY", "")
    if not api_key:
        # کلید ست نشده → به‌جای خطا، حالت تستی Mock
        _provider = MockProvider()
        return _provider
    _provider = OpenAICompatProvider(
        os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1"),
        api_key,
        os.getenv("LLM_MODEL", "deepseek-chat"),
        timeout=int(os.getenv("LLM_TIMEOUT", "90")),
        retries=int(os.getenv("LLM_RETRIES", "2")),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
    )
    return _provider
