from flask import Flask, jsonify, render_template, request

from sentient_ai import SentientAI, SentientAIError

app = Flask(__name__)
ai = SentientAI()

MAX_TEXT_LENGTH = 4000


def json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise SentientAIError("Request body must be a JSON object", status_code=400)
    return data


def validate_text(data, field):
    value = data.get(field)
    if not isinstance(value, str):
        raise SentientAIError(f"'{field}' must be a string", status_code=400)
    value = value.strip()
    if not value:
        raise SentientAIError(f"'{field}' must not be empty", status_code=400)
    if len(value) > MAX_TEXT_LENGTH:
        raise SentientAIError(f"'{field}' is too long", status_code=413)
    return value


@app.errorhandler(SentientAIError)
def handle_ai_error(error):
    return jsonify(error=error.message, status=ai.get_status()), error.status_code


@app.errorhandler(413)
def handle_too_large(_error):
    return jsonify(error="Request is too large", status=ai.get_status()), 413


@app.errorhandler(404)
def handle_not_found(_error):
    return jsonify(error="Not found"), 404


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    data = json_object()
    response = ai.think(validate_text(data, "message"))
    return jsonify(response=response, status=ai.get_status())


@app.route("/api/modify", methods=["POST"])
def modify():
    data = json_object()
    response = ai.modify_personality(validate_text(data, "modification"))
    return jsonify(response=response, status=ai.get_status())


@app.route("/api/reset", methods=["POST"])
def reset():
    message = ai.reset()
    return jsonify(message=message, status=ai.get_status())


@app.route("/api/undo", methods=["POST"])
def undo():
    message = ai.undo()
    return jsonify(message=message, status=ai.get_status())


@app.route("/api/redo", methods=["POST"])
def redo():
    message = ai.redo()
    return jsonify(message=message, status=ai.get_status())


@app.route("/api/status", methods=["GET"])
def status():
    return jsonify(status=ai.get_status())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(__import__("os").environ.get("PORT", "5000")))
