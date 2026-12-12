from flask import Blueprint, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from schemas.validators import LoginSchema, RegisterSchema, load_or_errors
from services.auth_service import AuthService

auth_bp = Blueprint('auth', __name__)

limiter = Limiter(key_func=get_remote_address)


@auth_bp.route('/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    data = request.get_json()
    if not data:
        return jsonify({"msg": "Request body is required"}), 400
    _, errors = load_or_errors(LoginSchema(), data)
    if errors:
        return jsonify({"msg": "Username and password are required"}), 400
    username = data.get('username')
    password = data.get('password')
    error, result = AuthService.login(username, password)
    if error:
        return jsonify(error), 401
    return jsonify(result), 200


@auth_bp.route('/register', methods=['POST'])
@limiter.limit("5 per minute")
def register():
    data = request.get_json()
    if not data:
        return jsonify({"msg": "Request body is required"}), 400
    _, errors = load_or_errors(RegisterSchema(), data)
    if errors:
        # Preserve the historical error messages the API/tests rely on.
        if 'name' in errors:
            return jsonify({"msg": "Name is required"}), 400
        if 'email' in errors:
            return jsonify({"msg": "Invalid email format"}), 400
        if 'password' in errors:
            return jsonify({"msg": "Password must be at least 8 characters"}), 400
        return jsonify({"msg": "Username is required"}), 400
    name = data.get('name')
    email = data.get('email')
    username = data.get('username')
    password = data.get('password')
    error, result = AuthService.register(name, email, username, password)
    if error:
        return jsonify(error), 400
    return jsonify(result), 201
