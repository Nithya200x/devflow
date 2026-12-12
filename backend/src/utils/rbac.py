"""Role-based access control helpers."""
import logging

from flask import jsonify
from flask_jwt_extended import get_jwt_identity

logger = logging.getLogger(__name__)


def admin_required(fn):
    """Decorator: allow only users with role == 'admin'.

    Must be applied under @jwt_required(). Returns 403 otherwise.
    """
    from functools import wraps

    @wraps(fn)
    def wrapper(*args, **kwargs):
        from models import User

        username = get_jwt_identity()
        user = User.query.filter_by(username=username).first() if username else None
        if not user or user.role != "admin":
            logger.warning("RBAC denied for user=%r (role=%r) on %s",
                           username, getattr(user, "role", None), fn.__name__)
            return jsonify({"msg": "Admin privileges required"}), 403
        return fn(*args, **kwargs)

    return wrapper
