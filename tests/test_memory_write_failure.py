"""A failed vector store write must leave the channel memory position where it was."""
from types import SimpleNamespace
from typing import Any, AsyncIterator, Dict, List, Tuple
from unittest.mock import AsyncMock

import discord
import pytest

from cogs.memory.services import message_tracker, vectorization_service
from cogs.memory.services.event_summarization_service import EventSummary
from cogs.memory.services.message_tracker import MessageTracker


class _Channel(discord.TextChannel):
    """Minimal text channel holding one start message and one newer message."""

    def __init__(self) -> None:
        self.id = 1

    async def fetch_message(self, message_id: int) -> Any:
        """Returns the stored start message."""
        return SimpleNamespace(id=message_id, created_at=discord.utils.snowflake_time(message_id))

    async def history(self, **_: Any) -> AsyncIterator[Any]:
        """Yields the single message newer than the start message."""
        yield SimpleNamespace(id=200)


class _Storage:
    """In-memory channel state that records every write."""

    def __init__(self) -> None:
        self.writes: List[Dict[str, Any]] = []

    async def get_channel_memory_state(self, channel_id: int) -> Dict[str, Any]:
        """Returns a state that starts at message 100."""
        return {"start_message_id": 100, "message_count": 5, "last_summary_text": ""}

    async def update_channel_memory_state(self, **state: Any) -> None:
        """Records a state write."""
        self.writes.append(state)


def _summary() -> EventSummary:
    """Builds one event summary covering messages 100 to 200."""
    metadata = SimpleNamespace(
        start_message_id=100, end_message_id=200, guild_id=9, channel_id=1, user_ids=[7],
        start_timestamp=0.0, end_timestamp=1.0, reaction_list=[], event_type="conversation",
    )
    return SimpleNamespace(metadata=metadata, query_key="key", query_value="value", query_keywords=[])


async def _run_pass(
    monkeypatch: pytest.MonkeyPatch, add_memories: AsyncMock
) -> Tuple[_Storage, AsyncMock]:
    """Runs one memory pass with a stubbed LLM summary and the given store write."""
    summarizer = SimpleNamespace(summarize_events=AsyncMock(return_value=[_summary()]))
    monkeypatch.setattr(message_tracker, "EventSummarizationService", lambda *_: summarizer)
    report_error = AsyncMock()
    monkeypatch.setattr(message_tracker.func, "report_error", report_error)
    monkeypatch.setattr(vectorization_service.func, "report_error", report_error)
    bot = SimpleNamespace(vector_manager=SimpleNamespace(store=SimpleNamespace(add_memories=add_memories)))
    storage = _Storage()
    settings = SimpleNamespace(processing_concurrency=1, message_threshold=100)
    await MessageTracker(bot, storage, settings)._process_channel_memory(_Channel())
    return storage, report_error


@pytest.mark.asyncio
async def test_failed_write_keeps_memory_position_and_reports(monkeypatch: pytest.MonkeyPatch) -> None:
    """An embedding outage must not advance past the unsaved messages."""
    storage, report_error = await _run_pass(monkeypatch, AsyncMock(side_effect=ConnectionError("refused")))

    assert storage.writes == []
    report_error.assert_awaited_once()
    assert isinstance(report_error.await_args.args[0], ConnectionError)


@pytest.mark.asyncio
async def test_successful_write_advances_memory_position(monkeypatch: pytest.MonkeyPatch) -> None:
    """A saved pass moves the start message forward."""
    storage, report_error = await _run_pass(monkeypatch, AsyncMock())

    assert [write["start_message_id"] for write in storage.writes] == [200]
    report_error.assert_not_awaited()
