"""An AI that reads every example of the web app perfectly."""

from pretend_ai import PretendAI
from right_answers import CLAIMS, PERFECT, perfect, perfect_claim
from test_exam import BY_FILE, PerfectAI


def stand_in(file: str):
    if file in BY_FILE:
        return PerfectAI(BY_FILE[file])
    if file in CLAIMS:
        return PretendAI(*perfect_claim(file))
    if file in PERFECT:
        return _Reader({"kind": "contract" if "term" in PERFECT[file] else "invoice"}, perfect(file))
    raise AssertionError(f"The AI was asked about {file}, but it should not be needed.")


class _Reader(PretendAI):
    """Some documents need the question "what is this?" first, others don't."""

    def __init__(self, kind: dict, fields: dict):
        super().__init__()
        self.kind, self.fields = kind, fields

    def create(self, messages, **more):
        self.answers = [self.kind if messages[0]["content"].startswith("What kind") else self.fields]
        return super().create(messages=messages, **more)
