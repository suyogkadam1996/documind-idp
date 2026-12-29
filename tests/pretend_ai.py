"""A pretend AI for the tests: free, fast and always the same."""

import json
from types import SimpleNamespace


class PretendAI:
    """Gives prepared answers and remembers the questions."""

    def __init__(self, *answers):
        self.answers, self.questions = list(answers), []
        self.chat = SimpleNamespace(completions=self)

    def create(self, **question):
        self.questions.append(json.loads(json.dumps(question)))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])
