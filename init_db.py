from app import app, db

with app.app_context():
    print("Connecting to database and creating tables...")
    db.create_all()
    print("Success! Tables 'User' and 'wearable_metrics' should now exist.")