import json
import tempfile
import unittest
from pathlib import Path

from sentient_ai import SentientAI


class FakeCompletions:
    def __init__(self):
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = kwargs["messages"][-1]["content"]
        if "personality" in kwargs["messages"][0].get("content", "").lower():
            text = "You are a pirate. Be helpful and concise."
        else:
            text = f"Reply to: {message}"

        class Message:
            content = text

        class Choice:
            message = Message()

        class Response:
            choices = [Choice()]

        return Response()


class FakeChat:
    def __init__(self):
        self.completions = FakeCompletions()


class FakeClient:
    def __init__(self):
        self.chat = FakeChat()


class SentientAIStateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.state_file = Path(self.directory.name) / "state.json"

    def tearDown(self):
        self.directory.cleanup()

    def make_ai(self):
        return SentientAI(state_file=self.state_file, client=FakeClient())

    def test_initial_state_persists(self):
        ai = self.make_ai()
        status = ai.get_status()
        self.assertTrue(self.state_file.exists())
        self.assertFalse(status["can_undo"])
        self.assertFalse(status["can_redo"])

        reloaded = self.make_ai()
        self.assertEqual(reloaded.personality, ai.personality)
        self.assertEqual(reloaded.memory, ai.memory)

    def test_chat_checkpoint_undo_redo(self):
        ai = self.make_ai()
        ai.think("Hello")
        first_personality = ai.personality
        first_memory = len(ai.memory)

        ai.modify_personality("Speak as a pirate")
        second_memory = len(ai.memory)
        self.assertNotEqual(ai.personality, first_personality)

        ai.undo()
        self.assertEqual(ai.personality, first_personality)
        self.assertLessEqual(len(ai.memory), second_memory)

        ai.redo()
        self.assertEqual(ai.personality, "You are a pirate. Be helpful and concise.")

    def test_new_change_discards_redo_branch(self):
        ai = self.make_ai()
        ai.think("one")
        ai.think("two")
        ai.undo()
        self.assertTrue(ai.get_status()["can_redo"])

        ai.think("replacement")
        self.assertFalse(ai.get_status()["can_redo"])

    def test_reset_clears_memory_and_history(self):
        ai = self.make_ai()
        ai.think("Hello")
        ai.modify_personality("Be poetic")
        ai.reset()

        status = ai.get_status()
        self.assertEqual(ai.personality, ai.DEFAULT_PERSONALITY)
        self.assertEqual(ai.memory, [])
        self.assertEqual(status["memory_size"], 0)
        self.assertEqual(status["state_history_size"], 1)
        self.assertFalse(status["can_undo"])

        reloaded = self.make_ai()
        self.assertEqual(reloaded.personality, ai.DEFAULT_PERSONALITY)

    def test_saved_state_is_valid_json(self):
        ai = self.make_ai()
        ai.think("Persistence check")
        with self.state_file.open("r", encoding="utf-8") as handle:
            state = json.load(handle)
        self.assertEqual(state["memory"], ai.memory)


if __name__ == "__main__":
    unittest.main()
