from flask_jwt_extended import get_jwt_identity
from ..extensions import db
from ..models import Employee


def get_current_user():
    identity = get_jwt_identity()
    if identity is None:
        return None
    return db.session.get(Employee, int(identity))