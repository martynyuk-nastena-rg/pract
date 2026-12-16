"""End-to-end HTTP + SQLite checks, each with expected and actual output."""
import json
from pathlib import Path
import sys
import tempfile
import threading
from urllib.request import urlopen, Request
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from server import make_server
records=[]
with tempfile.TemporaryDirectory() as temp:
    db_path=Path(temp)/'studio.sqlite3'
    server=make_server(db_path,0)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_port}'
    def call(op=None,**data):
        req=Request(base+'/api/'+(op or 'state'),data=json.dumps(data).encode() if op else None,headers={'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=10) as r:return r.status,json.load(r)
        except HTTPError as e:return e.code,json.load(e)
    def check(name,inputs,expected,actual):
        assert expected==actual,(name,expected,actual)
        records.append(dict(id=f'I{len(records)+1:02}',function=name,input=inputs,expected=expected,actual=actual,result='PASS'))
    def status(task):return next(t['status'] for t in call()[1]['tasks'] if t['id']==str(task))
    code,s=call();check('Загрузка из SQLite','GET /api/state',['3','5'],s['ready'])
    r=call('transition',member_id=1,task_id=4,target='in_progress',expected_status='todo');check('Блокировка зависимости','Старт 4 до утверждения 3',[400,'todo'],[r[0],status(4)])
    r=call('bind',member_id=1,task_id=3,version_id=2);check('Отказ неутверждённого входа','Привязка review-версии 2',400,r[0])
    r=call('bind',member_id=1,task_id=3,version_id=1);check('Закрепление входа','Привязка approved-версии 1',{'task_id':3,'version_id':1},r[1]['inputs'][0])
    r=call('transition',member_id=1,task_id=3,target='in_progress',expected_status='todo');check('Старт задачи','Исполнитель начинает 3','in_progress',status(3))
    r=call('transition',member_id=1,task_id=3,target='review',expected_status='todo');check('Устаревший клиент','Передан прежний статус todo',400,r[0])
    r=call('bind',member_id=1,task_id=3,version_id=3);check('Фиксация входов','Изменение входов начатой задачи',400,r[0])
    r=call('transition',member_id=1,task_id=3,target='review',expected_status='in_progress');check('Передача на проверку','3 → review','review',status(3))
    r=call('transition',member_id=1,task_id=3,target='approved',expected_status='review');check('Контроль роли','Исполнитель утверждает 3',[400,'review'],[r[0],status(3)])
    call('transition',member_id=2,task_id=3,target='rework',expected_status='review');check('Возврат на доработку','Режиссёр возвращает 3','rework',status(3))
    call('transition',member_id=1,task_id=3,target='in_progress',expected_status='rework')
    call('transition',member_id=1,task_id=3,target='review',expected_status='in_progress')
    call('transition',member_id=2,task_id=3,target='approved',expected_status='review');check('Повторная проверка','3: rework → in_progress → review → approved','approved',status(3))
    check('Разблокировка следующего этапа','После утверждения 3',True,'4' in call()[1]['ready'])
    r=call('review',member_id=1,version_id=2,decision='approved');check('Роль проверки материала','Исполнитель утверждает версию',400,r[0])
    r=call('review',member_id=2,version_id=2,decision='approved',comment='Принято');check('Утверждение и журнал','Версия 2 принята режиссёром',[2,3],[r[1]['current'][0]['number'],len(r[1]['reviews'])])
    check('Стабильный вход','Утверждена новая версия; вход задачи прежний',1,call()[1]['inputs'][0]['version_id'])
    r=call('review',member_id=2,version_id=2,decision='rejected');check('Неизменяемость утверждения','Повторное решение по версии',400,r[0])
    r=call('version',member_id=1,asset_id=1,uri='media/character-v003.txt');check('Новая редакция','Добавление следующей версии',[3,'review'],[r[1]['versions'][-1]['number'],r[1]['versions'][-1]['status']])
    r=call('review',member_id=2,version_id=4,decision='rejected');check('Отклонение версии','Версия 3 rejected; текущая остаётся 2',2,r[1]['current'][0]['number'])
    r=call('task',member_id=1,episode_id=1,assignee_id=1,title='Титры',deps=[6]);check('Роль координатора','Исполнитель создаёт задачу',400,r[0])
    r=call('task',member_id=3,episode_id=1,assignee_id=1,title='Титры',deps=[6]);check('Создание задачи','Координатор добавляет Титры',[7,['6']],[len(r[1]['tasks']),r[1]['tasks'][-1]['deps']])
    r=call('task',member_id=3,episode_id=1,assignee_id=1,title='Ошибка',deps=[999]);check('Откат транзакции','Несуществующий предшественник',[400,7],[r[0],len(call()[1]['tasks'])])
    before=call()[1]
    server.shutdown();thread.join();server.server_close()
    server=make_server(db_path,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
    check('Перезапуск сервиса','Повторное открытие того же файла БД',before,call()[1])
    # Complete remaining episode tasks through the public API.
    for task in [4,5,6,7]:
        call('transition',member_id=1,task_id=task,target='in_progress',expected_status='todo')
        call('transition',member_id=1,task_id=task,target='review',expected_status='in_progress')
        call('transition',member_id=2,task_id=task,target='approved',expected_status='review')
    check('Эпизод от начала до завершения','Все этапы и Титры утверждены',True,all(t['status']=='approved' for t in call()[1]['tasks']))
    with server.studio.connect() as db:
        check('Целостность после сценариев','PRAGMA integrity_check','ok',db.execute('PRAGMA integrity_check').fetchone()[0])
    server.shutdown();thread.join();server.server_close()
(ROOT/'results/app-checks.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
print(f'{len(records)}/{len(records)} integration checks passed')
