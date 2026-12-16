"""Run functional, cross-language, and SQLite checks without external packages."""
import copy
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('pipeline', ROOT / 'src/python/pipeline.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
tasks = p.load_tasks(ROOT / 'data/tasks.csv')
versions = [{'asset_id':'character','number':1,'status':'approved'},
            {'asset_id':'character','number':2,'status':'review'}]
results = []

def check(name, fn):
    fn()
    results.append({'id': name, 'result': 'PASS'})

def equal(a, b):
    assert a == b, (a, b)

def fails(kind, fn):
    try:
        fn()
    except kind:
        return
    raise AssertionError('Expected ' + kind.__name__)

check('T01_order', lambda: equal(p.topological_order(tasks), ['T1','T2','T5','T3','T4','T6']))
check('T02_ready', lambda: equal(p.ready_tasks(tasks), ['T3','T5']))
cyclic = copy.deepcopy(tasks)
cyclic[0]['deps'] = ['T6']
check('T03_cycle', lambda: fails(ValueError, lambda: p.topological_order(cyclic)))
unknown = copy.deepcopy(tasks)
unknown[0]['deps'] = ['missing']
check('T04_unknown', lambda: fails(ValueError, lambda: p.topological_order(unknown)))
check('T05_duplicate_id', lambda: fails(ValueError, lambda: p.topological_order(tasks + [tasks[0]])))
check('T06_current', lambda: equal(p.latest_approved(versions,'character')['number'],1))
check('T07_no_approved', lambda: equal(p.latest_approved(versions,'absent'),None))
check('T08_forbidden_jump', lambda: fails(ValueError, lambda: p.change_status(copy.deepcopy(tasks),'T3','approved','reviewer')))
blocked = copy.deepcopy(tasks)
check('T09_blocked', lambda: fails(ValueError, lambda: p.change_status(blocked,'T4','in_progress','artist')))
review = copy.deepcopy(tasks)
review[2]['status'] = 'review'
check('T10_approval_role', lambda: fails(PermissionError, lambda: p.change_status(review,'T3','approved','artist')))
check('T11_start', lambda: equal(p.change_status(copy.deepcopy(tasks),'T3','in_progress','artist')['status'],'in_progress'))
check('T12_empty', lambda: equal(p.topological_order([]),[]))
check('T13_duplicate_version', lambda: fails(ValueError, lambda: p.latest_approved(versions+[versions[0]],'character')))
repeated = copy.deepcopy(tasks)
repeated[1]['deps'] = ['T1','T1']
check('T14_duplicate_edge', lambda: fails(ValueError, lambda: p.topological_order(repeated)))

with tempfile.TemporaryDirectory() as temp:
    db = sqlite3.connect(Path(temp) / 'studio.db')
    db.executescript((ROOT / 'sql/schema.sql').read_text())
    db.executescript((ROOT / 'sql/seed.sql').read_text())
    db.commit()
    check('T15_sql_current', lambda: equal(db.execute('SELECT number FROM current_approved_version').fetchall(),[(1,)]))
    def invalid_sql(sql):
        fails(sqlite3.IntegrityError, lambda: db.execute(sql))
        db.rollback()
    check('T16_fk', lambda: invalid_sql("INSERT INTO episode VALUES(2,999,1,'bad')"))
    check('T17_duplicate_sql_version', lambda: invalid_sql("INSERT INTO asset_version(id,asset_id,number,status,uri,author_id) VALUES(3,1,1,'review','x',1)"))
    check('T18_input_draft', lambda: invalid_sql('INSERT INTO task_input VALUES(2,2)'))
    check('T19_immutable', lambda: invalid_sql("UPDATE asset_version SET uri='changed' WHERE id=1"))
    check('T20_self_dependency', lambda: invalid_sql('INSERT INTO dependency VALUES(2,2)'))
    check('T21_integrity', lambda: equal(db.execute('PRAGMA integrity_check').fetchone()[0],'ok'))
    check('T22_foreign_key_check', lambda: equal(db.execute('PRAGMA foreign_key_check').fetchall(),[]))

python_run = subprocess.run([sys.executable,str(ROOT / 'src/python/pipeline.py')],capture_output=True,text=True,check=True)
java_run = subprocess.run(['java',str(ROOT / 'src/java/Pipeline.java'),str(ROOT / 'data')],capture_output=True,text=True,check=True)
check('T23_python_java_parity', lambda: equal(python_run.stdout, java_run.stdout))

# Check that Java rejects cycles and dangling references using its real CSV adapter.
for label, bad in [('T24_java_cycle',cyclic),('T25_java_unknown',unknown)]:
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        import csv
        with open(path / 'tasks.csv','w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=['id','title','status','deps']);writer.writeheader()
            for task in bad:writer.writerow(dict(task,deps='|'.join(task['deps'])))
        proc=subprocess.run(['java',str(ROOT / 'src/java/Pipeline.java'),str(path)],capture_output=True,text=True)
        check(label,lambda: equal(proc.returncode != 0,True))
# Regression checks for task/version status separation.
rejected = {'asset_id':'character','number':3,'status':'rejected'}
check('T26_rejected_ignored', lambda: equal(p.latest_approved(versions+[rejected],'character')['number'],1))
check('T27_unknown_version_status', lambda: fails(ValueError, lambda: p.latest_approved(
    versions+[dict(rejected,status='published')],'character')))
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)
    import shutil
    shutil.copy(ROOT / 'data/tasks.csv',path / 'tasks.csv')
    (path / 'versions.csv').write_text((ROOT / 'data/versions.csv').read_text() +
        'character,3,rejected,assets/character/v003.blend\n',encoding='utf-8')
    proc=subprocess.run(['java',str(ROOT / 'src/java/Pipeline.java'),str(path)],
                        capture_output=True,text=True,check=True)
    check('T28_java_rejected_ignored', lambda: equal(proc.stdout,python_run.stdout))

(ROOT / 'results').mkdir(exist_ok=True)
report={'checks':results,'passed':len(results),'total':28,
        'python':python_run.stdout.strip(),'java':java_run.stdout.strip(),
        'sqlite_version':sqlite3.sqlite_version,
        'unity':'Source provided; Editor compilation and visual review not performed.'}
(ROOT / 'results/checks.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,indent=2,ensure_ascii=False))
