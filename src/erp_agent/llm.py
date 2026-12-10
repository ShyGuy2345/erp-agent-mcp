"""Model providers. Each one turns a chat history plus tool definitions into a reply.

A reply is {"content": str, "tool_calls": [{"name": str, "arguments": dict}], "tokens": int}.
Only the standard library is used, so there is nothing extra to install.
"""
import json
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    pass


class OllamaProvider:
    def __init__(self, model: str = "llama3.2:3b", host: str = "http://localhost:11434", timeout: float = 300):
        self.model, self.host, self.timeout = model, host.rstrip("/"), timeout

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        body = json.dumps({"model": self.model, "messages": messages, "tools": tools, "stream": False,
                           "options": {"temperature": 0}}).encode()
        req = urllib.request.Request(f"{self.host}/api/chat", data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.load(r)
        except urllib.error.URLError as e:
            raise LLMError(f"Could not reach Ollama at {self.host}. Is it running? ({e.reason})") from e
        msg = data.get("message", {})
        calls = []
        for c in msg.get("tool_calls") or []:
            fn = c.get("function", {})
            args = fn.get("arguments") or {}
            if isinstance(args, str):  # some models return the arguments as a JSON string
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            calls.append({"name": fn.get("name", ""), "arguments": args})
        return {"content": msg.get("content") or "", "tool_calls": calls,
                "tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0)}


class ScriptedProvider:
    """Replays a fixed list of replies. Used by the tests so they need no model."""

    def __init__(self, replies: list[dict]):
        self.replies, self.calls = list(replies), []

    def chat(self, messages, tools):
        self.calls.append(json.loads(json.dumps(messages)))
        if not self.replies:
            raise LLMError("ScriptedProvider ran out of replies")
        r = self.replies.pop(0)
        return {"content": r.get("content", ""), "tool_calls": r.get("tool_calls", []), "tokens": r.get("tokens", 0)}
