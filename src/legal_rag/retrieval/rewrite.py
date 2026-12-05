"""Query rewriting (Step 11, measured in Step 10): turn a user's question into
a search plan before searching.

What: a small LLM reads the question ("pati aur saas dahej ke liye pareshan
      karte hain") and returns a SearchPlan: which Acts to search, the
      question in the law's own English words ("cruelty to a married woman by
      her husband or his relatives for dowry"), and sub-questions when it asks
      two things at once.
Why: people do not use the law's words. On the 24 plain-language goldens,
     search found the right section in the top 10 for 46% (BM25) to 88%
     (Arctic); Hinglish was worst. The rewrite bridges that gap.
Rules: the LLM never adds section numbers (it could guess wrong, and a number
       in the query would decide the search); any it adds are removed in code.
Fails: raises if the LLM reply does not fit SearchPlan (Pydantic).
"""
import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

MODEL = "claude-haiku-5-5"

SYSTEM = """You prepare search queries for a search engine over four Indian laws:
- BNS: Bharatiya Nyaya Sanhita, 2023 (crimes and punishments; replaced the IPC)
- BNSS: Bharatiya Nagarik Suraksha Sanhita, 2023 (police, FIR, arrest, bail, trial, \
maintenance; replaced the CrPC)
- BSA: Bharatiya Sakshya Adhiniyam, 2023 (evidence, proof, witnesses, documents, \
electronic records; replaced the Evidence Act)
- DPDP: Digital Personal Data Protection Act, 2023 (personal data, consent, data \
fiduciaries, children's data, penalties)

The user may write in English, Hindi or Hinglish, in everyday words.
Return a search plan:
- acts: the Acts likely to hold the answer. Give one Act when clear, more when the \
question spans several, none when unsure.
- legal_query: the question restated in plain English using the words a statute \
would use (e.g. "chain snatched" -> "snatching, theft by suddenly seizing property"; \
"dahej ke liye pareshan" -> "cruelty to a married woman by husband or his \
relatives for dowry"). Keep every fact from the question. Do not answer it.
- sub_queries: only if the question asks two or more different things, one \
legal_query-style query per thing; otherwise an empty list.
Never add section numbers, and never name the old laws' section numbers. Only keep \
a section number if the user wrote it."""


class Act(str, Enum):
    BNS = "BNS"
    BNSS = "BNSS"
    BSA = "BSA"
    DPDP = "DPDP"


class SearchPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    acts: list[Act] = []                       # empty = search all four
    legal_query: str = Field(min_length=3)     # the question in the law's words
    sub_queries: list[str] = []                # one per extra thing asked

    @property
    def queries(self) -> list[str]:
        """Every query to search with: the main one first."""
        return [self.legal_query, *self.sub_queries]


# Written by hand (not SearchPlan.model_json_schema()) so the LLM sees a small,
# flat schema with the allowed Act names spelled out.
TOOL: dict[str, Any] = {
    "name": "search_plan",
    "description": "Return the search plan for the user's question.",
    "input_schema": {
        "type": "object",
        "properties": {
            "acts": {"type": "array", "items": {"type": "string", "enum": [a.value for a in Act]}},
            "legal_query": {"type": "string"},
            "sub_queries": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["acts", "legal_query", "sub_queries"],
        "additionalProperties": False,
    },
}

SECTION_NUMBER = re.compile(r"\b(?:sections?|s\.)\s*\d+[A-Z]?(?:\(\w+\))*", re.IGNORECASE)


def drop_added_numbers(text: str, question: str) -> str:
    """Remove section numbers the LLM added that the user never wrote."""
    asked = {m.group().lower() for m in SECTION_NUMBER.finditer(question)}
    kept = SECTION_NUMBER.sub(lambda m: m.group() if m.group().lower() in asked else "", text)
    return re.sub(r"\s{2,}", " ", kept).strip()


def rewrite(question: str, client: Any = None) -> SearchPlan:
    """Ask the LLM for a SearchPlan. `client` is an anthropic.Anthropic();
    tests pass a fake one. No temperature: current models no longer take it,
    so repeatability comes from caching each question's plan (eval) instead."""
    if client is None:
        from anthropic import Anthropic

        client = Anthropic()                   # reads ANTHROPIC_API_KEY
    reply = client.messages.create(
        model=MODEL, max_tokens=400, system=SYSTEM,
        tools=[TOOL], tool_choice={"type": "tool", "name": "search_plan"},
        messages=[{"role": "user", "content": question}],
    )
    data = next(block.input for block in reply.content if block.type == "tool_use")
    plan = SearchPlan.model_validate(data)
    return plan.model_copy(update={
        "legal_query": drop_added_numbers(plan.legal_query, question),
        "sub_queries": [drop_added_numbers(q, question) for q in plan.sub_queries],
    })
