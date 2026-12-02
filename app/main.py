import os, json, sqlite3, secrets, hashlib, hmac, time
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from contextvars import ContextVar
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import pandas as pd
from .agent import dependency_graph as dag, retention_model as rm, critic, learning_element, problem_generator, evaluation
from .legacy_seed import seed
ROOT=Path(__file__).parent
DB=os.getenv('STUDY_DB',str(ROOT.parent/'study.sqlite3'))
app=FastAPI(title='StudyPilot Pro')
local_offset=ContextVar('local_offset',default=None)
def local_now():
    offset=local_offset.get()
    return datetime.now() if offset is None else datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(minutes=offset)
@app.middleware('http')
async def browser_timezone(request:Request,call_next):
    try:offset=int(request.headers['x-study-offset']);offset=max(-720,min(840,offset))
    except (KeyError,ValueError):offset=None
    token=local_offset.set(offset)
    try:return await call_next(request)
    finally:local_offset.reset(token)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
def connect():
    c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; return c
def init():
    with connect() as c:
        c.executescript('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,name TEXT,password TEXT); CREATE TABLE IF NOT EXISTS tokens(token TEXT PRIMARY KEY,uid INTEGER,expires REAL); CREATE TABLE IF NOT EXISTS data(uid INTEGER,kind TEXT,id INTEGER,body TEXT,PRIMARY KEY(uid,kind,id));')
init()
def load(c,u,k):return [json.loads(r[0]) for r in c.execute('SELECT body FROM data WHERE uid=? AND kind=? ORDER BY id',(u,k))]
def put(c,u,k,o):c.execute('INSERT OR REPLACE INTO data VALUES(?,?,?,?)',(u,k,o['id'],json.dumps(o)))
def delete(c,u,k,i):c.execute('DELETE FROM data WHERE uid=? AND kind=? AND id=?',(u,k,i))
def get(c,u,k,i):
    x=next((x for x in load(c,u,k) if x['id']==i),None)
    if x is None:raise HTTPException(404,'Item not found')
    return x
def new_id(items):return max([x['id'] for x in items]+[0])+1
def today():return local_now().date().toordinal()
def topic(i,name,subject,difficulty,deps,deadline):return dict(id=i,name=name,subject=subject,difficulty=difficulty,deps=deps,deadline=deadline,mastery=.35,rate=.12,ease=2.3,accuracy=.5,latency=30,confidence=3,n=0,last=today()-2,streak=0)
def password(p,salt):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),310000).hex()
def auth(req:Request):
    with connect() as c:
        r=c.execute('SELECT users.* FROM tokens JOIN users ON uid=users.id WHERE token=? AND expires>?',(hashlib.sha256(req.cookies.get('session','').encode()).hexdigest(),time.time())).fetchone()
        if not r:raise HTTPException(401,'Please sign in')
        return dict(r)
class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=150); password:str=Field(min_length=8,max_length=128); name:str=Field(default='Student',max_length=80); demo:bool=True
@app.get('/')
def home():return FileResponse(ROOT/'static/index.html')
def session(c,u):
    token=secrets.token_urlsafe(32); c.execute('INSERT INTO tokens VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),u,time.time()+7*86400)); r=JSONResponse({'ok':True});r.set_cookie('session',token,httponly=True,samesite='strict',secure=os.getenv('SECURE_COOKIE')=='1',max_age=7*86400);return r
@app.post('/api/register')
def register(a:Credentials):
    email=a.email.strip().lower()
    if '@' not in email:raise HTTPException(422,'Enter a valid email')
    salt=secrets.token_hex(16)
    with connect() as c:
        try:u=c.execute('INSERT INTO users(email,name,password) VALUES(?,?,?)',(email,a.name.strip() or 'Student',salt+':'+password(a.password,salt))).lastrowid
        except sqlite3.IntegrityError:raise HTTPException(409,'Email already registered')
        put(c,u,'settings',dict(id=1,hours=[2]*7,start='18:00'))
        if a.demo:seed(c,lambda c,k,o:put(c,u,k,o),topic,today)
        return session(c,u)
@app.post('/api/login')
def login(a:Credentials):
    with connect() as c:
        r=c.execute('SELECT * FROM users WHERE email=?',(a.email.strip().lower(),)).fetchone()
        if not r:raise HTTPException(401,'Invalid credentials')
        salt,stored=r['password'].split(':')
        if not hmac.compare_digest(stored,password(a.password,salt)):raise HTTPException(401,'Invalid credentials')
        return session(c,r['id'])
@app.post('/api/logout')
def logout(req:Request):
    with connect() as c:c.execute('DELETE FROM tokens WHERE token=?',(hashlib.sha256(req.cookies.get('session','').encode()).hexdigest(),))
    r=JSONResponse({'ok':True});r.delete_cookie('session');return r
from .agent.scheduler import schedule

def state(c,u,now=None):
    uid=u['id']; ts=load(c,uid,'topics'); h=load(c,uid,'history'); sessions=load(c,uid,'sessions'); settings=load(c,uid,'settings')[0]; m=rm.fit(h); now=now or local_now(); day=now.date().toordinal(); by={t['id']:t for t in ts}
    for t in ts:t.update(retention=rm.predict(t,day,m),exam_retention=rm.predict(t,max(day,t['deadline']),m),ready=dag.ready(t,by))
    dates={r['day'] for r in sessions}|{r['day'] for r in h}; streak=0; anchor=day if day in dates else day-1
    while anchor-streak in dates:streak+=1
    return dict(name=u['name'],topics=ts,history=h,sessions=sessions,settings=settings,day=day,calendar=schedule(ts,now,settings,sessions,m),metrics=critic.metrics(h),streak=streak,weights=dict(zip(rm.FEATURES,m.coef_.tolist())) if m is not None else {},questions=[{k:v for k,v in q.items() if k!='answer'} for q in load(c,uid,'questions')])
@app.get('/api/state')
def get_state(u=Depends(auth)):
    with connect() as c:return state(c,u)
class Settings(BaseModel):
    hours:list[float]=Field(min_length=7,max_length=7); start:str
@app.put('/api/settings')
def settings(a:Settings,u=Depends(auth)):
    if any(not 0<=x<=12 for x in a.hours):raise HTTPException(422,'Hours must be 0–12')
    try:datetime.strptime(a.start,'%H:%M')
    except ValueError:raise HTTPException(422,'Invalid start time')
    with connect() as c:put(c,u['id'],'settings',dict(id=1,**a.model_dump()));return state(c,u)
class Topic(BaseModel):
    name:str=Field(min_length=1,max_length=100); subject:str=Field(min_length=1,max_length=100); difficulty:float=Field(ge=.1,le=1); deps:list[int]=Field(default_factory=list); deadline:date
@app.post('/api/topics')
@app.put('/api/topics/{i}')
def save_topic(a:Topic,i:int=0,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];c.execute('BEGIN IMMEDIATE');ts=load(c,uid,'topics');t=get(c,uid,'topics',i) if i else topic(new_id(ts),a.name,a.subject,a.difficulty,a.deps,a.deadline.toordinal());t.update(name=a.name,subject=a.subject,difficulty=a.difficulty,deps=a.deps,deadline=a.deadline.toordinal())
        try:dag.order([x for x in ts if x['id']!=t['id']]+[t])
        except ValueError as e:raise HTTPException(422,str(e))
        put(c,uid,'topics',t);return state(c,u)
@app.delete('/api/topics/{i}')
def remove_topic(i:int,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];get(c,uid,'topics',i)
        for t in load(c,uid,'topics'):
            if i in t['deps']:t['deps'].remove(i);put(c,uid,'topics',t)
        for k in ('questions','history','sessions'):
            for x in load(c,uid,k):
                if x['topic']==i:delete(c,uid,k,x['id'])
        delete(c,uid,'topics',i);return state(c,u)
class Question(BaseModel):
    topic:int; prompt:str=Field(min_length=3,max_length=500); options:list[str]=Field(min_length=3,max_length=3); answer:int=Field(ge=0,le=2); difficulty:float=Field(ge=.1,le=1)
@app.post('/api/questions')
def add_question(a:Question,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];get(c,uid,'topics',a.topic);put(c,uid,'questions',dict(id=new_id(load(c,uid,'questions')),**a.model_dump()));return state(c,u)
@app.get('/api/question')
def question(topic_id:int|None=None,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];h=load(c,uid,'history');ts=load(c,uid,'topics');qs=[q for q in load(c,uid,'questions') if topic_id is None or q['topic']==topic_id]
        if not qs:raise HTTPException(404,'Add a practice question for this topic first')
        q=problem_generator.choose(ts,qs,today(),rm.fit(h),h);return {k:v for k,v in q.items() if k!='answer'}
class Answer(BaseModel):
    question:int;choice:int=Field(ge=0,le=2);seconds:float=Field(gt=0,le=86400);confidence:int=Field(ge=1,le=5)
@app.post('/api/answer')
def answer(a:Answer,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];c.execute('BEGIN IMMEDIATE');q=get(c,uid,'questions',a.question);t=get(c,uid,'topics',q['topic']);h=load(c,uid,'history');row,changes=learning_element.learn(t,today(),int(a.choice==q['answer']),a.seconds,a.confidence,h);before={k:t[k] for k in changes};t.update(changes);put(c,uid,'topics',t);row.update(id=new_id(h),question=q['id'],mastery_before=before['mastery'],mastery_after=changes['mastery']);put(c,uid,'history',row);return dict(feedback=row,before=before,after=changes,correct_answer=q['options'][q['answer']],state=state(c,u))
class Study(BaseModel):
    topic:int;minutes:int=Field(ge=1,le=720);rating:int=Field(ge=1,le=5)
@app.post('/api/sessions')
def study(a:Study,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];c.execute('BEGIN IMMEDIATE');t=get(c,uid,'topics',a.topic);sessions=load(c,uid,'sessions');put(c,uid,'sessions',dict(id=new_id(sessions),day=today(),**a.model_dump()));t['mastery']=min(.99,t['mastery']+(.03+.012*a.rating)*min(a.minutes/30,2)*(1-t['mastery']));t['last']=today();put(c,uid,'topics',t);return state(c,u)
@app.get('/api/benchmark')
def bench(u=Depends(auth)):return evaluation.benchmark()
@app.get('/api/export/{kind}')
def export(kind:str,u=Depends(auth)):
    with connect() as c:s=state(c,u)
    if kind=='csv':return Response(pd.DataFrame(s['history']).to_csv(index=False),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=history.csv'})
    if kind=='json':return Response(json.dumps(s),media_type='application/json',headers={'Content-Disposition':'attachment; filename=study-report.json'})
    raise HTTPException(404,'Unknown format')

class SubjectEdit(BaseModel):
    name:str=Field(min_length=1,max_length=100)
@app.put('/api/subjects/{name:path}')
def rename_subject(name:str,a:SubjectEdit,u=Depends(auth)):
    with connect() as c:
        ts=[t for t in load(c,u['id'],'topics') if t['subject']==name]
        if not ts:raise HTTPException(404,'Subject not found')
        for t in ts:t['subject']=a.name;put(c,u['id'],'topics',t)
        return state(c,u)
@app.delete('/api/subjects/{name:path}')
def remove_subject(name:str,u=Depends(auth)):
    with connect() as c:
        uid=u['id'];ts=load(c,uid,'topics');ids={t['id'] for t in ts if t['subject']==name}
        if not ids:raise HTTPException(404,'Subject not found')
        for t in ts:
            if t['id'] in ids:delete(c,uid,'topics',t['id'])
            else:t['deps']=[i for i in t['deps'] if i not in ids];put(c,uid,'topics',t)
        for k in ('questions','history','sessions'):
            for x in load(c,uid,k):
                if x['topic'] in ids:delete(c,uid,k,x['id'])
        return state(c,u)
