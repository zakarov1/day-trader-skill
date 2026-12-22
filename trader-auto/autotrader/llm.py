"""Optional LLM access for the desk, through the official Anthropic SDK.

Used only when the `anthropic` package is installed AND credentials are
available (ANTHROPIC_API_KEY, or an `ant auth login` profile). Without them
the desk runs its rules-only version, so nothing here is required.
"""

import os

DEFAULT_MODEL = "claude-opus-5-5"
WEB_SEARCH = {"type": "web_search_20260318", "name": "web_search", "max_uses": 4}


def available():
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("TRADER_AUTO_LLM") == "profile")


class Desk:
    def __init__(self, model=None, effort="low"):
        import anthropic
        self.anthropic = anthropic
        self.client = anthropic.Anthropic(max_retries=2, timeout=300.0)
        self.model = model or os.environ.get("DESK_MODEL") or DEFAULT_MODEL
        self.effort = effort
        self.cost_tokens = {"input": 0, "output": 0, "searches": 0}

    def ask(self, system, chat, search=False):
        kw = {}
        if search:
            kw["tools"] = [WEB_SEARCH]
        try:
            r = self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": chat}],
                output_config={"effort": self.effort},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                **kw)
        except self.anthropic.RateLimitError:
            return "ERROR: rate limited, no answer this round."
        except self.anthropic.APIStatusError as exc:
            return "ERROR: API %s: %s" % (exc.status_code, exc.message)
        except self.anthropic.APIConnectionError:
            return "ERROR: could not reach the API."
        u = r.usage
        self.cost_tokens["input"] += getattr(u, "input_tokens", 0) or 0
        self.cost_tokens["output"] += getattr(u, "output_tokens", 0) or 0
        stu = getattr(u, "server_tool_use", None)
        if stu is not None:
            self.cost_tokens["searches"] += getattr(stu, "web_search_requests", 0) or 0
        if r.stop_reason == "refusal":
            return "ERROR: the model declined this round."
        return "\n".join(b.text for b in r.content if b.type == "text").strip()
