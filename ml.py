import threading
import tensorflow as tf
import os

_model = None
_lock = threading.Lock()

MODEL_PATH = os.getenv("MODEL_PATH", "/app/model.h5")

def load_model():
    global _model
    print("Loading ML model...")
    _model = tf.keras.models.load_model(MODEL_PATH)
    print("ML model loaded")

def init_ml_async():
    threading.Thread(target=load_model, daemon=True).start()

def get_model():
    if _model is None:
        raise RuntimeError("Model not loaded yet")
    return _model
