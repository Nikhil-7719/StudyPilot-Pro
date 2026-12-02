from datetime import timedelta,datetime
from copy import deepcopy
from .performance_element import rank
from .student_model import update

def schedule(topics,now,settings,sessions,model=None,days=7):
    ts=deepcopy(topics);result=[]
    for offset in range(days):
        dt=now.date()+timedelta(days=offset);day=dt.toordinal();capacity=int(settings['hours'][dt.weekday()]*60);used=sum(s['minutes'] for s in sessions if s['day']==day);budget=max(0,capacity-used);cursor=datetime.combine(dt,datetime.strptime(settings['start'],'%H:%M').time());cursor=max(cursor,now.replace(second=0,microsecond=0)) if offset==0 else cursor;budget=min(budget,max(0,int((datetime.combine(dt+timedelta(days=1),datetime.min.time())-cursor).total_seconds()/60)));items=[];hard=0
        for r in rank(ts,day,model):
            t=next(t for t in ts if t['id']==r['id']);difficult=t['difficulty']>=.7
            if budget<10 or (difficult and hard>=2):continue
            minutes=min(r['minutes'],budget);end=cursor+timedelta(minutes=minutes);items.append(dict(r,minutes=minutes,subject=t['subject'],start=cursor.isoformat(),end=end.isoformat()));budget-=minutes;hard+=int(difficult);cursor=end;t.update(update(t,r['retention'],30,3,day))
        result.append(dict(day=day,items=items,minutes=sum(r['minutes'] for r in items),capacity=capacity,used=used))
    return result
