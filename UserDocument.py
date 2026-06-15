from extensions import db

class UserDocument(db.Model):
    __tablename__ = "user_documents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(128), nullable=False)  # tie to session or user account
    frame_index = db.Column(db.Integer, nullable=False)  # order of frame in PDF
    image_base64 = db.Column(db.Text, nullable=False)   # store captured frame as base64
    redacted_pdf = db.Column(db.LargeBinary, nullable=True)  # optional: store redacted PDF
    created_at = db.Column(db.DateTime, server_default=db.func.now())
