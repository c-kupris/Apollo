# imports
import os
from typing import List
from urllib.parse import urlparse, urljoin

import socketio
from pymed import PubMed
import stripe
from argon2 import PasswordHasher
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from sqlalchemy.exc import IntegrityError
from tensorflow.tools.compatibility.ast_edits import AnalysisResult

import models
from UserDocument import UserDocument
from app_services.legal_service import LegalService
from health_neural_networks import ApolloLLM
from health_neural_networks import DataAnalyzer

import requests
import platform
from models import VaultItem, ExplainableRecommendation, BuildUserHealthContext
from flask_migrate import Migrate
from models import MedicalEvidence
import master_fernet
from flask_login import login_required

WG_SERVICE_URL = " https://wgservice-483781140836.us-east1.run.app"

def provision_peer(public_key, ip, expires_at):
    requests.post(
        f"{WG_SERVICE_URL}/internal/wg/add-peer",
        json={
            "public_key": public_key,
            "ip": ip,
            "expires_at": expires_at.isoformat()
        },
        timeout=5
    )

import webbrowser

import numpy as np

from tensorflow.keras import layers

from scipy.signal import convolve

from flask import Flask, redirect, url_for, render_template, jsonify, flash, json
from flask_login import LoginManager, login_user, logout_user, current_user
from dotenv import load_dotenv
import secrets

from queue import Queue
import threading
import app_services
import enum
from flask_sqlalchemy import SQLAlchemy

from fido2.server import Fido2Server
from fido2.webauthn import PublicKeyCredentialRpEntity, PublicKeyCredentialUserEntity, AttestedCredentialData
from fido2.webauthn import AttestationObject, AuthenticatorAssertionResponse
from fido2.utils import websafe_encode, websafe_decode

from flask_socketio import SocketIO, join_room

import hashlib

from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from urllib.parse import quote_plus

load_dotenv()

# Environment Variables
# ------------------------
CLOUD_SQL_PROXY_PATH = os.getenv("CLOUD_SQL_PROXY_PATH", "cloud-sql-proxy")
CLOUD_SQL_CONNECTION_NAME = os.getenv("CLOUD_SQL_CONNECTION_NAME")  # e.g. my-project:us-central1:my-instance


DB_USER = str(os.getenv("DB_USER", ""))
DB_PASSWORD = str(os.getenv("DB_PASSWORD", ""))  # default empty string if not set
DB_NAME = os.getenv("DB_NAME")
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")

DB_PORT = int(os.getenv("DB_PORT") or 3306)
MASTER_PDF_KEY = os.getenv("MASTER_PDF_KEY")


# ------------------------
# Flask App
# ------------------------

from flask import Flask, jsonify
import threading
import tensorflow as tf
import time

from extensions import db
from ml import init_ml_async

from flask import Flask, redirect, url_for, request, jsonify, request
from flask_login import current_user
import easyocr

# GLOBALS
nltk = None
easyocr_reader = None

def preload_models():
    global nltk, easyocr_reader

    if nltk is None:
        import nltk as _nltk
        nltk = _nltk

    if easyocr_reader is None:
        easyocr_reader = easyocr.Reader(['en'], gpu=False)

# Use environment variable for model directory
OCR_MODEL_DIR = os.environ.get("OCR_MODEL_DIR", "/app/easyocr_models")

class GroupPermission(enum.Enum):
    redacted = "redacted"
    unredacted = "unredacted"

# ----------------------------
# Group APIs
# ----------------------------

from functools import wraps
from flask import flash, redirect, url_for, session, request
from flask_login import current_user
from werkzeug.middleware.proxy_fix import ProxyFix


def subscription_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Ensure we don't crash if current_user isn't loaded
        if not current_user.is_authenticated:
            return redirect(url_for('login'))

        if not current_user.is_premium:
            flash("This feature requires a premium subscription.", "info")
            return redirect(url_for('pay'))  # Send them to your Stripe/pricing page

        return f(*args, **kwargs)

    return decorated_function

def create_app(config_override=None):
    # --------------------------------------------------
    # Create Flask Application
    # --------------------------------------------------
    app = Flask(__name__)

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Read environment variables properly
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_name = os.getenv("DB_NAME")
    instance = os.getenv("INSTANCE_CONNECTION_NAME")


    print(f"DEBUG: K_SERVICE check: {os.getenv('K_SERVICE')}")
    print(f"DEBUG: DB_USER value: {db_user}")
    print(f"DEBUG: Instance Name: {instance}")

    db_user = os.getenv("DB_USER", "apollo_admin")
    db_password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "apollo_db")
    instance = os.getenv("INSTANCE_CONNECTION_NAME")

    # 1. Check for the Unix Socket (The most reliable Cloud Run indicator)
    unix_socket_path = f"/cloudsql/{instance}"

    if os.path.exists(unix_socket_path):
        database_url = (
            f"mysql+pymysql://{db_user}:{quote_plus(db_password)}@/{db_name}"
            f"?unix_socket={unix_socket_path}"
        )
        print(f"DEBUG: Cloud SQL Socket found - Using Unix Socket: {unix_socket_path}")

    # 2. Fallback to Windows/Local TCP
    elif platform.system() == "Windows" or os.getenv("LOCAL_DEV") == "true":
        database_url = f"mysql+pymysql://{db_user}:{quote_plus(db_password)}@127.0.0.1:3306/{db_name}"
        print("DEBUG: Using TCP Localhost")

    else:
        # Default fallback
        database_url = f"mysql+pymysql://{db_user}:{quote_plus(db_password)}@127.0.0.1:3306/{db_name}"

    if config_override and "SQLALCHEMY_DATABASE_URI" in config_override:
        database_url = config_override["SQLALCHEMY_DATABASE_URI"]
        print(f"DEBUG: Overriding DB with: {database_url}")

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url

    # ADD THIS: Apply all other overrides (TESTING, WTF_CSRF, etc.)
    if config_override:
        app.config.update(config_override)

    # Ensure the Secret Key is stable and not os.urandom()
    app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "your-fallback-permanent-key")

    # Domain & Security Alignment
    app.config.update(
        SESSION_COOKIE_DOMAIN='.apolloai.systems',  # Allows session on www and non-www
        SESSION_COOKIE_SAMESITE='Lax',  # Crucial for redirects from Stripe/Auth
        SESSION_COOKIE_SECURE=True,  # Mandatory for HTTPS
        SESSION_COOKIE_HTTPONLY=True,  # Prevents JS interference
        REMEMBER_COOKIE_SECURE=True,
        REMEMBER_COOKIE_SAMESITE='Lax',
        PREFERRED_URL_SCHEME='https'  # Forces internal url_for to use https
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    # The leading dot allows the cookie to work on BOTH www and non-www
    app.config['SESSION_COOKIE_DOMAIN'] = '.apolloai.systems'

    # --------------------------------------------------
    # Initialize Extensions
    # --------------------------------------------------
    db.init_app(app)

    print(f"DEBUG: Connecting to {database_url.split('@')[-1]}")
    # This prints the host/socket without revealing your password

    migrate = Migrate(app, db)

    login_manager = LoginManager()
    login_manager.init_app(app)

    login_manager.login_view = "login"  # optional: route name for login page

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    socketio = SocketIO()
    socketio.init_app(app)


    # --------------------------------------------------
    # Global Consent Enforcement
    # --------------------------------------------------
    @app.before_request
    def enforce_legal_consent():
        # 1. Skip if not logged in
        if not current_user.is_authenticated:
            return None

        # 2. Skip for legal/static/logout/privacy pages to avoid loops
        # Added "privacy_policy" or similar if you have them
        if request.endpoint in ("re_consent", "logout", "static", "terms", "eula"):
            return None

        # 3. Build config dictionary
        # Ensure these defaults ("1.0.0") match the ones in your route exactly
        legal_config = {
            "TOS_VERSION": str(app.config.get("TOS_VERSION", "1.0.0")),
            "EULA_VERSION": str(app.config.get("EULA_VERSION", "1.0.0")),
            "PRIVACY_VERSION": str(app.config.get("PRIVACY_VERSION", "1.0.0"))
        }

        legal_service = LegalService(db.session)
        if not legal_service.is_current(current_user, legal_config):
            return redirect(url_for("re_consent"))

        return None

    # --------------------------------------------------
    # Health Check Endpoint
    # --------------------------------------------------
    @app.route("/health")
    def health_check():
        return {"status": "ok"}, 200

    return app


# Gunicorn entry
app = create_app()

def publish_live_update(user_id, metrics):
    socketio.emit(
        "live_metrics",
        {"metrics": metrics},
        room=f"user_{user_id}"
    )


@subscription_required
@app.route("/predict")
def predict():
    global model, model_loaded
    # Wait until model is loaded
    while not model_loaded:
        time.sleep(0.1)
    dummy_input = tf.random.uniform((1, 224, 224, 3))
    prediction = model(dummy_input).numpy().tolist()
    return jsonify({"prediction": prediction})

# ---------------- POST /api/groups ----------------
@subscription_required
@app.post("/api/groups", endpoint="create_group_post")
def create_group_post():
    """
    Create a new group.
    Payload: { "name": "Group Name", "member_ids": [1, 2, 3] }
    """
    data = request.get_json()
    if not data or "name" not in data:
        return jsonify({"error": "Group name is required"}), 400

    group_name = data["name"]
    member_ids = data.get("member_ids", [])

    # Ensure members exist and are local users
    members = User.query.filter(User.id.in_(member_ids), User.is_local==True).all()

    new_group = Group(
        name=group_name,
        owner_id=current_user.id,
        members=members
    )

    db.session.add(new_group)
    db.session.commit()

    return jsonify({"message": "Group created", "group_id": new_group.id}), 201

# ---------------- GET /api/groups ----------------
@subscription_required
@app.get("/api/groups", endpoint="list_groups_get")
def list_groups_get():
    """
    List all groups the current user is a member of.
    """
    groups = Group.query.filter(
        (Group.owner_id == current_user.id) |
        (Group.members.any(id=current_user.id))
    ).all()

    group_list = []
    for g in groups:
        group_list.append({
            "id": g.id,
            "name": g.name,
            "owner_id": g.owner_id,
            "member_ids": [m.id for m in g.members]
        })

    return jsonify(group_list), 200

# ---------------- PATCH /api/groups/<int:group_id> ----------------
@subscription_required
@app.patch("/api/groups/<int:group_id>", endpoint="update_group_patch")
def update_group_patch(group_id):
    """
    Update group details (name or members).
    Payload: { "name": "New Name", "member_ids": [1,2,3] }
    """
    group = Group.query.get_or_404(group_id)

    # Only owner can update
    if group.owner_id != current_user.id:
        return jsonify({"error": "Only the group owner can update"}), 403

    data = request.get_json()
    if "name" in data:
        group.name = data["name"]

    if "member_ids" in data:
        members = User.query.filter(User.id.in_(data["member_ids"]), User.is_local==True).all()
        group.members = members

    db.session.commit()
    return jsonify({"message": "Group updated"}), 200

# ---------------- DELETE /api/groups/<int:group_id> ----------------
@subscription_required
@app.delete("/api/groups/<int:group_id>", endpoint="delete_group_delete")
def delete_group_delete(group_id):
    """
    Delete a group.
    """
    group = Group.query.get_or_404(group_id)

    # Only owner can delete
    if group.owner_id != current_user.id:
        return jsonify({"error": "Only the group owner can delete"}), 403

    db.session.delete(group)
    db.session.commit()
    return jsonify({"message": "Group deleted"}), 200

# ----------------------------
# Unredact Token
# ----------------------------
@subscription_required
@app.post("/unredact_token")
def issue_unredact_token():
    require_local_account()
    group = Group.query.get_or_404(request.json["group_id"])

    membership = get_membership(group)
    if not membership or membership.permission != GroupPermission.unredacted:
        abort(403)

    token = models.UnredactToken(
        token=uuid.uuid4().hex,
        user=current_user,
        group=group
    )

    db.session.add(token)
    db.session.commit()
    return {"token": token.token}


# ----------------------------
# PDF Delivery
# ----------------------------
@subscription_required
@app.get("/pdf/redacted/<int:group_id>")
def serve_redacted(group_id):
    group = Group.query.get_or_404(group_id)
    if not get_membership(group):
        abort(403)

    return send_file(group.redacted_path)

@subscription_required
@app.get("/pdf/unredacted/<token>")
def serve_unredacted(token):
    record = models.UnredactToken.query.filter_by(token=token, used=False).first()
    if not record or record.user_id != current_user.id:
        abort(403)

    membership = get_membership(record.group)
    if not membership or membership.permission != GroupPermission.unredacted:
        abort(403)

    record.used = record.used = True
    db.session.commit()

    with open(record.group.unredacted_path, "rb") as f:
        encrypted = f.read()

    pdf_bytes = decrypt_pdf(encrypted, record.group.wrapped_pdf_key)
    watermarked = watermark_pdf(pdf_bytes, current_user)

    return send_file(
        BytesIO(watermarked),
        mimetype="application/pdf"
    )

@subscription_required
@app.post("/api/kyc/start")
def start_kyc():
    acct = User.get_or_create_connected_account(current_user)

    link = stripe.AccountLink.create(
        account=acct,
        refresh_url="/login",
        return_url="/index",
        type="account_onboarding"
    )

    return {"url": link.url}


@app.route("/auth/passkey/register_request", methods=["POST"])
def passkey_register_request():
    if not current_user.is_authenticated:
        return jsonify({"error": "Login required"}), 401

    user = current_user

    user_entity = PublicKeyCredentialUserEntity(
        id=user.id.to_bytes(8, "big"),
        name=user.email,
        display_name=user.email
    )

    registration_data, state = server.register_begin(user_entity, user_verification="preferred")
    session["fido2_registration_state"] = state

    # Convert challenge bytes to websafe base64
    registration_data_json = registration_data
    registration_data_json["challenge"] = websafe_encode(registration_data_json["challenge"]).decode()
    return jsonify(registration_data_json)


@app.route("/auth/passkey/register_verify", methods=["POST"])
def passkey_register_verify():
    if not current_user.is_authenticated:
        return jsonify({"error": "Login required"}), 401

    data = request.json
    state = session.pop("fido2_registration_state", None)
    if not state:
        return jsonify({"error": "Registration state missing"}), 400

    credential = server.register_complete(state,
        AttestationObject(base64.b64decode(data["attestationObject"]))
                                          )

    # Save credential data to user
    user = current_user
    user.passkey_id = websafe_encode(credential.credential_data.credential_id).decode()
    user.passkey_public_key = credential.credential_data.public_key
    user.passkey_sign_count = credential.credential_data.sign_count
    db.session.commit()

    return jsonify({"status": "passkey registered"})


@app.route("/auth/passkey/request", methods=["POST"])
def passkey_login_request():
    email = request.json.get("email")
    user = User.query.filter_by(email=email).first()
    if not user or not user.passkey_id:
        return jsonify({"error": "No passkey registered"}), 400

    cred_data = {
        "id": websafe_decode(user.passkey_id),
        "type": "public-key"
    }

    auth_data, state = server.authenticate_begin([cred_data])
    session["fido2_auth_state"] = state
    session["fido2_auth_user_id"] = user.id

    # Base64-encode challenge
    auth_data_json = auth_data
    auth_data_json["challenge"] = websafe_encode(auth_data_json["challenge"]).decode()
    for c in auth_data_json["allowCredentials"]:
        c["id"] = websafe_encode(c["id"]).decode()

    return jsonify(auth_data_json)


# Passkey verification route
@app.route("/auth/passkey/verify", methods=["POST"])
def passkey_login_verify():
    data = request.json
    state = session.pop("fido2_auth_state", None)
    user_id = session.pop("fido2_auth_user_id", None)

    if not state or not user_id:
        return jsonify({"error": "Invalid session"}), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    credential_id = websafe_decode(user.passkey_id)
    assertion = AuthenticatorAssertionResponse(
        client_data=base64.b64decode(data["response"]["clientDataJSON"]),
        authenticator_data=base64.b64decode(data["response"]["authenticatorData"]),
        signature=base64.b64decode(data["response"]["signature"]),
        user_handle=None
    )

    server.authenticate_complete(
        state,
        [AttestedCredentialData(credential_id)],
        assertion
    )

    # Update sign count
    user.passkey_sign_count += 1
    db.session.commit()

    login_user(user)

    # Redirect based on payment status
    if not user.is_paid:
        return jsonify({"redirect": url_for("pay")})
    return jsonify({"redirect": url_for("dashboard")})


stripe.api_key = os.environ["STRIPE_SECRET_KEY"]

# Your platform bank account to receive funds
PLATFORM_BANK_ACCOUNT_ID = os.environ["PLATFORM_BANK_ACCOUNT_ID"]

# Constants
FREE_CREDITS_ON_JOIN = 100  # one-time free credits


@app.route("/", methods=["GET", "POST"])
def index():
    return render_template("index.html")



# ==============================
# SIGNUP ROUTE (capture initial consent)
# ==============================
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        # 1. Extract and Clean Data
        name = request.form.get("name")
        email = request.form.get("email", "").lower().strip()
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        # 2. Validation
        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("signup.html"), 400

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("signup.html"), 400

        # 3. Check for existing user
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("An account with this email already exists.", "warning")
            return render_template("signup.html"), 400

        # 4. Create User Instance
        new_user = User()
        new_user.name = name
        new_user.email = email
        new_user.set_password(password)

        # Set any defaults your model needs
        new_user.is_paid = False
        new_user.subscription_status = "inactive"

        try:
            db.session.add(new_user)
            db.session.commit()

            # 5. Establish Login Session
            # This is what prevents the 'AnonymousUserMixin' error in re_consent
            login_user(new_user)

            # 6. Success! Redirect to consent
            return redirect(url_for("re_consent"))

        except IntegrityError:
            db.session.rollback()
            flash("Database error. That email might have just been taken.", "danger")
            return render_template("signup.html"), 400
        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Signup error: {e}")
            flash("An internal error occurred. Please try again.", "danger")
            return render_template("signup.html"), 500

    # GET request: Show the signup form
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        # If the user is already logged in, don't show login page
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    # 1. Extract Data
    data = request.get_json() if request.is_json else request.form
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Missing credentials"}), 400

    # 2. Authenticate
    user = User.query.filter_by(email=email).first()

    # Check credentials
    if not user or not user.check_password(password):
        # FIX: Stay on login page so they can try again or choose to reset
        flash("Invalid credentials. Please try again.", "danger")

        if request.is_json:
            return jsonify({
                "error": "Invalid credentials",
                "message": "Would you like to reset your password?",
                "reset_url": url_for("forgot_password")
            }), 401

        # Return them to the login template rather than redirecting away
        return render_template("login.html")

    # 3. Log In & Record Activity (Success Case)
    login_user(user, remember=True)
    user.log_activity("login", description="User logged in")
    db.session.commit()

    # 4. Handle Response Type (AJAX vs Form)
    if request.is_json:
        return jsonify({"success": True, "redirect": url_for("dashboard")})

    return redirect(url_for("dashboard"))
@app.route("/logout")
def logout():
    logout_user()
    # Optional: flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.get("/profile")
def profile():
    return render_template("profile.html")

@app.route("/generate_pdf")
def generate_pdf():  # or camera_pdf_multi_edit
    return render_template("camera_pdf_multi_edit.html")


# -------------------------------
# Safety function to prevent open redirects
# -------------------------------
def is_safe_url(target):
    """Ensure the redirect URL is local to this site."""
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


# Flag to toggle camera
@app.route("/toggle_camera")
def toggle_camera():
    session["camera_enabled"] = not session.get("camera_enabled", False)
    return render_template("camera.html")


# Thread-safe queue for incoming frames
frame_queue = Queue(maxsize=10)

# Endpoint to receive frames
@app.route("/upload_frame", methods=["POST"])
def upload_frame():
    data = request.json
    frame_base64 = data.get("frame")
    if not frame_base64:
        return {"error": "No frame provided"}, 400

    user_id = session.get("user_id") or session.sid

    # Determine next frame_index
    last_frame = (
        UserDocument.query.filter_by(user_id=user_id)
        .order_by(UserDocument.frame_index.desc())
        .first()
    )
    next_index = last_frame.frame_index + 1 if last_frame else 0

    doc_frame = UserDocument(user_id=user_id, frame_index=next_index, image_base64=frame_base64)
    db.session.add(doc_frame)
    db.session.commit()

    return jsonify({"message": "Frame saved", "index": next_index})

@app.route("/save_pdf", methods=["POST"])
def save_pdf():
    data = request.json
    pdf_base64 = data.get("pdf")
    filename = data.get("filename", "redacted_document.pdf")

    if not pdf_base64:
        return jsonify({"error": "No PDF provided"}), 400

    pdf_bytes = base64.b64decode(pdf_base64.split(",")[-1])
    session_id = session.get("user_id") or session.sid

    # Save both redacted and unredacted versions
    User[session_id] = {
        "redacted": pdf_bytes,
        "unredacted": None  # will fill when generated
    }

    return jsonify({"message": "PDF saved"})

@subscription_required
@app.route("/unredact_pdf", methods=["POST"])
def unredact_pdf():
    """
    Expects JSON: {"duration": 30}  # seconds to view unredacted PDF
    """
    session_id = session.get("user_id") or session.sid
    pdf_entry = User.get(session_id)

    if not pdf_entry or pdf_entry["redacted"] is None:
        return jsonify({"error": "No saved redacted PDF"}), 404

    # Reconstruct original unredacted PDF if not already saved
    if not pdf_entry["unredacted"]:
        # Here we assume you have a function to regenerate unredacted PDF
        # from captured frames or original input.
        # For example, keep original frames or original PDF bytes.
        pdf_entry["unredacted"] = regenerate_unredacted_pdf(session_id)

    duration = request.json.get("duration", 30)

    import redis
    r = redis.Redis(host='localhost', port=6379, db=0)
    # Store temporarily in Redis with expiry
    redis_key = f"unredacted:{session_id}"
    r.setex(redis_key, duration, pdf_entry["unredacted"])

    # Schedule re-redaction (optional: can rely on Redis expiry instead)
    threading.Thread(target=re_redact_after_delay, args=(session_id, duration)).start()

    return send_file(io.BytesIO(pdf_entry["unredacted"]), mimetype="application/pdf",
                     as_attachment=False, download_name="unredacted_document.pdf")

@app.route("/get_pdf", methods=["GET"])
def get_pdf():
    session_id = session.get("user_id") or session.sid
    pdf_entry = User.get(session_id)
    if not pdf_entry:
        return jsonify({"error": "No saved PDF"}), 404

    redis_key = f"unredacted:{session_id}"

    import redis
    r = redis.Redis(host='localhost', port=6379, db=0)
    unredacted_bytes = r.get(redis_key)

    if unredacted_bytes:
        # Return unredacted version
        return send_file(io.BytesIO(unredacted_bytes), mimetype="application/pdf",
                         as_attachment=False, download_name="unredacted_document.pdf")
    else:
        # Return redacted version
        return send_file(io.BytesIO(pdf_entry["redacted"]), mimetype="application/pdf",
                         as_attachment=False, download_name="redacted_document.pdf")

@subscription_required
@app.route("/share_pdf", methods=["POST"])
def share_pdf():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json
    recipient_email = data.get("recipient_email")
    unredacted = data.get("unredacted", False)

    if not recipient_email:
        return jsonify({"error": "No recipient"}), 400

    sender_doc = UserDocument.query.filter_by(user_id=user_id).first()
    if not sender_doc:
        return jsonify({"error": "No document to share"}), 404

    recipient = User.query.filter_by(email=recipient_email).first()
    if not recipient:
        return jsonify({"error": "Recipient not found"}), 404

    # Create a copy for recipient
    pdf_bytes = sender_doc.unredacted_pdf if unredacted else sender_doc.redacted_pdf
    new_doc = UserDocument(user_id=recipient.id, redacted_pdf=pdf_bytes)
    db.session.add(new_doc)
    db.session.commit()
    return jsonify({"success": True})

@app.route("/vault", methods=["GET"])
def get_vault():
    items = VaultItem.query.filter_by(user_id=current_user.id).order_by(VaultItem.order).all()
    return jsonify([{
        "id": item.id,
        "ciphertext": item.ciphertext,
        "iv": item.iv,
        "salt": item.salt
    } for item in items])

@app.route("/vault", methods=["POST"])
def vault_save():
    data = request.json
    item = VaultItem(
        user_id=current_user.id,
        ciphertext=data["ciphertext"],
        iv=data["iv"],
        salt=data["salt"]
    )
    db.session.add(item)
    db.session.commit()
    return jsonify({"status": "ok", "id": item.id})


@subscription_required
@app.route("/vault/order", methods=["POST"])
def save_vault_order():
    data = request.json  # should be an array of entry IDs in order
    for idx, entry_id in enumerate(data):
        item = VaultItem.query.filter_by(id=entry_id, user_id=current_user.id).first()
        if item:
            item.order = idx
    db.session.commit()
    return jsonify({"status": "ok"})


@subscription_required
@app.route("/vault/<int:id>", methods=["PUT"])
def vault_update(id):
    item = VaultItem.query.get_or_404(id)
    if item.user_id != current_user.id:
        return jsonify({"error": "Unauthorized"}), 403
    data = request.json
    item.ciphertext = data["ciphertext"]
    item.iv = data["iv"]
    item.salt = data["salt"]
    db.session.commit()
    return jsonify({"status": "updated"})

@app.route("/vault/<int:id>", methods=["DELETE"])
def vault_delete(vault_id):
    item = VaultItem.query.get_or_404(vault_id)
    if item.user_id != current_user.id:
        return jsonify({"error": "Unauthorized"}), 403
    db.session.delete(item)
    db.session.commit()
    return jsonify({"status": "deleted"})

@subscription_required
def regenerate_unredacted_pdf(session_id: str = None) -> bytes:
    """
    Regenerate the original (unredacted) PDF for a given user session.

    Args:
        session_id (str): Optional. If not provided, uses current session id.

    Returns:
        bytes: PDF file in bytes.
    """

    # Determine session id
    if session_id is None:
        session_id = session.get("user_id") or session.sid

    frames = User.get(session_id)
    if not frames or len(frames) == 0:
        raise ValueError("No original frames available to regenerate PDF")

    # Create a PDF in memory
    pdf_buffer = io.BytesIO()
    pdf_canvas = canvas.Canvas(pdf_buffer, pagesize=A4)
    width, height = A4

    for frame_b64 in frames:
        # Convert base64 to bytes
        img_bytes = base64.b64decode(frame_b64.split(",")[-1])

        # Save image to an in-memory buffer for ReportLab
        img_buffer = io.BytesIO(img_bytes)

        # Draw image onto PDF
        # Fit the image to page width while maintaining aspect ratio
        from PIL import Image
        img = Image.open(img_buffer)
        img_width, img_height = img.size

        # Scale image to fit A4
        scale = min(width / img_width, height / img_height)
        draw_width = img_width * scale
        draw_height = img_height * scale

        x = (width - draw_width) / 2
        y = (height - draw_height) / 2

        pdf_canvas.drawImage(img_buffer, x, y, draw_width, draw_height)
        pdf_canvas.showPage()  # new page for next frame

    pdf_canvas.save()
    pdf_bytes = pdf_buffer.getvalue()
    pdf_buffer.close()

    return pdf_bytes

@subscription_required
def re_redact_after_delay(session_id, delay_seconds):
    """
    Waits for delay_seconds, then re-redacts the PDF.
    If using Redis with expiry, this may be optional.
    """
    time.sleep(delay_seconds)
    pdf_entry = User.get(session_id)
    if not pdf_entry:
        return

    # Replace the unredacted PDF with the redacted one
    pdf_entry["unredacted"] = None
    # Optionally, notify the frontend that PDF is re-redacted

def generate_pdf_from_frames(self, frames, title="Redacted Document"):
    """
    frames: list of OpenCV image arrays
    Returns: PDF as BytesIO
    """
    pdf = FPDF()
    for frame in frames:
        # Convert OpenCV image (BGR) to RGB PIL
        img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(img_rgb)

        # Save temporary in memory
        buf = BytesIO()
        pil_img.save(buf, format='JPEG')
        buf.seek(0)

        # Add page to PDF
        pdf.add_page()
        pdf.image(buf, x=10, y=10, w=pdf.w - 20)

        # Save PDF to memory
        pdf_buffer = BytesIO()
        pdf.output(str(pdf_buffer))
        pdf_buffer.seek(0)
        return pdf_buffer

# Example consumer thread
def process_frames():
    while True:
        frame = frame_queue.get()
        if frame is None:
            continue

        # Example processing: convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # Insert ML, storage, or streaming logic here

# Start consumer thread
threading.Thread(target=process_frames, daemon=True).start()

# --- STRIPE PAYMENT -----
@app.route("/pay")
@login_required
def pay():
    # Fetch the public key from your server's environment
    pub_key = os.getenv("STRIPE_PUBLISHABLE_KEY")
    return render_template("pay.html", pub_key=pub_key)


@login_required
@app.route("/create-payment-intent", methods=["POST"])
def create_payment():
    try:
        data = request.get_json()
        item_id = data.get('items')[0].get('id')

        # --- Stripe Pricing Configuration ---
        # Match these IDs to your frontend data-id attributes
        PRICES = {
            "subscription_monthly": 1500,  # $15.00
            "token_pack_small": 500,  # $5.00
            "token_pack_large": 2500  # $25.00
        }

        amount = PRICES.get(item_id)
        if not amount:
            return jsonify({"error": "Invalid product selection"}), 400

        # Ensure user has a Stripe Customer ID
        if not current_user.stripe_customer_id:
            customer = stripe.Customer.create(email=current_user.email)
            current_user.stripe_customer_id = customer.id
            db.session.commit()

        # Create Payment Intent
        # 'automatic_payment_methods' handles cards, Apple Pay, etc.
        intent = stripe.PaymentIntent.create(
            amount=amount,
            currency="usd",
            customer=current_user.stripe_customer_id,
            automatic_payment_methods={"enabled": True},
            metadata={
                "user_id": current_user.id,
                "item_id": item_id
            }
        )

        return jsonify({'clientSecret': intent['client_secret']})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@login_required
@app.route('/webhook', methods=['POST'])
def webhook():
    payload = request.get_data()
    sig_header = request.headers.get('STRIPE_SIGNATURE')
    endpoint_secret = os.getenv("STRIPE_WEBHOOK_SECRET")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except Exception as e:
        return jsonify(success=False), 400

    # 1. Handle Successful Payments (Token Packs or First Sub Payment)
    if event['type'] == 'payment_intent.succeeded':
        intent = event['data']['object']
        user_id = intent.get('metadata', {}).get('user_id')
        item_id = intent.get('metadata', {}).get('item_id')

        if user_id:
            user = db.session.get(User, int(user_id))
            if user:
                # Logic for Token Packs
                if 'token_pack' in str(item_id):
                    increment = 60 if 'large' in item_id else 10
                    user.token_balance += increment

                # Logic for Subscriptions (Initial hit)
                if 'subscription' in str(item_id):
                    user.is_premium = True

                db.session.commit()

    # 2. Handle Recurring Subscription Invoices
    elif event['type'] == 'invoice.paid':
        invoice = event['data']['object']
        customer_id = invoice.get('customer')
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            user.is_premium = True
            db.session.commit()

    # 3. Handle Cancellations
    elif event['type'] == 'customer.subscription.deleted':
        subscription = event['data']['object']
        user = User.query.filter_by(stripe_customer_id=subscription.get('customer')).first()
        if user:
            user.is_premium = False
            db.session.commit()

    return jsonify(success=True), 200

@login_required
@app.route("/payment/success")
def payment_success():
    return render_template("payment_success.html")

@login_required
@app.route("/create-portal-session", methods=["POST"])
def create_portal_session():
    try:
        # The return_url is where users are sent when they click "Exit" in the portal
        return_url = url_for('pay', _external=True)

        # Create a session for the customer portal
        portal_session = stripe.billing_portal.Session.create(
            customer=current_user.stripe_customer_id,
            return_url=return_url,
        )
        return redirect(portal_session.url, code=303)

    except Exception as e:
        print(f"Error creating portal session: {e}")
        return jsonify(error="Could not open billing portal"), 500

# ----------------------
# Facebook OAuth
# ----------------------
"""oauth.register(
    name="facebook",
    client_id=os.environ["FACEBOOK_CLIENT_ID"],
    client_secret=os.environ["FACEBOOK_CLIENT_SECRET"],
    authorize_url="https://www.facebook.com/v18.0/dialog/oauth",
    access_token_url="https://graph.facebook.com/v18.0/oauth/access_token",
    userinfo_endpoint="https://graph.facebook.com/me?fields=id,name,email",
    client_kwargs={"scope": "email"},
)
"""
# ----------------------
# Instagram OAuth
# ----------------------
"""oauth.register(
    name="instagram",
    client_id=os.environ["INSTAGRAM_CLIENT_ID"],
    client_secret=os.environ["INSTAGRAM_CLIENT_SECRET"],
    authorize_url="https://api.instagram.com/oauth/authorize",
    access_token_url="https://api.instagram.com/oauth/access_token",
    client_kwargs={"scope": "user_profile"},
)
"""

class FourierTransform1DLayer(tf.keras.layers.Layer):
    def __init__(self):
        super(FourierTransform1DLayer, self).__init__()
        # Define the components of the layer here.
        self.kernel = np.random.random(size=128)

    # Create the state of the layer (weights)
    def build(self, input_shape):
        self.kernel = FourierTransform1DLayer.add_weight(self, shape=(128,), initializer="glorot_uniform")

    def call(self, inputs):
        # Implement what the layer does here.
        ft = tf.keras.ops.rfft(
            inputs)  # returns two tensors - one for real component of FT and another separate tensor for the imaginary part of the FT
        convolved_ft = convolve(self.kernel, ft[0], mode='same')
        return convolved_ft


class FourierTransform2DLayer(tf.keras.layers.Layer):
    def __init__(self):
        super(FourierTransform2DLayer, self).__init__()
        # Define the components of the layer here.
        self.kernel = np.random.random(size=(128, 128))

    # Create the state of the layer (weights)
    def build(self, input_shape):
        self.kernel = FourierTransform2DLayer.add_weight(self, shape=(128, 128), initializer="glorot_uniform")

    def call(self, inputs):
        # Implement what the layer does here.
        ft = tf.keras.ops.rfft(
            inputs)  # returns two tensors - one for real component of FT and another separate tensor for the imaginary part of the FT
        convolved_ft = convolve(self.kernel, ft[0], mode='same')
        return convolved_ft


class FourierTransform3DLayer(tf.keras.layers.Layer):
    def __init__(self):
        super(FourierTransform3DLayer, self).__init__()
        # Define the components of the layer here.
        self.kernel = np.random.random_sample((32, 128, 128))

    # Create the state of the layer (weights)
    def build(self, input_shape):
        self.kernel = FourierTransform3DLayer.add_weight(self, shape=(32, 128, 128), initializer="glorot_uniform")

    def call(self, inputs):
        # Implement what the layer does here.
        ft = tf.keras.ops.rfft(
            inputs)  # returns two tensors - one for real component of FT and another separate tensor for the imaginary part of the FT
        convolved_ft = convolve(self.kernel, ft[0], mode='same')
        return convolved_ft


random_data = np.random.random_sample(size=(128, 128, 128))

ft_layer = FourierTransform3DLayer()

output = ft_layer.call(random_data)

if ft_layer.built:
    print(True)


# Build an end-to-end transformer model
class IterativeTransformer(tf.keras.Model):
    def __init__(self):
        """Initialize an end-to-end transformer and layer definitions for the model"""
        super(IterativeTransformer, self).__init__()

        self.encoder_embedding = tf.keras.layers.Embedding(input_dim=100000, output_dim=128)
        self.encoder_query = tf.keras.random.normal(shape=[32, 128,
                                                           128])  # Final dim of query has to match output dim of layer passed into MultiHead Attention layer
        self.decoder_query = tf.keras.random.normal(
            shape=[32, 128, 128])  # dims 2 and 3 of query get added to respective dims of other layer in Add()
        self.key = tf.keras.random.normal(
            shape=[32, 128, 128])  # TO UPDATE: dim 1 of key/value should match the length of the input to call()
        self.value = tf.keras.random.normal(shape=[32, 128, 128])

        """Output dimension = (dim1 of key/value, dim2 of query, output layer dim)"""
        self.encoder_multi_head_attention = tf.keras.layers.MultiHeadAttention(num_heads=5, key_dim=128)
        self.encoder_dot = tf.keras.layers.Dot(axes=4)

        self.fourier_transform_2d_layer = FourierTransform2DLayer()

        self.lstm_layer = tf.keras.layers.LSTM(units=32)

        self.decoder_multi_head_attention = tf.keras.layers.MultiHeadAttention(num_heads=5,
                                                                               key_dim=128)  # key_dim has to match the first dimension of query, key and value amd the embedding input dim
        self.decoder_concat = tf.keras.layers.Concatenate()

        self.reshape = tf.keras.layers.Reshape(target_shape=(8, 2))
        self.reshape_2d_mha_layer = tf.keras.layers.Reshape(target_shape=(8, 4, 4, 128))
        self.reshape_encoder_dot_product = tf.keras.layers.Reshape(target_shape=(16384, 6144))

        self.dense_layer_one = tf.keras.layers.Dense(units=16, activation=tf.keras.activations.relu)
        self.dense_layer_two = tf.keras.layers.Dense(units=32, activation=tf.keras.activations.relu)
        self.output_layer = tf.keras.layers.Dense(units=1, activation=tf.keras.activations.exponential)

    def call(self, inputs, training=True):
        """Implement the forward pass of the end-to-end transformer"""
        c = self.encoder_embedding(inputs)
        z = self.encoder_multi_head_attention(query=self.encoder_query, key=self.key, value=self.value)
        b = self.reshape_2d_mha_layer(z)
        a = self.encoder_dot([c, b])
        a = self.reshape_encoder_dot_product(a)
        b = self.lstm_layer(a)
        """m = self.decoder_multi_head_attention(query=self.decoder_query, key=self.key, value=self.value)
        z = self.decoder_concat([b, m])
        y3 = self.fourier_transform_2d_layer.__call__(z)
        b = self.dense_layer_one(y3)
        d = self.reshape(b)
        d = self.dense_layer_two(d)
        a = self.lstm_layer(d)

        x2 = self.encoder_multi_head_attention(query=self.encoder_query, key=self.key, value=self.value)
        c = self.decoder_concat([a, x2])

        z = self.fourier_transform_2d_layer.__call__(c)
        b = self.dense_layer_one(z)
        a = self.reshape(b)
        a = self.dense_layer_two(a)
        d = self.lstm_layer(a)

        m = self.decoder_multi_head_attention(query=self.decoder_query, key=self.key, value=self.value)
        z = self.decoder_concat([d, m])

        e = self.fourier_transform_2d_layer.__call__(z)
        g = self.dense_layer_one(e)
        h = self.reshape(g)
        h = self.dense_layer_two(h)
        y4 = self.lstm_layer(h)

        z = self.encoder_multi_head_attention(query=self.encoder_query, key=self.key, value=self.value)
        a = self.decoder_concat([y4, z])

        y5 = self.fourier_transform_2d_layer.__call__(a)
        c = self.dense_layer_one(y5)
        e = self.reshape(c)
        e = self.dense_layer_two(e)
        d = self.lstm_layer(e)

        z = self.encoder_multi_head_attention(query=self.encoder_query, key=self.key, value=self.value)
        a = self.decoder_dot([d, z])

        y6 = self.fourier_transform_2d_layer.__call__(a)
        b = self.dense_layer_one(y6)
        c = self.reshape(b)
        c = self.dense_layer_two(c)
        d = self.lstm_layer(c)
        e = self.output_layer(d)"""

        return b

    def summary(self, line_length=None, positions=None, print_fn=None, expand_nested=False, show_trainable=False,
                layer_range=None):
        return super().summary(line_length, positions, print_fn, expand_nested, show_trainable, layer_range)

    def compile(self, optimizer=tf.keras.optimizers.Adam(), loss=tf.keras.losses.mse,
                loss_weights=None, metrics=None, weighted_metrics=None, run_eagerly=True,
                steps_per_execution=1, jit_compile='auto', auto_scale_loss=False):
        if metrics is None:
            metrics = [tf.keras.metrics.PrecisionAtRecall(0.8)]
        return super().compile(optimizer, loss, loss_weights, metrics, weighted_metrics, run_eagerly,
                               steps_per_execution, jit_compile, auto_scale_loss)


transformer = IterativeTransformer()

transformer.compile(optimizer=tf.keras.optimizers.Adam(), loss=tf.keras.losses.mse,
                    loss_weights=None, metrics=None, weighted_metrics=None, run_eagerly=True,
                    steps_per_execution=1, jit_compile='auto', auto_scale_loss=False)

"""# get the training dataset

training_dataset = tfds.load('lfw', split='train')

# feature extraction

data = training_dataset.as_numpy_iterator()

x = []

y = []

for thing in data:
    x.append(thing['image'])
    y.append(thing['label'])

dataset = tf.data.Dataset.from_tensor_slices((x, y))

transformer.fit(dataset, epochs=1)"""


import threading
from typing import Any, Dict

class RecommenderService:
    def __init__(self, recommender):
        self._recommender = recommender
        self._lock = threading.RLock()

    def infer(self, payload: Dict[str, Any]):
        """
        Thread-safe inference entrypoint.
        """
        with self._lock:
            # IMPORTANT: never mutate model state here
            return self._recommender.predict(payload)

# make a recommendation NN
class Recommender(tf.keras.Model):
    def __init__(self):
        super(Recommender, self).__init__()
        # Instantiate the layers of the model

        self.embedding = tf.keras.layers.Embedding(input_dim=1000, output_dim=64)

        self.lstm = tf.keras.layers.LSTM(units=64)

        self.merge = tf.keras.layers.Dot(axes=1)

        self.reshape = tf.keras.layers.Reshape((16, 4))

    def call(self, inputs):
        # Implement the forward pass of the model

        x1 = self.embedding.__call__(inputs)

        x2 = self.reshape.__call__(x1)

        x3 = self.lstm.__call__(x2)

        x4 = self.merge.__call__([x1, x3])

        return x4

    def recommend(
            self,
            explained_recs: List["ExplainableRecommendation"],
            context: "BuildUserHealthContext"
    ) -> List["ExplainableRecommendation"]:
        return sorted(
            explained_recs,
            key=lambda r: len(getattr(r, "evidence", [])),
            reverse=True
        )


recommender = Recommender()

recommender.compile(optimizer=tf.keras.optimizers.Adam(), loss=tf.keras.losses.binary_crossentropy,
                    metrics=[tf.keras.metrics.BinaryAccuracy()])

recommender_service = RecommenderService(recommender)

"""ds = load_dataset("qazisaad/news_recommendations_base_vectorized", split='train')

category_data = ds['category']

title_data = ds['title']

train_x = []

train_y = []

preprocess_text_layer = tf.keras.layers.TextVectorization(output_sequence_length=128)

preprocess_text_layer.adapt(category_data)

for item in category_data:
    train_x.append(preprocess_text_layer(item))

for item in title_data:
    train_y.append(preprocess_text_layer(item))
"""

import os
import cv2
import numpy as np
import base64
import tempfile
from io import BytesIO
from PIL import Image
from fpdf import FPDF
from flask import send_file, abort



class DocumentRedactor:
    def __init__(self):
        # Load lightweight objects immediately
        self.redactor = Redactor()
        self.vectorize = layers.TextVectorization()

        # Heavy dependency: lazy-loaded
        self._reader = None

    def _get_ocr_reader(self):
        """
        Lazy-load EasyOCR reader on first use.
        Safe for Cloud Run startup.
        """
        if self._reader is None:
            import easyocr
            self._reader = easyocr.Reader(['en'], gpu=False)
        return self._reader

    def process_camera_frame(self, image_np):
        """Redacts sensitive info from an OpenCV image array."""
        if image_np is None or image_np.size == 0:
            return image_np

        h, w = image_np.shape[:2]
        if h < 16 or w < 16:
            return image_np

        try:
            reader = self._get_ocr_reader()
            result = reader.readtext(image_np, detail=0)
            if not result:
                return image_np

            self.vectorize.adapt(result)
            preprocessed_text = self.vectorize(result)
            predicted_spots = self.redactor.predict_step(preprocessed_text)

            redacted_img = image_np.copy()
            for spot in predicted_spots:
                x1, y1, x2, y2 = [int(v) for v in spot]
                x1, x2 = max(0, x1), min(w, x2)
                y1, y2 = max(0, y1), min(h, y2)

                roi = redacted_img[y1:y2, x1:x2]
                if roi.size > 0 and (y2 - y1) >= 15 and (x2 - x1) >= 15:
                    redacted_img[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (15, 15), 0)
            return redacted_img
        except Exception:
            return image_np

    def process_frame_and_return_pdf(self, image_data_base64):
        import base64
        import numpy as np
        import cv2
        from flask import abort, send_file

        try:
            # 1. Clean the input: strip any whitespace or newlines from the start/end
            image_data_base64 = image_data_base64.strip()

            # 2. Extract only the actual base64 data
            if "," in image_data_base64:
                encoded = image_data_base64.split(",")[1]
            else:
                encoded = image_data_base64

            # 3. Fix padding if necessary
            missing_padding = len(encoded) % 4
            if missing_padding:
                encoded += '=' * (4 - missing_padding)

            # 4. Decode to bytes
            decoded_bytes = base64.b64decode(encoded)

            # 5. Convert to numpy and decode to image
            nparr = np.frombuffer(decoded_bytes, np.uint8)
            img_np = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        except Exception as e:
            # If the base64 itself is malformed
            return abort(400, description=f"Base64 Decode Error: {str(e)}")

        # 6. Final check: Did OpenCV successfully turn bytes into pixels?
        if img_np is None:
            return abort(400, description="Invalid image data provided")

        # Process as normal
        redacted_img = self.process_camera_frame(img_np)
        pdf_bytes = self.generate_pdf_from_frames([redacted_img])

        return send_file(
            pdf_bytes,
            mimetype="application/pdf",
            as_attachment=False,
            download_name="redacted_document.pdf"
        )

    def generate_pdf_from_frames(self, frames, title="Redacted Document"):
        # We import it here locally too, just to be 100% sure the scope has it
        import tempfile

        pdf = FPDF()
        for frame in frames:
            if frame is None: continue

            img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(img_rgb)

            # Use a context manager for the temp file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp:
                pil_img.save(tmp, format='JPEG')
                tmp_path = tmp.name

            try:
                pdf.add_page()
                pdf.image(tmp_path, x=10, y=10, w=pdf.w - 20)
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        pdf_output = pdf.output(dest='S')
        if isinstance(pdf_output, str):
            pdf_output = pdf_output.encode('latin-1')

        return BytesIO(pdf_output)

    def process_frame_and_return_pdf(self, image_data_base64):
        import base64
        import numpy as np
        import cv2

        try:
            # 1. Improved Split Logic
            if "," in image_data_base64:
                _, encoded = image_data_base64.split(",", 1)
            else:
                encoded = image_data_base64

            # 2. Fix potential padding issues
            missing_padding = len(encoded) % 4
            if missing_padding:
                encoded += '=' * (4 - missing_padding)

            # 3. Decode to bytes
            decoded_bytes = base64.b64decode(encoded)

            # 4. Convert to numpy array
            nparr = np.frombuffer(decoded_bytes, np.uint8)

            # 5. Decode to image
            img_np = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        except Exception as e:
            # This will show up in your pytest console if you run with -s
            print(f"DEBUG: Decoding failed with error: {e}")
            return abort(400, description=f"Base64 Decode Error: {str(e)}")

        if img_np is None:
            # If we get here, the bytes were valid Base64, but OpenCV didn't see an image
            return abort(400, description="Invalid image data provided")

        redacted_img = self.process_camera_frame(img_np)
        pdf_bytes = self.generate_pdf_from_frames([redacted_img])

        return send_file(
            pdf_bytes,
            mimetype="application/pdf",
            as_attachment=False,
            download_name="redacted_document.pdf"
        )


"""Build and train a NN for identification of PII. This will ultimately be used for automated redacting. -- SEE redactor CLASS"""


class FourierTransform1DLayer(tf.keras.layers.Layer):
    def __init__(self, **kwargs):
        # Define the components of the layer here.
        super().__init__(**kwargs)
        self.kernel = np.random.random(size=128)

    # Create the state of the layer (weights)
    def build(self, input_shape):
        self.kernel = FourierTransform1DLayer.add_weight(self, shape=(128,), initializer="glorot_uniform")

    def call(self, inputs):
        # Implement what the layer does here.
        ft = tf.keras.ops.rfft(
            inputs)  # returns two tensors - one for real component of FT and another separate tensor for the imaginary part of the FT
        convolved_ft = convolve(self.kernel, ft[0], mode='same')
        return convolved_ft


class FourierTransform2DLayer(tf.keras.layers.Layer):
    def __init__(self, **kwargs):
        # Define the components of the layer here.
        super().__init__(**kwargs)
        self.kernel = np.random.random(size=(128, 128))

    # Create the state of the layer (weights)
    def build(self, input_shape):
        self.kernel = FourierTransform2DLayer.add_weight(self, shape=(128, 128), initializer="glorot_uniform")

    def call(self, inputs):
        # Implement what the layer does here.
        ft = tf.keras.ops.rfft(
            inputs)  # returns two tensors - one for real component of FT and another separate tensor for the imaginary part of the FT
        convolved_ft = convolve(self.kernel, ft[0], mode='same')
        return convolved_ft


class FourierTransform3DLayer(tf.keras.layers.Layer):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Define the components of the layer here.
        self.kernel = np.random.random_sample((128, 128, 128))

    # Create the state of the layer (weights)
    def build(self, input_shape):
        self.kernel = FourierTransform3DLayer.add_weight(self, shape=(128, 128, 128), initializer="glorot_uniform")

    def call(self, inputs):
        # Implement what the layer does here.
        ft = tf.keras.ops.rfft(
            inputs)  # returns two tensors - one for real component of FT and another separate tensor for the imaginary part of the FT
        convolved_ft = convolve(self.kernel, ft[0], mode='same')
        return convolved_ft


random_data = np.random.random_sample(size=(128, 128, 128))

ft_layer = FourierTransform3DLayer()

output = ft_layer.call(random_data)

if ft_layer.built:
    print(True)


class Redactor(tf.keras.Model):

    def __init__(self):
        super().__init__()

        # Define the layers of the model here.
        super().__init__()
        self.encoder_embedding = tf.keras.layers.Embedding(input_dim=10000000, output_dim=128)
        self.encoder_query = tf.keras.random.normal(shape=[128, 128,
                                                           128])  # Final dim of query has to match output dim of layer passed into MultiHead Attention layer
        self.decoder_query = tf.keras.random.normal(
            shape=[128, 128, 128])  # dims 2 and 3 of query get added to respective dims of other layer in Add()
        self.key = tf.keras.random.normal(
            shape=[128, 128, 128])  # TO UPDATE: dim 1 of key/value should match the length of the input to call()
        self.value = tf.keras.random.normal(shape=[128, 128, 128])

        """Output dimension = (dim1 of key/value, dim2 of query, output layer dim)"""
        self.encoder_multi_head_attention = tf.keras.layers.MultiHeadAttention(num_heads=25, key_dim=128)
        self.encoder_dot = tf.keras.layers.Dot(axes=2)
        self.dot_2 = tf.keras.layers.Dot(axes=1)
        self.dot_3 = tf.keras.layers.Dot(axes=[1, 2])

        self.fourier_transform_3d_layer = FourierTransform3DLayer()

        self.decoder_multi_head_attention = tf.keras.layers.MultiHeadAttention(num_heads=25,
                                                                               key_dim=128)  # key_dim has to match the first dimension of query, key and value amd the embedding input dim

        self.dense_layer_one = tf.keras.layers.Dense(units=32, activation=tf.keras.activations.hard_shrink)
        self.dense_layer_two = tf.keras.layers.Dense(units=10, activation=tf.keras.activations.tanh)
        self.dense_layer_three = tf.keras.layers.Dense(units=64, activation=tf.keras.activations.linear)
        self.dense_layer_four = tf.keras.layers.Dense(units=32, activation=tf.keras.activations.sigmoid)
        self.dense_layer_five = tf.keras.layers.Dense(units=10, activation=tf.keras.activations.tanh)
        self.dense_layer_six = tf.keras.layers.Dense(units=64, activation=tf.keras.activations.log_softmax)
        self.dense_layer_seven = tf.keras.layers.Dense(units=16, activation=tf.keras.activations.hard_shrink)
        self.dense_layer_eight = tf.keras.layers.Dense(units=10, activation=tf.keras.activations.glu)
        self.dense_layer_nine = tf.keras.layers.Dense(units=389, activation=tf.keras.activations.linear)

        self.dense_layer_ten = tf.keras.layers.Dense(units=389, activation=tf.keras.activations.linear)

        self.flatten = tf.keras.layers.Flatten()

        self.dense_layer_eleven = tf.keras.layers.Dense(units=389, activation=tf.keras.activations.sigmoid)

    def call(self, inputs, training=False):
        # Implement the forward pass of the model here.
        c = self.encoder_embedding(inputs)

        m = self.decoder_multi_head_attention(query=self.decoder_query, key=self.key, value=self.value)
        z = self.encoder_dot([c, m])
        y3 = self.fourier_transform_3d_layer.__call__(z)
        b = self.dense_layer_one(y3)
        d = self.dense_layer_two(b)

        x2 = self.encoder_multi_head_attention(query=self.encoder_query, key=self.key, value=self.value)
        x2 = self.dot_2([x2, d])

        x2 = self.dense_layer_three(x2)
        x3 = self.dense_layer_four(x2)
        x3 = self.dense_layer_five(x3)
        x3 = self.dense_layer_six(x3)
        x3 = self.dense_layer_seven(x3)
        x3 = self.dense_layer_eight(x3)
        x3 = self.dense_layer_nine(x3)

        m = self.decoder_multi_head_attention(query=self.decoder_query, key=self.key, value=self.value)
        y3 = self.fourier_transform_3d_layer.__call__(x3)
        m = self.dot_3([y3, m])
        b = self.dense_layer_one(m)
        d = self.dense_layer_two(b)

        x2 = self.encoder_multi_head_attention(query=self.encoder_query, key=self.key, value=self.value)
        x2 = self.dot_2([x2, d])
        x2 = self.dense_layer_three(x2)
        x3 = self.dense_layer_four(x2)
        x3 = self.dense_layer_five(x3)
        x3 = self.dense_layer_six(x3)
        x3 = self.dense_layer_seven(x3)
        x3 = self.dense_layer_eight(x3)
        x3 = self.dense_layer_nine(x3)
        x3 = self.dense_layer_ten(x3)
        x3 = self.flatten(x3)
        x3 = self.dense_layer_eleven(x3)

        return x3


"""Create an LLM that can identify misinformation and tell you

not only if something is incorrect, but evaluate what about it

is inaccurate or misleading.

INPUT into LLM: Text

LLM OUTPUT: Text"""

import tensorflow as tf
import numpy as np


class Misinformation_Detector(tf.keras.Model):

    def __init__(self):
        super(Misinformation_Detector, self).__init__()
        self.dense_layer_one = tf.keras.layers.Dense(units=128, activation=tf.keras.activations.sigmoid)
        self.multihead_attention_layer = tf.keras.layers.MultiHeadAttention(num_heads=128, key_dim=128)
        self.query = tf.keras.random.normal((128, 128, 128))
        self.key = tf.keras.random.normal((128, 128, 128))
        self.value = tf.keras.random.normal((128, 128, 128))
        self.dot = tf.keras.layers.Dot(axes=1)
        self.dense_layer_two = tf.keras.layers.Dense(units=5, activation=tf.keras.activations.sigmoid)

    def call(self, inputs, training=True):
        x1 = self.dense_layer_one(inputs)
        x2 = self.multihead_attention_layer(self.query, self.key, self.value)
        x3 = self.dot([x1, x2])
        x2 = self.multihead_attention_layer(self.query, self.key, self.value)
        x3 = self.dot([x3, x2])
        x2 = self.multihead_attention_layer(self.query, self.key, self.value)
        x3 = self.dot((x2, x3))
        x2 = self.multihead_attention_layer(self.query, self.key, self.value)
        x3 = self.dot((x2, x3))
        x2 = self.multihead_attention_layer(self.query, self.key, self.value)
        x3 = self.dot((x2, x3))
        x2 = self.multihead_attention_layer(self.query, self.key, self.value)
        x3 = self.dot((x2, x3))

        x4 = self.dense_layer_two(x3)
        return x4


misinformation_detector = Misinformation_Detector()

vectorize_questions = tf.keras.layers.TextVectorization()

vectorize_answers = tf.keras.layers.TextVectorization()

"""Make a template that can generate a PDF that contains predictions from 'redactor'."""

"""Give each user a profile page using information from their profile in the database."""

"""Data source: https://huggingface.co/datasets/jxie/natural_questions"""

# Load OCR and Redactor model once at startup
ocr_reader = easyocr.Reader(['en'])
redactor_model = Redactor()


def apply_redactions_to_frame(frame_bytes: bytes) -> bytes:
    """Detect text via OCR, predict sensitive regions via Redactor, and redact them."""
    # Load frame into OpenCV image
    np_img = np.frombuffer(frame_bytes, np.uint8)
    img = cv2.imdecode(np_img, cv2.IMREAD_COLOR)

    # OCR to get text boxes
    ocr_results = ocr_reader.readtext(img, detail=1)  # returns (bbox, text, confidence)

    # Extract text only for ML model
    texts = [t[1] for t in ocr_results]
    if not texts:
        return frame_bytes  # nothing to redact

    # Preprocess text for model
    # For simplicity, assume your Redactor model can take a list of strings
    redacted_predictions = redactor_model.predict_step(texts)

    # Apply redactions on the image
    for idx, (bbox, _, _) in enumerate(ocr_results):
        if idx in redacted_predictions:
            # bbox = [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
            pts = np.array(bbox, np.int32).reshape((-1, 1, 2))
            cv2.fillPoly(img, [pts], color=(0, 0, 0))  # black mask

    # Encode back to JPEG
    _, buffer = cv2.imencode('.jpg', img)
    return buffer.tobytes()


def frames_to_pdf(frames_bytes_list):
    """Combine list of bytes images into multi-page PDF"""
    pdf_buffer = io.BytesIO()
    pdf_canvas = canvas.Canvas(pdf_buffer, pagesize=A4)
    width, height = A4

    for frame_bytes in frames_bytes_list:
        img = Image.open(io.BytesIO(frame_bytes))
        scale = min(width / img.width, height / img.height)
        draw_width, draw_height = img.width * scale, img.height * scale
        x, y = (width - draw_width) / 2, (height - draw_height) / 2
        # PIL Image -> Save to temp buffer for reportlab
        tmp_buf = io.BytesIO()
        img.save(tmp_buf, format="PNG")
        tmp_buf.seek(0)
        pdf_canvas.drawImage(tmp_buf, x, y, draw_width, draw_height)
        pdf_canvas.showPage()

    pdf_canvas.save()
    pdf_buffer.seek(0)
    return pdf_buffer.read()

@subscription_required
@app.route("/redact_frame_batch", methods=["POST"])
def redact_frame_batch():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.json
    frames_base64 = data.get("frames", [])
    if not frames_base64:
        return jsonify({"error": "No frames provided"}), 400

    redacted_frames_bytes = []
    for b64_frame in frames_base64:
        frame_bytes = base64.b64decode(b64_frame.split(",")[-1])
        redacted_bytes = apply_redactions_to_frame(frame_bytes)
        redacted_frames_bytes.append(redacted_bytes)

    # Combine into PDF
    pdf_bytes = frames_to_pdf(redacted_frames_bytes)

    # Save PDF to database
    doc = UserDocument(user_id=user.id, redacted_pdf=pdf_bytes)
    db.session.add(doc)
    db.session.commit()

    return send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf")

@subscription_required
@app.route("/api/recommend", methods=["POST"])
def recommend():
    if not request.is_json:
        return jsonify({"error": "JSON required"}), 400

    payload = request.get_json()

    try:
        result = recommender_service.infer(payload)
        return jsonify({"recommendations": result})
    except Exception as e:
        app.logger.exception("Inference failed")
        return jsonify({"error": "Inference error"}), 500

@subscription_required
@app.route("/api/recommend/stream", methods=["POST"])
def recommend_stream():
    payload = request.get_json()


from flask import render_template, request, jsonify, url_for
from models import User, PasswordResetToken

@app.route("/auth/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        # Handle both JSON (AJAX) and Form data (Browser)
        if request.is_json:
            data = request.get_json()
            email = data.get("email")
        else:
            email = request.form.get("email")

        user = User.query.filter_by(email=email).first()

        if user:
            # 1. Generate the raw string token
            reset_token = secrets.token_urlsafe(32)

            # 2. Save it to the database
            PasswordResetToken.generate_password_reset(user, token=reset_token)

            # 3. Build the URL dynamically
            # If FRONTEND_URL is set in .env, use it. Otherwise, let Flask build it.
            base_url = os.getenv("FRONTEND_URL")
            if base_url:
                # Ensure we don't end up with double slashes
                reset_url = f"{base_url.rstrip('/')}/auth/reset-password?token={reset_token}"
            else:
                # _external=True generates the absolute URL (http://domain.com/path)
                reset_url = url_for('reset_password', token=reset_token, _external=True)

            # 4. Send the email
            PasswordResetToken.send_reset_email(user.email, reset_url)

        # Response handling for both API and Form submissions
        message = "If an account exists with that email, a reset link has been sent."
        if request.is_json:
            return jsonify({"status": message})

        return render_template("auth/forgot_password.html", message=message)

    # This handles the GET request (showing the page)
    return render_template("auth/forgot_password.html")

@app.route("/auth/reset-password", methods=["GET", "POST"], strict_slashes=False)
def reset_password():
    if request.method == "GET":
        token = request.args.get("token")
        if not token:
            # Matches: templates/auth/forgot_password.html
            return render_template("auth/forgot_password.html", error="Invalid link.")

        # Matches: templates/auth/password.html
        return render_template("auth/password.html", token=token)

    # POST: Handle the actual password update
    data = request.get_json()
    token = data.get("token")
    new_password = data.get("password")

    try:
        # This should return the user_id associated with the valid token
        user_id = PasswordResetToken.consume_password_reset_token(token)
        user = db.session.get(User, user_id)

        if not user:
            return jsonify({"error": "User not found"}), 404

        # Update the existing record
        user.password_hash = PasswordResetToken.hash_password(new_password)
        db.session.commit()

        return jsonify({"status": "success", "message": "Password updated successfully."})

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Link expired or invalid."}), 400

import stripe

@app.get("/profile/export")
def export_profile():
    access.has_premium_access(current_user)

    data = {
        "user": {
            "email": current_user.email,
            "wallet_balance": current_user.wallet_balance
        },
        "activity": [
            {
                "type": a.type,
                "description": a.description,
                "created_at": a.created_at.isoformat()
            }
            for a in current_user.activities.all()
        ]
    }

    return jsonify(data)

# ============================
# app.py — SECURE PDF BACKEND
# ============================

import uuid
from datetime import datetime, timezone
from models import Group, GroupMember
from typing import Optional
# ----------------------------
# Helpers

def require_local_account():
    if not current_user.is_authenticated or not current_user.is_local:
        abort(403, "Local account required")


def get_membership(group: Group) -> GroupMember | None:
    return GroupMember.query.filter_by(
        group_id=group.id,
        user_id=current_user.id
    ).first()


@subscription_required
def encrypt_pdf(data: bytes) -> bytes:
    return fernet.encrypt(data)

@subscription_required
def decrypt_pdf(data: bytes) -> bytes:
    return fernet.decrypt(data)

from models import User
@subscription_required
def watermark_pdf(pdf_bytes: bytes, user: User) -> bytes:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    text = f"""CONFIDENTIAL
User: {user.username}
Email: {user.email}
"""

    for page in doc:
        page.insert_text(
            (72, page.rect.height - 72),
            text,
            fontsize=8,
            color=(0.6, 0.6, 0.6),
            overlay=True
        )

    out = BytesIO()
    doc.save(out)
    doc.close()
    return out.getvalue()

# --------------------------------------------------
# PER-CALL KEY GENERATION
# --------------------------------------------------

def generate_pdf_key() -> bytes:
    """
    Generates a one-time key for encrypting a single PDF
    """
    return Fernet.generate_key()


def wrap_pdf_key(pdf_key: bytes) -> bytes:
    """
    Encrypt the per-PDF key using the master key
    """
    return master_fernet.encrypt(pdf_key)


def unwrap_pdf_key(wrapped_key: bytes) -> bytes:
    """
    Decrypt the per-PDF key using the master key
    """
    return master_fernet.decrypt(wrapped_key)


# --------------------------------------------------
# PDF ENCRYPT / DECRYPT
# --------------------------------------------------

def encrypt_pdf(pdf_bytes: bytes) -> tuple[bytes, bytes]:
    """
    Encrypt PDF with a fresh key
    Returns: (encrypted_pdf, wrapped_key)
    """
    pdf_key = generate_pdf_key()
    pdf_fernet = Fernet(pdf_key)

    encrypted_pdf = pdf_fernet.encrypt(pdf_bytes)
    wrapped_key = wrap_pdf_key(pdf_key)

    return encrypted_pdf, wrapped_key


def decrypt_pdf(encrypted_pdf: bytes, wrapped_key: bytes) -> bytes:
    """
    Decrypt PDF using wrapped per-PDF key
    """
    pdf_key = unwrap_pdf_key(wrapped_key)
    pdf_fernet = Fernet(pdf_key)

    return pdf_fernet.decrypt(encrypted_pdf)


# --------------------------------------------------
# OPTIONAL: DEBUG / DEV ONLY (.env EXPORT)
# --------------------------------------------------


from io import BytesIO

from flask import request, abort, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, current_user
)

from cryptography.fernet import Fernet
import fitz  # PyMuPDF
import enum

key = Fernet.generate_key()
fernet = Fernet(key)

# --- Argon2 Password Hasher ---
import flask_argon2
ph = PasswordHasher()

# --- FIDO2 / Passkey Setup ---
rp = PublicKeyCredentialRpEntity(name="Apollo AI", id="yourapp.com")
server = Fido2Server(rp)

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")
"""
@app.route("/goals")
def goals():
    return render_template("goals.html")

@app.route("/lab_results")
def lab_results():
    return render_template("lab_results.html")

@app.route("/nutrition")
def nutrition():
    return render_template("nutrition.html")

@app.route("/exercise")
def exercise():
    return render_template("exercise.html")"""

@app.get("/api/notifications")
def get_notifications():
    access.has_premium_access(current_user)

    notifications = (
        app_services.notifications.query
        .filter_by(user_id=current_user.id)
        .order_by(app_services.notifications.created_at.desc())
        .limit(20)
        .all()
    )

    return {
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "type": n.type,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat()
            } for n in notifications
        ]
    }

@app.get("/api/notifications/unread-count")
def unread_notifications():
    count = (
        models.Notification.query
        .filter_by(user_id=current_user.id, is_read=False)
        .count()
    )
    return {"count": count}

@app.post("/api/notifications/read")
def mark_notification_read():
    notif_id = request.json["id"]

    n = models.Notification.query.get_or_404(notif_id)
    if n.user_id != current_user.id:
        abort(403)

    n.is_read = True
    db.session.commit()

    return {"status": "ok"}

@app.context_processor
def inject_user_status():
    if current_user.is_authenticated:
        return dict(
            currentUserIsPaid=current_user.is_paid,
            currentUserIsLocal=current_user.auth_provider=="local"
        )
    return dict(currentUserIsPaid=False, currentUserIsLocal=False)


class EvidenceHarvester:
    SEARCH_QUERIES = {
        "exercise": "physical activity health outcomes",
        "diet": "dietary patterns metabolic health",
        "sleep": "sleep duration health outcomes"
    }

    def search_pubmed(self, query: str, since_year: int, topic: str):
        """
        Uses NCBI E-utilities API
        """
        # pseudo-code (real implementation uses requests)
        articles = []

        for article in PubMed.search(query, since_year):
            articles.append({
                "title": article.title,
                "authors": article.authors,
                "journal": article.journal,
                "year": article.year,
                "abstract": article.abstract,
                "doi": article.doi,
                "url": article.url,
                "topic": topic,
                "source": "pubmed"
            })

        return articles

    def fetch_new_studies(self, since_year: int = 2020):
        results = []

        for topic, query in self.SEARCH_QUERIES.items():
            results.extend(
                self.search_pubmed(query, since_year, topic)
            )

        return results


from models import EvidenceSource, MedicalEvidence
class EvidenceValidator:

    HIGH_IMPACT_JOURNALS = {
        "The Lancet",
        "JAMA",
        "NEJM",
        "BMJ"
    }

    def score(self, article: dict) -> float:
        score = 0.0

        # Recency
        score += max(0, 5 - (datetime.now(timezone.utc).year - article["year"]))

        # Journal quality
        if article["journal"] in self.HIGH_IMPACT_JOURNALS:
            score += 5

        # Has DOI
        if article.get("doi"):
            score += 2

        return min(score, 10.0)

    def store_evidence(self, article: dict):
        if MedicalEvidence.query.filter_by(doi=article["doi"]).first():
            return

        evidence = MedicalEvidence(
            title=article["title"],
            authors=article["authors"],
            journal=article["journal"],
            year=article["year"],
            abstract=article["abstract"],
            url=article["url"],
            doi=article["doi"],
            topic=article["topic"],
            source=article["source"],
            credibility_score=EvidenceValidator().score(article)
        )

        db.session.add(evidence)
        db.session.commit()

    def get_evidence_for_topic(self, topic: str, min_score: float = 6.0):
        return models.MedicalEvidence.query.filter(
            models.MedicalEvidence.topic == topic,
            models.MedicalEvidence.credibility_score >= min_score
        ).order_by(
            models.MedicalEvidence.year.desc(),
            models.MedicalEvidence.credibility_score.desc()
        ).limit(3).all()

    def attach_evidence(self, rec_text: str) -> list[EvidenceSource]:
        sources = []

        if "exercise" in rec_text.lower():
            studies = EvidenceValidator.get_evidence_for_topic(EvidenceValidator(), "exercise")
        elif "diet" in rec_text.lower():
            studies = EvidenceValidator.get_evidence_for_topic(EvidenceValidator(), "diet")
        elif "sleep" in rec_text.lower():
            studies = EvidenceValidator.get_evidence_for_topic(EvidenceValidator(), "sleep")
        else:
            studies = []

        for s in studies:
            sources.append(EvidenceSource(
                title=s.title,
                organization=s.journal,
                year=s.year,
                url=s.url
            ))

        return sources

from enum import Enum


class SafetyDecision(Enum):
    ALLOW = "allow"
    ALLOW_WITH_WARNING = "allow_with_warning"
    BLOCK = "block"


from models import SafetyFlag

class SafetyDecisionEngine:
    """
    Enforces priority:
    BLOCK > CAUTION > INFO
    """

    def decide(self, safety_flags: list[SafetyFlag]) -> SafetyDecision:
        if any(flag.level == "block" for flag in safety_flags):
            return SafetyDecision.BLOCK

        if any(flag.level == "caution" for flag in safety_flags):
            return SafetyDecision.ALLOW_WITH_WARNING

        return SafetyDecision.ALLOW

# =======
# Legal stuff
# ========

from app_services import access, legal_service, pdf_service

@app.route("/terms")
def terms():
    return render_template("terms.html")

@app.route("/eula")
def eula():
    return render_template("eula.html")

def save_agreement_pdf(user, hash_value):
    file_path = f"/agreements/{user.id}_{hash_value}.pdf"
    doc = SimpleDocTemplate(file_path)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph("Apollo AI Agreement Snapshot", styles["Heading1"]))
    elements.append(Paragraph(f"User: {user.email}", styles["Normal"]))
    elements.append(Paragraph(f"Hash: {hash_value}", styles["Normal"]))

    doc.build(elements)

# ==============================
# RE-CONSENT ROUTE
# ==============================
from flask import render_template, request, redirect, url_for, flash
from flask_login import current_user
from extensions import db
from app_services import pdf_service
from models import UserAgreement
import hashlib
import geoip2.database  # optional: for country detection
from app_services.pdf_service import PDFService

@app.route("/re-consent", methods=["GET", "POST"])
@login_required
def re_consent():
    # Centralized version fetching to ensure consistency
    tos_v = str(app.config.get("TOS_VERSION", "1.0.0"))
    eula_v = str(app.config.get("EULA_VERSION", "1.0.0"))
    privacy_v = str(app.config.get("PRIVACY_VERSION", "1.0.0"))

    if request.method == "POST":
        # 1. Document & PDF Generation
        combined_text = f"{tos_v}-{eula_v}-{privacy_v}"
        doc_hash = hashlib.sha256(combined_text.encode()).hexdigest()

        html_content = render_template(
            "re_consent.html",
            tos_version=tos_v,
            eula_version=eula_v,
            privacy_version=privacy_v,
            user=current_user
        )

        pdf_service = PDFService()
        pdf_path = pdf_service.save_pdf(html_content)
        actual_pdf_hash = pdf_service.compute_file_hash(pdf_path, "sha256")

        # 2. GeoIP Logic
        ip_address = request.remote_addr
        country = "Unknown"
        try:
            with geoip2.database.Reader("GeoLite2-Country.mmdb") as reader:
                response = reader.country(ip_address)
                country = response.country.name
        except Exception:
            pass

        # 3. Create and Save the Agreement
        user_agreement = UserAgreement(
            user_id=current_user.id,
            tos_version=tos_v,
            eula_version=eula_v,
            privacy_version=privacy_v,
            document_hash=doc_hash,
            pdf_hash=actual_pdf_hash,
            pdf_snapshot_path=pdf_path,
            ip_address=ip_address,
            user_agent=request.headers.get("User-Agent"),
            country=country,
            created_at=datetime.now(timezone.utc)
        )

        db.session.add(user_agreement)
        db.session.commit()

        # 4. CRITICAL: Clear the session cache
        # This forces the 'before_request' hook to see the record we just committed
        db.session.expire_all()

        flash("Thank you! Your consent has been recorded.", "success")
        return redirect(url_for("dashboard"))

    # GET request: Render the form
    return render_template(
        "re_consent.html",
        tos_version=tos_v,
        eula_version=eula_v,
        privacy_version=privacy_v
    )

import os

SECRET_KEY = os.environ["SECRET_KEY"]

SHARE_LINK_MAX_AGE = 60 * 60 * 24 * 90  # 90 days

@app.after_request
def secure_headers(resp):

    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Pragma"] = "no-cache"

    # HUGE privacy win
    resp.headers["Referrer-Policy"] = "no-referrer"

    # Stops MIME sniff attacks
    resp.headers["X-Content-Type-Options"] = "nosniff"

    # Clickjacking protection
    resp.headers["X-Frame-Options"] = "DENY"

    return resp

@app.post("/share/revoke/<uuid:snapshot_id>")
def revoke(snapshot_id):

    snapshot = models.SharedPlanSnapshot.query.get_or_404(snapshot_id)

    # Ownership check — prevents horizontal privilege escalation
    if snapshot.owner_user_id != current_user.id:
        abort(403)

    # Prevent double-revoke enumeration behavior
    if not snapshot.is_active:
        abort(404)

    snapshot.is_active = False
    snapshot.revoked_at = datetime.now(timezone.utc)

    db.session.commit()

    return jsonify({"status": "revoked"})

import io
from flask import send_file

# --- API: Fetch User's Redacted Documents ---
@app.route("/api/user/documents")
@login_required
@subscription_required
def get_user_documents():
    # Fetch documents belonging to the user from the UserDocument table
    docs = UserDocument.query.filter_by(user_id=current_user.id).order_by(UserDocument.created_at.desc()).all()

    return jsonify({
        "items": [
            {
                "id": d.id,
                "filename": d.filename or f"redacted_report_{d.id}.pdf",
                "created_at": d.created_at.isoformat()
            } for d in docs
        ]
    })


# --- Action: Generate Redacted Report (With Token Deduction) ---
@app.route("/generate-redacted-report", methods=["POST"])
@login_required
@subscription_required
def generate_report():
    # If using tokens for specific one-off actions even for premium:
    # if current_user.token_balance < 1:
    #     return jsonify({"error": "Insufficient tokens"}), 403

    try:
        # 1. Your existing redaction logic here (redactor model processing)
        # pdf_blob = redactor.process_batch(current_user.id)

        # 2. Save to Database
        new_doc = UserDocument(
            user_id=current_user.id,
            # redacted_pdf=pdf_blob,
            # CHANGE: Use now(timezone.utc) instead of utcnow()
            created_at=datetime.now(timezone.utc)
        )

        # 3. Deduct Token if applicable (Optional based on your tier logic)
        if current_user.token_balance > 0:
            current_user.token_balance -= 1

        db.session.add(new_doc)
        db.session.commit()

        return jsonify({"status": "success", "message": "Report generated."})

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


# --- Action: Download PDF ---
@app.route("/download/<int:doc_id>")
@login_required
@subscription_required
def download_pdf(doc_id):
    doc = db.session.get(UserDocument, doc_id)

    if not doc or doc.user_id != current_user.id:
        abort(404)

    return send_file(
        io.BytesIO(doc.redacted_pdf),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"redacted_{doc_id}.pdf"
    )



# ------------------------
# Main
# ------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)

"""Citation for the SNLI dataset

    @inproceedings{snli:emnlp2015,
    Author = {Bowman, Samuel R. and Angeli, Gabor and Potts, Christopher, and Manning, Christopher D.},
    Booktitle = {Proceedings of the 2015 Conference on Empirical Methods in Natural Language Processing (EMNLP)},
    Publisher = {Association for Computational Linguistics},
    Title = {A large annotated corpus for learning natural language inference},
    Year = {2015}
    }
    """

# See PyCharm help at https://www.jetbrains.com/help/pycharm/
