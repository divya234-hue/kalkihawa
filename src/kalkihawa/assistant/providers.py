"""The LLM provider interface.

A provider gets the conversation so far plus the tool descriptions, and answers with EITHER tool calls OR a
final text. A real provider (any tool-calling LLM API) is a small class with the same `reply` method; its key
goes in .env (LLM_API_KEY), never in code. The real one is GeminiProvider (gemini.py), local only for now.

FakeProvider plays back a script, so tests can make the "LLM" behave well or badly (invent a number, call the
air safe, give medicine advice, ask for a tool that does not exist, fail completely).
"""
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    name: str
    arguments: dict
    id: str = ""          # the provider's own id for this call, sent back with the tool result (if it has one)


@dataclass
class ProviderReply:
    tool_calls: list = field(default_factory=list)   # list[ToolCall]; empty means this is the final answer
    text: str = ""
    raw: object = None    # the provider's own form of this turn, sent back to it unchanged in the next request


class ProviderError(Exception):
    """The LLM could not be used (down, timeout, bad key, ...). The assistant then answers without it."""


class Provider:
    """Interface. `messages` is a list of dicts:
    {"role": "system" | "user", "content": text}
    {"role": "assistant", "tool_calls": [ToolCall, ...], "raw": ProviderReply.raw}   the LLM asked for tools
    {"role": "tool", "name": tool name, "id": call id, "content": result dict}       one tool result
    """

    def reply(self, messages: list, tools: list, force_tool: bool = False) -> ProviderReply:  # pragma: no cover
        """force_tool: the LLM must answer with a tool call this turn (not with text)."""
        raise NotImplementedError


class FakeProvider(Provider):
    """Returns the scripted replies in order. `script` items are ProviderReply objects, or the string "error"
    to raise ProviderError at that step. It also records what it was sent, for tests."""

    def __init__(self, script: list):
        self._script = list(script)
        self.seen = []
        self.forced = []

    def reply(self, messages: list, tools: list, force_tool: bool = False) -> ProviderReply:
        self.seen.append([dict(m) for m in messages])
        self.forced.append(force_tool)
        if not self._script:
            raise ProviderError("fake provider has no more replies")
        step = self._script.pop(0)
        if step == "error":
            raise ProviderError("fake provider is down")
        return step


class NoProvider(Provider):
    """Used while the assistant is switched off or no provider is chosen: every call fails, so the assistant
    always uses its own fixed answers."""

    def reply(self, messages: list, tools: list, force_tool: bool = False) -> ProviderReply:
        raise ProviderError("no LLM provider configured")
