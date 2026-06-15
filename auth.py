from flask import Blueprint, redirect, url_for
from flask_login import login_user
from extensions import oauth, db
from models import User
from sqlalchemy.exc import IntegrityError

auth = Blueprint("auth", __name__)

@auth.route("/login/google")
def login_google():
    redirect_uri = url_for("auth.google_callback", _external=True)
    return oauth.google.authorize_redirect(redirect_uri)


@auth.route("/auth/google/callback")
def google_callback():
    token = oauth.google.authorize_access_token()
    user_info = oauth.google.parse_id_token(token)

    email = user_info["email"]
    google_id = user_info["sub"]

    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(email=email, google_id=google_id)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            user = User.query.filter_by(email=email).first()

    login_user(user)
    return redirect(url_for("index"))
