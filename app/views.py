import os
from datetime import datetime, timezone
from decimal import Decimal

from flask import Flask, jsonify, request
from flask_migrate import Migrate
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.models import CategoryModel, RecordModel, UserModel, db

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
migrate = Migrate(app, db)


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def error_response(error, message, status):
    return jsonify({"error": error, "message": message}), status


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def serialize_user(user):
    return {"id": user.id, "name": user.name}


def serialize_category(category):
    return {
        "id": category.id,
        "name": category.name,
        "user_id": category.user_id,
    }


def serialize_record(record):
    return {
        "id": record.id,
        "user_id": record.user_id,
        "category_id": record.category_id,
        "created_at": record.created_at.isoformat(),
        "amount": float(record.amount),
    }


@app.route("/healthz/live", methods=["GET"])
def liveness_check():
    return jsonify({
        "status": "alive",
        "timestamp": utc_now_iso(),
    }), 200


@app.route("/healthz/ready", methods=["GET"])
def readiness_check():
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({
            "status": "not_ready",
            "database": "unavailable",
            "timestamp": utc_now_iso(),
        }), 503
    return jsonify({
        "status": "ready",
        "database": "connected",
        "timestamp": utc_now_iso(),
    }), 200


@app.route("/users", methods=["GET"])
def get_users():
    items = UserModel.query.order_by(UserModel.id).all()
    return jsonify([serialize_user(item) for item in items]), 200


@app.route("/user/<int:user_id>", methods=["GET"])
def get_user(user_id):
    user = db.session.get(UserModel, user_id)
    if user is None:
        return error_response("not_found", f"User {user_id} not found", 404)
    return jsonify(serialize_user(user)), 200


@app.route("/user", methods=["POST"])
def create_user():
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

    user = UserModel(name=name.strip())
    db.session.add(user)
    db.session.commit()
    return jsonify(serialize_user(user)), 201


@app.route("/user/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    user = db.session.get(UserModel, user_id)
    if user is None:
        return error_response("not_found", f"User {user_id} not found", 404)
    db.session.delete(user)
    db.session.commit()
    return "", 204


@app.route("/category", methods=["GET"])
def get_categories():
    items = CategoryModel.query.order_by(CategoryModel.id).all()
    return jsonify([serialize_category(item) for item in items]), 200


@app.route("/category", methods=["POST"])
def create_category():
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

    category = CategoryModel(name=name.strip())
    db.session.add(category)
    db.session.commit()
    return jsonify(serialize_category(category)), 201


@app.route("/category/<int:category_id>", methods=["DELETE"])
def delete_category(category_id):
    category = db.session.get(CategoryModel, category_id)
    if category is None:
        return error_response(
            "not_found", f"Category {category_id} not found", 404
        )
    db.session.delete(category)
    db.session.commit()
    return "", 204


@app.route("/record", methods=["POST"])
def create_record():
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
    if db.session.get(UserModel, user_id) is None:
        return error_response("not_found", f"User {user_id} not found", 404)
    if db.session.get(CategoryModel, category_id) is None:
        return error_response(
            "not_found", f"Category {category_id} not found", 404
        )

    record = RecordModel(
        user_id=user_id,
        category_id=category_id,
        amount=Decimal(str(amount)),
    )
    db.session.add(record)
    db.session.commit()
    return jsonify(serialize_record(record)), 201


@app.route("/record/<int:record_id>", methods=["GET"])
def get_record(record_id):
    record = db.session.get(RecordModel, record_id)
    if record is None:
        return error_response("not_found", f"Record {record_id} not found", 404)
    return jsonify(serialize_record(record)), 200


@app.route("/record/<int:record_id>", methods=["DELETE"])
def delete_record(record_id):
    record = db.session.get(RecordModel, record_id)
    if record is None:
        return error_response("not_found", f"Record {record_id} not found", 404)
    db.session.delete(record)
    db.session.commit()
    return "", 204


@app.route("/record", methods=["GET"])
def get_records():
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
                    "invalid_request",
                    f"Query parameter '{name}' must be an integer",
                    400,
                )

    items = (
        RecordModel.query.filter_by(**filters).order_by(RecordModel.id).all()
    )
    return jsonify([serialize_record(item) for item in items]), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
