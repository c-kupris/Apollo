# models.py
import hashlib
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import timedelta, datetime, timezone
from argon2 import PasswordHasher
from flask_login import UserMixin

from extensions import db

ph = PasswordHasher()

# =========================
# USER
# =========================

# The bridge table
user_plans = db.Table('user_plans',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id')),
    db.Column('plan_id', db.Integer, db.ForeignKey('health_plan.id'))
)
class User(db.Model, UserMixin):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), nullable=False, unique=True)
    name = db.Column(db.String(255))
    password_hash = db.Column(db.String(255))
    is_paid = db.Column(db.Boolean, default=False)
    subscription_status = db.Column(db.String(50), default="inactive")
    auth_provider = db.Column(db.String(50), default="local")
    wallet_balance = db.Column(db.Integer, default=0)
    stripe_customer_id = db.Column(db.String(255))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    is_premium = db.Column(db.Boolean, default=False)
    token_balance = db.Column(db.Integer, default=0)
    last_payment_id = db.Column(db.String(255))

    @property
    def has_active_subscription(self):
        """Used by the @subscription_required decorator"""
        return self.is_premium

    vault_items = db.relationship('VaultItem', backref='owner', lazy='dynamic')
    health_contexts = db.relationship('BuildUserHealthContext', backref='user', lazy='dynamic')

    # Relationships
    notifications = db.relationship("Notification", back_populates="user", lazy="dynamic")
    password_reset_tokens = db.relationship("PasswordResetToken", back_populates="user", lazy="dynamic")

    # Password helpers
    def set_password(self, password: str):
        self.password_hash = ph.hash(password)

    def check_password(self, password: str) -> bool:
        if not self.password_hash:
            return False
        try:
            return ph.verify(self.password_hash, password)
        finally:
            return False

    def log_activity(self, action, description=None):
        # This assumes you create an ActivityLog model
        print(f"User {self.email} performed {action}: {description}")

    def __repr__(self):
        return f"<User {self.email}>"

class UserDocument(db.Model):
    __tablename__ = 'user_document' # or 'UserDocument'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    filename = db.Column(db.String(255))
    redacted_pdf = db.Column(db.LargeBinary) # Stores the actual file content
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# =========================
# NOTIFICATIONS
# =========================
class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", back_populates="notifications")

    @classmethod
    def notify(cls, user, title, message):
        n = cls(user_id=user.id, title=title, message=message)
        db.session.add(n)
        return n


# =========================
# PASSWORD RESET
# =========================
class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    token = db.Column(db.String(255), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="password_reset_tokens")

    @classmethod
    def generate_password_reset(cls, user, token):
        # Calculate expiration (e.g., 2 hours from now)
        now = datetime.now(timezone.utc)
        expiration = now + timedelta(hours=2)

        # Create the record
        reset_token = cls(
            user_id=user.id,
            token=token,
            created_at=now,
            expires_at=expiration  # This fixes the Null error
        )

        db.session.add(reset_token)
        db.session.commit()
        return reset_token

    def is_expired(self):
        return datetime.utcnow() > self.expires_at

    @classmethod
    def consume_password_reset_token(cls, token_string):
        """
        Validates the token, ensures it's not expired,
        and returns the associated user_id.
        """
        # 1. Find the token in the DB
        record = cls.query.filter_by(token=token_string).first()

        if not record:
            raise ValueError("Token not found.")

        # 2. Check if it has expired
        # Note: Ensure expires_at was saved as a timezone-aware UTC datetime
        if record.expires_at < datetime.now(timezone.utc):
            db.session.delete(record)  # Optional: Clean up expired tokens
            db.session.commit()
            raise ValueError("Token has expired.")

        # 3. Success! Return the user_id and delete the token (so it can't be used again)
        user_id = record.user_id
        db.session.delete(record)
        db.session.commit()

        return user_id

    @classmethod
    def send_reset_email(cls, user_email, reset_url):
        """
        Sends a branded HTML email to the user with their reset link.
        """
        sender_email = os.getenv("MAIL_USERNAME")
        password = os.getenv("MAIL_PASSWORD")

        message = MIMEMultipart("alternative")
        message["Subject"] = "Reset Your Apollo AI Password"
        message["From"] = f"Apollo AI <{sender_email}>"
        message["To"] = user_email

        # Professional HTML body
        html = f"""
            <html>
              <body style="font-family: sans-serif; color: #333;">
                <div style="max-width: 600px; margin: auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px;">
                  <h2 style="color: #4fa3ff;">Apollo AI</h2>
                  <p>Hello,</p>
                  <p>We received a request to reset your password. Click the button below to choose a new one. This link will expire in 1 hour. Be sure to check your Junk Mail for the reset email.</p>
                  <div style="text-align: center; margin: 30px 0;">
                    <a href="{reset_url}" 
                       style="background-color: #4fa3ff; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; font-weight: bold;">
                       Reset Password
                    </a>
                  </div>
                  <p style="font-size: 0.8rem; color: #777;">If you did not request this, you can safely ignore this email.</p>
                </div>
              </body>
            </html>
            """
        message.attach(MIMEText(html, "html"))

        try:
            # Standard SMTP setup (Example for Gmail/Outlook/SendGrid)
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(sender_email, password)
                server.sendmail(sender_email, user_email, message.as_string())
            print(f"Reset email sent to {user_email}")
        except Exception as e:
            print(f"Failed to send email: {e}")


# =========================
# VAULT
# =========================
class VaultItem(db.Model):
    __tablename__ = "vault_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    data = db.Column(db.JSON, nullable=False)
    is_encrypted = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    tags = db.Column(db.JSON, nullable=True)


# =========================
# EXPLAINABLE RECOMMENDATION
# =========================
class ExplainableRecommendation(db.Model):
    __tablename__ = "explainable_recommendations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    recommendation_text = db.Column(db.Text, nullable=False)
    explanation_text = db.Column(db.Text, nullable=True)
    model_version = db.Column(db.String(50))
    confidence_score = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class HealthPlan(db.Model):
    __tablename__ = 'health_plan'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))


class BuildUserHealthContext(db.Model):
    __tablename__ = "health_contexts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    context_data = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# =========================
# GROUPS (Many-to-Many Fix)
# =========================
class GroupMember(db.Model):
    __tablename__ = "group_members"
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


class Group(db.Model):
    __tablename__ = "groups"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    owner = db.relationship("User", backref="owned_groups")

    # This allows group.members = [user_objects] to work in your routes
    members = db.relationship(
        "User",
        secondary="group_members",
        backref=db.backref("group_memberships", lazy="dynamic")
    )


class UserAgreement(db.Model):
    __tablename__ = "user_agreements"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    # Multi-version tracking (Stored as String to handle '1.1', '1.0.2', etc.)
    tos_version = db.Column(db.String(20))
    eula_version = db.Column(db.String(20))
    privacy_version = db.Column(db.String(20))

    # Hash of the combined document content
    document_hash = db.Column(db.String(64), nullable=False)

    # PDF snapshot storage
    pdf_hash = db.Column(db.String(64))
    pdf_snapshot_path = db.Column(db.String(255))

    # Compliance Data
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(255))
    country = db.Column(db.String(100))

    # Modern timezone-aware UTC timestamp
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def is_current(self, config):
        """
        Validates if the stored versions match the current application requirements.
        - Casts to str() to prevent float vs string mismatches (e.g., 1.1 == '1.1').
        - Uses uppercase keys to match your global enforcement hook.
        """
        if not config:
            return False

        return (
                str(self.tos_version) == str(config.get("TOS_VERSION")) and
                str(self.eula_version) == str(config.get("EULA_VERSION")) and
                str(self.privacy_version) == str(config.get("PRIVACY_VERSION"))
        )

    def save_pdf_snapshot(self, pdf_bytes: bytes, storage_dir: str):
        """
        Saves the PDF to disk, computes the hash for integrity, and updates the record.
        """
        if not os.path.exists(storage_dir):
            os.makedirs(storage_dir, exist_ok=True)

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        filename = f"user_{self.user_id}_agreement_{timestamp}.pdf"
        filepath = os.path.join(storage_dir, filename)

        with open(filepath, "wb") as f:
            f.write(pdf_bytes)

        computed_pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()

        self.pdf_snapshot_path = filepath
        self.pdf_hash = computed_pdf_hash
        db.session.commit()
        return filepath, computed_pdf_hash

    @classmethod
    def compute_document_hash(cls, tos_text: str, eula_text: str, privacy_text: str):
        """
        Generates a SHA256 hash representing the combined state of all legal texts.
        """
        combined = (tos_text + eula_text + privacy_text).encode("utf-8")
        return hashlib.sha256(combined)

class HealthPlanRecommendation(db.Model):
    __tablename__ = 'health_plan_recommendation'
    id = db.Column(db.Integer, primary_key=True)

    # FIX: Ensure this column has the ForeignKey constraint
    health_plan_id = db.Column(db.Integer, db.ForeignKey('health_plan.id'), nullable=False)

    # This relationship was likely failing because the line above was missing 'db.ForeignKey'
    health_plan = db.relationship('HealthPlan', backref='recommendations')

class GrantServiceAccess(db.Model):
    __tablename__ = "grant_service_access"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    service_name = db.Column(db.String(255), nullable=False)
    access_level = db.Column(db.String(50), nullable=True)
    granted_by = db.Column(db.String(255), nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    notes = db.Column(db.Text, nullable=True)


class MedicalEvidence(db.Model):
    __tablename__ = "medical_evidence"
    id = db.Column(db.Integer, primary_key=True)  # Don't forget the PK!

    source_id = db.Column(db.Integer, db.ForeignKey('evidence_sources.id'))

    # Points to the VARIABLE NAME 'evidences' in the EvidenceSource class
    source = db.relationship("EvidenceSource", back_populates="evidences")


class EvidenceSource(db.Model):
    __tablename__ = "evidence_sources"
    id = db.Column(db.Integer, primary_key=True)
    # ... (other columns) ...

    # Points to the VARIABLE NAME 'source' in the MedicalEvidence class
    evidences = db.relationship(
        "MedicalEvidence",
        back_populates="source",
        cascade="all, delete-orphan",
        lazy="dynamic"
    )

class SafetyFlag(db.Model):
    __tablename__ = "safety_flags"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    resolved = db.Column(db.Boolean, default=False, nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    flagged_by = db.Column(db.String(255), nullable=True)  # optional: admin or system
    severity = db.Column(db.String(50), nullable=True)     # e.g., low, medium, high
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    # Relationship to User
    user = db.relationship("User", backref=db.backref("safety_flags", lazy="dynamic"))

    def mark_resolved(self, resolver: str = None):
        """Mark this flag as resolved."""
        self.resolved = True
        self.resolved_at = datetime.utcnow()
        if resolver:
            self.flagged_by = resolver
        db.session.commit()

    def __repr__(self):
        return f"<SafetyFlag user_id={self.user_id} reason={self.reason[:20]} resolved={self.resolved}>"

import uuid


class SharedPlanSnapshot(db.Model):
    __tablename__ = "shared_plan_snapshots"

    # Use String(36) to accommodate the standard UUID format (32 chars + 4 hyphens)
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Combined your two definitions into one MySQL-compatible String column
    owner_user_id = db.Column(db.String(36), nullable=False, index=True)

    encrypted_blob = db.Column(db.LargeBinary, nullable=False)

    # Use utcnow without () so it calls the function at the time of insertion
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    expires_at = db.Column(db.DateTime, index=True)

    is_active = db.Column(db.Boolean, default=True, index=True)
    revoked_at = db.Column(db.DateTime)

    password_hash = db.Column(db.String(255))

    view_count = db.Column(db.Integer, default=0)

class ShareAuditLog(db.Model):

    __tablename__ = "share_audit_log"

    id = db.Column(db.Integer, primary_key=True)

    # Use String(36) to match the ID in the SharedPlanSnapshot table
    # This prevents the 1064 Syntax Error
    snapshot_id = db.Column(db.String(36), index=True)

    event_type = db.Column(db.String(50))
    ip_hash = db.Column(db.String(128))
    user_agent = db.Column(db.String(500))

    # Pass the function name (datetime.utcnow) without parentheses
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)


class UserConsent(db.Model):
    __tablename__ = "user_consent"

    # Switched UUID to String(36) for MySQL compatibility
    user_id = db.Column(db.String(36), primary_key=True)

    feature = db.Column(db.String(50))  # e.g., "share_snapshot"
    consent_given = db.Column(db.Boolean, default=False)

    # Optional: Use datetime.utcnow as a default if you want it recorded automatically
    consent_date = db.Column(db.DateTime, default=datetime.utcnow)

class VPNSession(db.Model):
    __tablename__ = "vpn_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(50)) # e.g., 'active', 'disconnected'
    ip_address = db.Column(db.String(45))
    connected_at = db.Column(db.DateTime, default=datetime.utcnow)
    disconnected_at = db.Column(db.DateTime)

class UnredactToken(db.Model):
    __tablename__ = 'unredact_token'

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False, default=lambda: uuid.uuid4().hex)

    # FIX: Changed 'group.id' to 'groups.id'
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('groups.id', ondelete='CASCADE'), nullable=False)

    # Status and Expiry using Python 3.11+ aware datetimes
    used = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    expires_at = db.Column(db.DateTime, nullable=False)

    # Relationships
    user = db.relationship('User', backref=db.backref('unredact_tokens', lazy='dynamic'))
    group = db.relationship('Group', backref=db.backref('unredact_tokens', lazy='dynamic'))

    def __init__(self, **kwargs):
        # Handle Python 3.11 datetime.now(timezone.utc)
        if 'expires_at' not in kwargs:
            kwargs['expires_at'] = datetime.now(timezone.utc) + timedelta(minutes=10)
        super().__init__(**kwargs)

    @property
    def is_valid(self):
        """Checks if the token is unused and not expired."""
        # Ensure comparison is between two timezone-aware objects
        return not self.used and datetime.now(timezone.utc) < self.expires_at.replace(tzinfo=timezone.utc)