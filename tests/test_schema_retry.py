import pytest
from pydantic import BaseModel

from _fakes import QueueClient
from qa_agent_pipeline.agents.base import Agent, AgentOutputError, extract_json


class Tiny(BaseModel):
    value: int


def _agent() -> Agent:
    return Agent(name="tiny", model="claude-haiku-5-5", rules="rules", schema=Tiny)


def test_valid_first_try_no_retry():
    client = QueueClient(['{"value": 5}'])
    out = _agent().run(client, user_message="x")
    assert out.value == 5
    assert len(client.calls) == 1


def test_one_retry_then_success():
    client = QueueClient(["not json at all", '{"value": 7}'])
    out = _agent().run(client, user_message="x")
    assert out.value == 7
    assert len(client.calls) == 2  # one retry


def test_two_failures_raise_clean_error():
    client = QueueClient(["nope", "still nope"])
    with pytest.raises(AgentOutputError):
        _agent().run(client, user_message="x")
    assert len(client.calls) == 2  # exactly one retry, then give up


def test_extract_json_tolerates_fences_and_prose():
    assert extract_json('Here you go:\n```json\n{"value": 1}\n```') == '{"value": 1}'
    with pytest.raises(ValueError):
        extract_json("no object here")
