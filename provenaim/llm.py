"""Free-tier LLM access via the already-configured Groq connector.

The credential is never read from a file, env var, or argument: the
connector's dynamic-credential surrogate exchange attaches it to requests
to api.groq.com only, exactly as the connector's own helper does.

Google AI Studio's free tier is deliberately NOT used for candidate data:
its free-tier terms restrict it to public material, and a resume is
private. Job descriptions (public postings) plus resume content go only
through Groq here.
"""
import json
import sys
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")

BASE = "https://api.groq.com/openai/v1"
_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused")


def _call(path, payload=None):
    from dynamic_credentials import add_surrogate_to_request, read_json_response
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"User-Agent": _UA, "Accept": "application/json"}
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers,
                                 method="POST" if payload is not None else "GET")
    add_surrogate_to_request(req, "custom.groq", allowed_hosts=["api.groq.com"])
    opener = urllib.request.build_opener(_NoRedirect())
    with opener.open(req, timeout=120) as resp:
        return read_json_response(resp)


def list_models() -> list[str]:
    res = _call("/models")
    return [m.get("id") for m in res.get("data", [])]


def pick_model(preferred: str | None = None) -> str:
    models = list_models()
    for cand in [preferred, "openai/gpt-oss-120b", "openai/gpt-oss-20b",
                 "llama-3.3-70b-versatile", "qwen/qwen3.8-27b"]:
        if cand and cand in models:
            return cand
    chat = [m for m in models if m and "whisper" not in m]
    if not chat:
        raise RuntimeError("no chat model available on the Groq connector")
    return chat[0]


def chat(prompt: str, model: str | None = None, max_tokens: int = 3000) -> dict:
    model = model or pick_model()
    res = _call("/chat/completions", {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0,
    })
    choice = (res.get("choices") or [{}])[0]
    return {"model": res.get("model") or model,
            "text": (choice.get("message") or {}).get("content") or "",
            "usage": res.get("usage") or {}}
