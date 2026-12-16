"""Local SQLite application service; all clients use the same transactions."""
import json
from contextlib import contextmanager
import sqlite3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/python'))
from pipeline import change_status, topological_order, ready_tasks

class Studio:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='project'").fetchone():
                db.executescript((ROOT / 'sql/schema.sql').read_text())
                db.executescript((ROOT / 'sql/app_seed.sql').read_text())
    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()
    def snapshot(self, db=None):
        if db is None:
            with self.connect() as connection:
                return self.snapshot(connection)
        tasks = [dict(r, id=str(r['id']), deps=[str(d[0]) for d in db.execute(
            'SELECT predecessor_id FROM dependency WHERE task_id=? ORDER BY predecessor_id',(r['id'],))])
            for r in db.execute('SELECT * FROM task ORDER BY id')]
        versions = [dict(r) for r in db.execute('SELECT v.*,a.code AS asset_code FROM asset_version v JOIN asset a ON a.id=v.asset_id ORDER BY v.id')]
        return dict(tasks=tasks, versions=versions, order=topological_order(tasks), ready=ready_tasks(tasks),
            current=[dict(r) for r in db.execute('SELECT v.*,a.code AS asset_code FROM current_approved_version v JOIN asset a ON a.id=v.asset_id ORDER BY v.asset_id')],
            members=[dict(r) for r in db.execute('SELECT * FROM member')],
            assets=[dict(r) for r in db.execute('SELECT * FROM asset')],
            inputs=[dict(r) for r in db.execute('SELECT * FROM task_input')],
            reviews=[dict(r) for r in db.execute('SELECT * FROM review')])
    def execute(self, operation, data):
        # BEGIN IMMEDIATE serializes validation + mutation, avoiding lost updates.
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            member = db.execute('SELECT * FROM member WHERE id=?',(int(data['member_id']),)).fetchone()
            if member is None:
                raise ValueError('Unknown member')
            if operation == 'transition':
                tasks = self.snapshot(db)['tasks']
                task_id = str(data['task_id'])
                task = next((t for t in tasks if t['id']==task_id), None)
                if task is None: raise ValueError('Unknown task')
                if task['status'] != data['expected_status']: raise ValueError('Stale task: refresh the board')
                if member['role']=='artist' and task['assignee_id'] != member['id']:
                    raise PermissionError('Task belongs to another artist')
                change_status(tasks, task_id, data['target'], member['role'])
                db.execute('UPDATE task SET status=? WHERE id=?',(data['target'],int(task_id)))
            elif operation == 'bind':
                task_id, version_id = int(data['task_id']), int(data['version_id'])
                task=db.execute('SELECT * FROM task WHERE id=?',(task_id,)).fetchone()
                if task is None: raise ValueError('Unknown task')
                if task['status'] not in ('todo','rework'): raise ValueError('Inputs are fixed when work starts')
                if member['role'] not in ('artist','coordinator'): raise PermissionError('Artist or coordinator required')
                if member['role']=='artist' and task['assignee_id']!=member['id']: raise PermissionError('Task belongs to another artist')
                version=db.execute('SELECT * FROM asset_version WHERE id=?',(version_id,)).fetchone()
                if version is None or version['status']!='approved': raise ValueError('Approved version required')
                project=db.execute('SELECT project_id FROM episode WHERE id=?',(task['episode_id'],)).fetchone()[0]
                if db.execute('SELECT project_id FROM asset WHERE id=?',(version['asset_id'],)).fetchone()[0]!=project:
                    raise ValueError('Different project')
                db.execute('INSERT INTO task_input VALUES(?,?)',(task_id,version_id))
            elif operation == 'version':
                if member['role']!='artist': raise PermissionError('Artist required')
                uri=str(data['uri']).strip()
                if not uri: raise ValueError('Material URI is required')
                asset_id=int(data['asset_id'])
                number=db.execute('SELECT COALESCE(MAX(number),0)+1 FROM asset_version WHERE asset_id=?',(asset_id,)).fetchone()[0]
                db.execute("INSERT INTO asset_version(asset_id,number,status,uri,author_id) VALUES(?,?,'review',?,?)",(asset_id,number,uri,member['id']))
            elif operation == 'review':
                if member['role']!='reviewer': raise PermissionError('Reviewer required')
                decision=data['decision']
                if decision not in ('approved','rejected'): raise ValueError('Invalid decision')
                row=db.execute('SELECT * FROM asset_version WHERE id=?',(int(data['version_id']),)).fetchone()
                if row is None or row['status']!='review': raise ValueError('Only a version under review can be decided')
                db.execute('UPDATE asset_version SET status=? WHERE id=?',(decision,row['id']))
                db.execute('INSERT INTO review(version_id,reviewer_id,decision,comment) VALUES(?,?,?,?)',
                    (row['id'],member['id'],decision,str(data.get('comment',''))))
            elif operation == 'task':
                if member['role']!='coordinator': raise PermissionError('Coordinator required')
                title=str(data['title']).strip()
                if not title: raise ValueError('Title is required')
                assignee=int(data['assignee_id'])
                assignee_row=db.execute('SELECT role FROM member WHERE id=?',(assignee,)).fetchone()
                if assignee_row is None or assignee_row[0]!='artist': raise ValueError('Assignee must be an artist')
                task_id=db.execute('INSERT INTO task(episode_id,assignee_id,title) VALUES(?,?,?)',
                    (int(data['episode_id']),assignee,title)).lastrowid
                for dep in data.get('deps',[]): db.execute('INSERT INTO dependency VALUES(?,?)',(task_id,int(dep)))
                self.snapshot(db) # validates graph before commit
            else:
                raise ValueError('Unknown operation')
            result=self.snapshot(db)
        return result
