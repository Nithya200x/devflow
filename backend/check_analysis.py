import sys
sys.path.insert(0, 'src')
from app import create_app
from extensions import db
from sqlalchemy import text

app = create_app(testing=False)
with app.app_context():
    # Check ai_analysis for any 'Unknown' values in root_cause
    result = db.session.execute(text("SELECT incident_id, root_cause, severity FROM ai_analysis WHERE root_cause IS NULL OR root_cause = '' OR root_cause = 'Unknown'"))
    for row in result:
        print('Incident: ' + str(row[0]) + ', root_cause: ' + repr(row[1]) + ', severity: ' + str(row[2]))
    print('---')
    # Check all ai_analysis rows
    result = db.session.execute(text('SELECT incident_id, root_cause, severity FROM ai_analysis'))
    for row in result:
        print('Incident: ' + str(row[0]) + ', root_cause: ' + repr(row[1]) + ', severity: ' + str(row[2]))