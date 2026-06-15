from cryptography.fernet import Fernet
import os

# In production, load this from an Environment Variable!
# Do not hardcode the key in your source code.
MASTER_KEY = os.environ.get("MASTER_FERNET_KEY")
