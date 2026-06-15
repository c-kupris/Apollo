# tasks.py
from celery import Celery
from app import create_app, db
from models import UserWearableMetric, UserInsight
from ml_pipeline import run_inference_pipeline

celery = Celery(__name__, broker="redis://localhost:6379/0")
app = create_app()

@celery.task
def process_wearable_metrics(user_id, metrics):
    """
    metrics: list of dicts e.g.
    [{"type": "steps", "value": 1200, "timestamp": "2026-02-11T10:00:00Z"}, ...]
    """
    with app.app_context():
        # Store incoming metrics
        for m in metrics:
            db.session.add(UserWearableMetric(
                user_id=user_id,
                metric_type=m["type"],
                value=m["value"],
                timestamp=m.get("timestamp")
            ))
        db.session.commit()

        # Run inference pipeline
        recommendations = run_inference_pipeline(user_id)

        # Save insights
        db.session.add(UserInsight(
            user_id=user_id,
            content=recommendations
        ))
        db.session.commit()
