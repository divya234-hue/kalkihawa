"""The LLM provider interface. No real provider is connected yet: the project owner will choose one.

A provider gets the conversation so far plus the tool descriptions, and answers with EITHER tool calls OR a
final text. A real provider (any tool-calling LLM API) is a small class with the same `reply` method; its key
would go in .env (LLM_API_KEY), never in code.

FakeProvider plays back a script, so tests can make the "LLM" behave well or badly (invent a number, call the
air safe, give medicine advice, ask for a tool that does not exist, fail completely).
"""
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    name: str
    arguments: dict


@dataclass
class ProviderReply:
    tool_calls: list = field(default_factory=list)   # list[ToolCall]; empty means this is the final answer
    text: str = ""


class ProviderError(Exception):
    """The LLM could not be used (down, timeout, bad key, ...). The assistant then answers without it."""


class Provider:
    """Interface. `messages` is a list of {"role": "user" | "assistant" | "tool", "content": ...}."""

    def reply(self, messages: list, tools: list) -> ProviderReply:  # pragma: no cover - interface only
        raise NotImplementedError


class FakeProvider(Provider):
    """Returns the scripted replies in order. `script` items are ProviderReply objects, or the string "error"
    to raise ProviderError at that step. It also records what it was sent, for tests."""

    def __init__(self, script: list):
        self._script = list(script)
        self.seen = []

    def reply(self, messages: list, tools: list) -> ProviderReply:
        self.seen.append([dict(m) for m in messages])
        if not self._script:
            raise ProviderError("fake provider has no more replies")
        step = self._script.pop(0)
        if step == "error":
            raise ProviderError("fake provider is down")
        return step


class NoProvider(Provider):
    """Used while the assistant is switched off or no provider is chosen: every call fails, so the assistant
    always uses its own fixed answers."""

    def reply(self, messages: list, tools: list) -> ProviderReply:
        raise ProviderError("no LLM provider configured")
