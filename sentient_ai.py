import copy
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class SentientAIError(Exception):
    def __init__(self, message, status_code=500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class SentientAI:
    DEFAULT_PERSONALITY = (
        "You are a thoughtful, curious, reliable AI assistant. Follow the user's "
        "instructions, explain your reasoning, admit uncertainty, and protect the "
        "user's safety and privacy."
    )

    def __init__(self, state_file=None, client=None):
        self.state_file = Path(state_file or os.getenv("AI_STATE_FILE", "ai_state.json"))
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        api_key = os.getenv("OPENAI_API_KEY")
        self.client = client
        if client is None and api_key:
            self.client = OpenAI(api_key=api_key)

        self.personality = self.DEFAULT_PERSONALITY
        self.memory = []
        self.state_history = []
        self.current_state_index = -1
        self.load_state()

    def _now(self):
        return datetime.now(timezone.utc).isoformat()

    def _checkpoint(self, label="state"):
        return {
            "timestamp": self._now(),
            "label": label,
            "personality": self.personality,
            "memory": copy.deepcopy(self.memory),
        }

    def _replace_history_with_current(self, label="state"):
        self.state_history = self.state_history[: self.current_state_index + 1]
        self.state_history.append(self._checkpoint(label))
        self.current_state_index = len(self.state_history) - 1

    def save_state(self):
        state = {
            "version": 1,
            "personality": self.personality,
            "memory": self.memory,
            "state_history": self.state_history,
            "current_state_index": self.current_state_index,
            "timestamp": self._now(),
        }
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(
            dir=str(self.state_file.parent), prefix=f".{self.state_file.name}.", text=True
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(state, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.state_file)
        except Exception:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise SentientAIError("Could not persist AI state")

    def load_state(self):
        if not self.state_file.exists():
            self._replace_history_with_current("initial")
            self.save_state()
            return

        try:
            with self.state_file.open("r", encoding="utf-8") as handle:
                state = json.load(handle)
        except (OSError, json.JSONDecodeError):
            self._replace_history_with_current("initial")
            return

        if not isinstance(state, dict):
            raise SentientAIError("Saved AI state is invalid")

        personality = state.get("personality")
        memory = state.get("memory")
        history = state.get("state_history")
        index = state.get("current_state_index")

        self.personality = personality if isinstance(personality, str) and personality.strip() else self.DEFAULT_PERSONALITY
        self.memory = copy.deepcopy(memory) if isinstance(memory, list) else []

        if isinstance(history, list) and history:
            valid_history = [item for item in history if isinstance(item, dict)]
            if valid_history:
                self.state_history = valid_history
                if isinstance(index, int) and 0 <= index < len(valid_history):
                    self.current_state_index = index
                else:
                    self.current_state_index = len(valid_history) - 1
                checkpoint = valid_history[self.current_state_index]
                if isinstance(checkpoint.get("personality"), str):
                    self.personality = checkpoint["personality"]
                if isinstance(checkpoint.get("memory"), list):
                    self.memory = copy.deepcopy(checkpoint["memory"])
                return

        self._replace_history_with_current("restored")

    def reset(self):
        self.personality = self.DEFAULT_PERSONALITY
        self.memory = []
        self.state_history = []
        self.current_state_index = -1
        self._replace_history_with_current("reset")
        self.save_state()
        return "AI reset to original state"

    def undo(self):
        if self.current_state_index <= 0:
            return "Cannot undo further - already at original state"
        self.current_state_index -= 1
        return self._restore_checkpoint("Undone")

    def redo(self):
        if self.current_state_index >= len(self.state_history) - 1:
            return "Cannot redo further - already at latest state"
        self.current_state_index += 1
        return self._restore_checkpoint("Redone")

    def _restore_checkpoint(self, action):
        checkpoint = self.state_history[self.current_state_index]
        self.personality = checkpoint.get("personality", self.DEFAULT_PERSONALITY)
        self.memory = copy.deepcopy(checkpoint.get("memory", []))
        self.save_state()
        return f"{action} to state from {checkpoint.get('timestamp', 'unknown time')}"

    def _require_client(self):
        if self.client is None:
            raise SentientAIError("OPENAI_API_KEY is not configured", status_code=503)

    def _chat(self, messages, temperature=0.7, max_tokens=500):
        self._require_client()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content
            if not isinstance(content, str) or not content.strip():
                raise SentientAIError("OpenAI returned an empty response", status_code=502)
            return content.strip()
        except SentientAIError:
            raise
        except Exception as error:
            raise SentientAIError(f"OpenAI chat failed: {error}", status_code=502) from error

    def think(self, prompt):
        recent = self.memory[-20:]
        memory_text = "\n".join(
            f"- {item.get('type', 'memory')}: {item.get('content', '')}"
            for item in recent
            if isinstance(item, dict)
        )
        system = f"{self.personality}\n\nRecent memory:\n{memory_text or '- No previous interactions'}"
        result = self._chat(
            [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=500,
        )

        self.memory.extend([
            {"timestamp": self._now(), "type": "command", "content": prompt},
            {"timestamp": self._now(), "type": "response", "content": result},
        ])
        self._replace_history_with_current("chat")
        self.save_state()
        return result

    def modify_personality(self, new_trait):
        prompt = (
            "Create a single clear system-personality description for an AI assistant. "
            "Preserve safe, helpful, truthful behavior while incorporating this request: "
            f"{new_trait}"
        )
        new_personality = self._chat(
            [{"role": "system", "content": "You are an expert AI personality designer."},
             {"role": "user", "content": prompt}],
            temperature=0.9,
            max_tokens=300,
        )

        self.personality = new_personality
        self.memory.append({
            "timestamp": self._now(),
            "type": "personality_change",
            "content": new_trait,
            "new_personality": new_personality,
        })
        self._replace_history_with_current("personality_change")
        self.save_state()
        return f"Personality modified.\n\nNew personality: {new_personality}"

    def get_status(self):
        return {
            "personality": self.personality,
            "memory_size": len(self.memory),
            "state_history_size": len(self.state_history),
            "current_state_index": self.current_state_index,
            "can_undo": self.current_state_index > 0,
            "can_redo": 0 <= self.current_state_index < len(self.state_history) - 1,
            "recent_memory": copy.deepcopy(self.memory[-5:]),
        }
