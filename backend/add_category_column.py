import sys
sys.path.insert(0, 'src')
from app import create_app
from extensions import db
from sqlalchemy import text

app = create_app(testing=False)
with app.app_context():
    # Add the category column if it doesn't exist
    try:
        db.session.execute(text("ALTER TABLE ai_analysis ADD COLUMN category VARCHAR(50) DEFAULT 'Unclassified'"))
        db.session.commit()
        print('Category column added')
    except Exception as e:
        print('Column may already exist: ' + str(e))