"""Local API response timings for 500 records; NOT cloud performance evidence."""
from __future__ import annotations
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from statistics import median

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import Assignment, create_app, User

with TemporaryDirectory() as temp:
    db_url = 'sqlite:///' + str(Path(temp) / 'perf.db')
    app = create_app(database_url=db_url, secret_key='local-perf-only')
    with TestClient(app) as client:
        client.post('/api/register', json={'name':'Performance User','email':'performance@example.org','password':'safe-password-1234'})
        engine = create_engine(db_url)
        with Session(engine) as db:
            user=db.query(User).filter_by(email='performance@example.org').one()
            db.add_all([Assignment(user_id=user.id, course='COMP 425',title=f'Task {i}',
                due_date=date.today()+timedelta(days=i%50), estimated_minutes=60,
                difficulty='Medium',completed=False) for i in range(500)])
            db.commit()
        elapsed=[]
        for _ in range(20):
            start=perf_counter()
            r=client.get('/api/assignments')
            elapsed.append((perf_counter()-start)*1000)
            assert r.status_code==200 and len(r.json())==500
        print(f'Local API GET of 500 assignments: median={median(elapsed):.1f}ms, max={max(elapsed):.1f}ms')
        print('Note: local SQLite/TestClient, not production latency or browser render.')
