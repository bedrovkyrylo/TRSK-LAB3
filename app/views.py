import os
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from flask_migrate import Migrate

from app.models import db
from app.storage import categories, records, users

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
migrate = Migrate(app, db)

def utc_now_iso() -> str:
    """Поточний час UTC у форматі ISO 8601."""
    return datetime.now(timezone.utc).isoformat()

def error_response(error, message, status):
    """Єдиний формат JSON-помилки для всього API."""
    return jsonify({"error": error, "message": message}), status

def is_int(value):
    """True для цілого числа (bool у Python теж int, його відкидаємо)."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value):
    """True для числа (ціле або з крапкою), але не для bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)

@app.route("/healthz/live", methods=["GET"])
def liveness_check():
    """Liveness: процес застосунку працює."""
    return jsonify({
        "status": "alive",
        "timestamp": utc_now_iso(),
    }), 200


@app.route("/healthz/ready", methods=["GET"])
def readiness_check():
    """Readiness: застосунок готовий приймати трафік."""
    return jsonify({
        "status": "ready",
        "database": "not_connected_yet",
        "timestamp": utc_now_iso(),
    }), 200

@app.route("/users", methods=["GET"])
def get_users():
    """Повертає список усіх користувачів."""
    return jsonify(users.all()), 200


@app.route("/user/<int:user_id>", methods=["GET"])
def get_user(user_id):
    """Повертає одного користувача за id."""
    user = users.get(user_id)
    if user is None:
        return error_response("not_found", f"User {user_id} not found", 404)
    return jsonify(user), 200

@app.route("/user", methods=["POST"])
def create_user():
    """Створює нового користувача з тіла запиту."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "invalid_request", "Request body must be a JSON object", 400
        )

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        return error_response(
            "invalid_request",
            "Field 'name' is required and must be a non-empty string",
            400,
        )

    user = users.create({"name": name.strip()})
    return jsonify(user), 201

@app.route("/user/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    """Видаляє користувача за id."""
    if not users.delete(user_id):
        return error_response("not_found", f"User {user_id} not found", 404)
    return "", 204

@app.route("/category", methods=["GET"])
def get_categories():
    """Повертає список усіх категорій."""
    return jsonify(categories.all()), 200


@app.route("/category", methods=["POST"])
def create_category():
    """Створює нову категорію з тіла запиту."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "invalid_request", "Request body must be a JSON object", 400
        )

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        return error_response(
            "invalid_request",
            "Field 'name' is required and must be a non-empty string",
            400,
        )

    category = categories.create({"name": name.strip()})
    return jsonify(category), 201


@app.route("/category/<int:category_id>", methods=["DELETE"])
def delete_category(category_id):
    """Видаляє категорію за id."""
    if not categories.delete(category_id):
        return error_response(
            "not_found", f"Category {category_id} not found", 404
        )
    return "", 204

@app.route("/record", methods=["POST"])
def create_record():
    """Створює запис про витрату."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "invalid_request", "Request body must be a JSON object", 400
        )

    user_id = data.get("user_id")
    category_id = data.get("category_id")
    amount = data.get("amount")

    if not is_int(user_id) or not is_int(category_id):
        return error_response(
            "invalid_request",
            "Fields 'user_id' and 'category_id' are required integers",
            400,
        )
    if not is_number(amount):
        return error_response(
            "invalid_request",
            "Field 'amount' is required and must be a number",
            400,
        )
    if users.get(user_id) is None:
        return error_response("not_found", f"User {user_id} not found", 404)
    if categories.get(category_id) is None:
        return error_response(
            "not_found", f"Category {category_id} not found", 404
        )

    record = records.create({
        "user_id": user_id,
        "category_id": category_id,
        "created_at": utc_now_iso(),
        "amount": amount,
    })
    return jsonify(record), 201


@app.route("/record/<int:record_id>", methods=["GET"])
def get_record(record_id):
    """Повертає запис за id."""
    record = records.get(record_id)
    if record is None:
        return error_response("not_found", f"Record {record_id} not found", 404)
    return jsonify(record), 200


@app.route("/record/<int:record_id>", methods=["DELETE"])
def delete_record(record_id):
    """Видаляє запис за id."""
    if not records.delete(record_id):
        return error_response("not_found", f"Record {record_id} not found", 404)
    return "", 204

@app.route("/record", methods=["GET"])
def get_records():
    """Повертає записи, відфільтровані за user_id та/або category_id."""
    if "user_id" not in request.args and "category_id" not in request.args:
        return error_response(
            "invalid_request",
            "At least one query parameter ('user_id' or 'category_id') "
            "is required for filtration",
            400,
        )

    filters = {}
    for name in ("user_id", "category_id"):
        if name in request.args:
            try:
                filters[name] = int(request.args[name])
            except ValueError:
                return error_response(
                    "invalid_request", f"Query parameter '{name}' must be an integer", 400
                )

    result = [
        record
        for record in records.all()
        if all(record[key] == value for key, value in filters.items())
    ]
    return jsonify(result), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
