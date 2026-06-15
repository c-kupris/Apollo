class Config:
    CAMERA_INDEX = 0
    FRAME_WIDTH = 640
    FRAME_HEIGHT = 480
    JPEG_QUALITY = 80

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,  # avoid stale connections
    }

    CURRENT_LEGAL_VERSIONS = {
        "TOS_VERSION": "1.0.0",
        "EULA_VERSION": "1.0.0",
        "PRIVACY_VERSION": "1.0.0"
    }