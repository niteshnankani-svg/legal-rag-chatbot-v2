from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from legal_rag.retrieval.rewrite import Act, SearchPlan, drop_added_numbers, rewrite


class FakeClient:
    """Stands in for anthropic.Anthropic(): returns a fixed tool call."""

    def __init__(self, tool_input: dict) -> None:
        self.tool_input = tool_input
        self.messages = self
        self.sent: dict = {}

    def create(self, **kwargs: object) -> SimpleNamespace:
        self.sent = kwargs
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.tool_input)])


def test_rewrite_returns_a_plan():
    client = FakeClient({"acts": ["BNS"], "legal_query": "cruelty to a married woman for dowry",
                         "sub_queries": []})
    plan = rewrite("pati aur saas dahej ke liye pareshan karte hain", client)
    assert plan.acts == [Act.BNS]
    assert plan.queries == ["cruelty to a married woman for dowry"]
    assert client.sent["tool_choice"] == {"type": "tool", "name": "search_plan"}


def test_section_numbers_the_user_did_not_write_are_removed():
    client = FakeClient({"acts": ["BNS"], "legal_query": "punishment for murder under section 103",
                         "sub_queries": ["is murder bailable section 103"]})
    plan = rewrite("what is the punishment for killing someone?", client)
    assert plan.legal_query == "punishment for murder under"
    assert plan.sub_queries == ["is murder bailable"]


def test_section_numbers_the_user_wrote_are_kept():
    assert drop_added_numbers("summary dismissal of appeal under Section 425",
                              "can an appeal be dismissed under Section 425?") == \
        "summary dismissal of appeal under Section 425"


def test_unknown_act_or_extra_field_is_rejected():
    with pytest.raises(ValidationError):
        SearchPlan.model_validate({"acts": ["IPC"], "legal_query": "theft"})
    with pytest.raises(ValidationError):
        SearchPlan.model_validate({"acts": [], "legal_query": "theft", "answer": "3 years"})
