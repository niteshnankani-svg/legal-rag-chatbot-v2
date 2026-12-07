# locustfile.py: one fake user asks a question every few seconds
# locustfile.py: one fake user asks a random golden question every few seconds
import json
import random
from pathlib import Path

from locust import HttpUser, task, between

EVAL = Path(__file__).parents[2] / "data" / "eval"
QUESTIONS = [g["question"]
             for name in ("retriever_goldens.json", "plain_goldens.json")
             for g in json.loads((EVAL / name).read_text())]


class ChatUser(HttpUser):
    wait_time = between(2, 5)          # a real person pauses between questions

    @task
    def ask(self):
        self.client.post("/ask", json={"question": random.choice(QUESTIONS)},
                         timeout=120)
