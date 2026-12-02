import os,tempfile
from datetime import date,timedelta
with tempfile.TemporaryDirectory() as d:
    os.environ['STUDY_DB']=d+'/test.sqlite3'
    from app.main import app
    from fastapi.testclient import TestClient
    c=TestClient(app); checks=0
    def req(method,path,status=200,body=None,client=c):
        global checks
        r=client.request(method,path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text);checks+=1;return r
    req('GET','/');req('GET','/static/app.js');req('GET','/static/style.css');req('GET','/api/state',401)
    creds={'email':'student@example.com','password':'testpassword','name':'Student'}
    req('POST','/api/register',body=creds);s=req('GET','/api/state').json();assert len(s['topics'])==8 and len(s['questions'])==24
    for i in range(12):
        q=req('GET','/api/question').json(); assert 'answer' not in q; r=req('POST','/api/answer',body={'question':q['id'],'choice':i%3,'seconds':20,'confidence':4}).json();assert r['feedback']['actual'] in (0,1)
    assert r['state']['weights'];s=req('PUT','/api/settings',body={'hours':[1,2,0,1,2,3,4],'start':'08:00'}).json()
    for d in s['calendar']:assert d['minutes']<=max(0,d['capacity']-d['used'])
    t={'name':'Operating systems','subject':'CS','difficulty':.7,'deps':[],'deadline':str(date.today()+timedelta(days=10))}
    s=req('POST','/api/topics',body=t).json();i=s['topics'][-1]['id'];req('PUT',f'/api/topics/{i}',422,dict(t,deps=[i]));req('PUT',f'/api/topics/{i}',body=dict(t,name='OS fundamentals'))
    req('PUT','/api/subjects/CS',body={'name':'Computer Science'});req('GET','/static/plotly.min.js');req('POST','/api/questions',body={'topic':i,'prompt':'What is a process?','options':['Running program','Disk','Cable'],'answer':0,'difficulty':.4});req('GET',f'/api/question?topic_id={i}')
    req('POST','/api/sessions',body={'topic':i,'minutes':20,'rating':4});req('GET','/api/export/csv');req('GET','/api/export/json');req('DELETE',f'/api/topics/{i}');req('GET',f'/api/question?topic_id={i}',404);req('POST','/api/topics',body=t);req('DELETE','/api/subjects/CS');req('GET','/api/state')
    other=TestClient(app);req('POST','/api/register',body=dict(creds,email='other@example.com',demo=False),client=other);assert req('GET','/api/state',client=other).json()['topics']==[]
    req('POST','/api/logout');req('GET','/api/state',401);req('POST','/api/login',401,dict(creds,password='wrongpassword'));req('POST','/api/login',body=creds)
    b=req('GET','/api/benchmark').json()
    for k,a in b.items():print(k,'day 5 MAE',round(a[4]['mae'],6),'day 30 MAE',round(a[-1]['mae'],6),'final retention',round(a[-1]['retention'],6),'final mastery',round(a[-1]['mastery'],6))
    from app.agent.evaluation import benchmark
    for seed in [7,19,73]:
        b=benchmark(seed);print('Additional seed',seed,[(k,round(v[-1]['retention'],4),round(v[-1]['mae'],4)) for k,v in b.items()])
    print(f'{checks} HTTP checks passed; zero 500 responses; account isolation, model training, cycle rejection and budget assertions passed.')
