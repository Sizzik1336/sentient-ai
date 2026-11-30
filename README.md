# Sentient AI Assistant

A Flask-based AI assistant with persisted memory, personality changes, and undo/redo history.

## Features

- OpenAI chat via `OPENAI_MODEL` (default: `gpt-4o-mini`)
- Personality modifications that create state checkpoints
- Persistent memory and complete state history in `ai_state.json`
- Undo/redo for chat and personality changes
- Reset to a known default personality and empty memory
- JSON API validation and consistent HTTP error responses
- Atomic state-file writes to avoid corruption

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set `OPENAI_API_KEY` in `.env`. The app can run without a key and will return HTTP 503 until it is configured.

Optional settings:

- `OPENAI_MODEL`: OpenAI chat model, default `gpt-4o-mini`
- `AI_STATE_FILE`: persistence file, default `ai_state.json`
- `PORT`: Flask port, default `5000`

## Run

```bash
python app.py
```

Open `http://localhost:5000`.

## Test

```bash
python -m unittest discover -s tests -v
```

## API

### `POST /api/chat`

```json
{"message":"Explain persistence"}
```

### `POST /api/modify`

```json
{"modification":"Respond like a concise software architect"}
```

### State endpoints

- `POST /api/reset`
- `POST /api/undo`
- `POST /api/redo`
- `GET /api/status`

Text fields must be non-empty strings with a maximum length of 4000 characters. Invalid JSON, invalid fields, OpenAI failures, and persistence failures return structured JSON errors.

## State behavior

A successful chat or personality modification appends a checkpoint. Undo restores the preceding checkpoint, redo restores the next checkpoint, and a new change after undo discards redo branches. Reset replaces history with a single initial reset checkpoint and persists it. Persistence is stored atomically and includes memory and history.
