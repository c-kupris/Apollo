from cryptography.fernet import Fernet
from base64 import urlsafe_b64encode, urlsafe_b64decode

def generate_user_key():
    return urlsafe_b64encode(Fernet.generate_key())

def encrypt_data(user_key: bytes, data: str) -> str:
    f = Fernet(user_key)
    return f.encrypt(data.encode()).decode()

def decrypt_data(user_key: bytes, token: str) -> str:
    f = Fernet(user_key)
    return f.decrypt(token.encode()).decode()
