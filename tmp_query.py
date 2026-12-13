import os
os.environ['PYTHONPATH']='backend/src'
import sys
sys.path.insert(0,'backend/src')
from app import create_app
from extensions import db
from models import Project, Incident
from orchestration.models import AIAnalysisStore
app=create_app()
with app.app_context():
    print('projects', Project.query.count())
    print('incidents', Incident.query.count())
    print('ai_analyses', AIAnalysisStore.query.count())
    for iid in ['INC-A8C299FB','INC-ADB81154','INC-9809327B']:
        r=AIAnalysisStore.query.filter_by(incident_id=iid).first()
        print(iid, getattr(r,'provider',None), getattr(r,'model',None), getattr(r,'category',None) if hasattr(r,'category') else None, getattr(r,'confidence_score',None), getattr(r,'error',None))
