from authlib.integrations.flask_client import OAuth
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

oauth = OAuth()
db = SQLAlchemy()
login_manager = LoginManager()
