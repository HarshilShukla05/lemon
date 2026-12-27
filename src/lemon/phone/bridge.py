"""LiveKit expects a language model. This gives it the core instead, so LiveKit never knows what is behind it."""

from collections.abc import Callable
from typing import Any

from livekit.agents import APIConnectOptions, llm, utils

from ..core import Action, Do, Say, Session


class CoreModel(llm.LLM):
    def __init__(self, session: Session, do: Callable[[Action], None]) -> None:
        super().__init__()
        self._core, self._do = session, do

    @property
    def model(self) -> str:
        return "lemon-core"

    @property
    def provider(self) -> str:
        return "local"

    def chat(
        self,
        *,
        chat_ctx: llm.ChatContext,
        tools: list[llm.Tool] | None = None,
        conn_options: APIConnectOptions | None = None,
        **_: Any,
    ) -> llm.LLMStream:
        # A turn is heard once, so a failed answer is not tried again.
        return _Answer(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=APIConnectOptions(max_retry=0))


class _Answer(llm.LLMStream):
    _llm: CoreModel

    async def _run(self) -> None:
        heard = next((m.text_content for m in reversed(self._chat_ctx.messages()) if m.role == "user"), None)
        if not heard:
            return
        id = utils.shortuuid()
        async for step in self._llm._core.hear(heard):
            if isinstance(step, Say):
                # The space ends the sentence, so the voice starts on it before the next one is ready.
                delta = llm.ChoiceDelta(role="assistant", content=f"{step.text} ")
                self._event_ch.send_nowait(llm.ChatChunk(id=id, delta=delta))
            elif isinstance(step, Do):
                self._llm._do(step.action)
