from .dependency_graph import ready,impact
from .retention_model import predict
from .spaced_repetition import interval
def rank(topics,day,model=None):
    by={t['id']:t for t in topics}; rows=[]
    for t in topics:
        if t['deadline']<day or not ready(t,by):continue
        p=predict(t,day,model); urgency=1/(1+max(0,t['deadline']-day)/7); unlock=impact(t['id'],by); score=1.5*(1-p)+urgency+.35*unlock+.4*(1-t['mastery'])*t['difficulty']+.65*max(0,day-t['last'])+.25*t['difficulty']-2*(day==t['last']); rows.append(dict(id=t['id'],name=t['name'],score=score,retention=p,minutes=30 if t['difficulty']<.7 else 45,review_in=interval(t,day,model),reasons=[f'Forgetting risk {1-p:.0%}',f'Exam in {t["deadline"]-day} days',f'{unlock} downstream topics']))
    return sorted(rows,key=lambda r:-r['score'])
