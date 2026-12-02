import numpy as np
from .retention_model import fit,predict,features
from .student_model import update
from .critic import metrics
from .performance_element import rank

def benchmark(seed=42):
    rng=np.random.default_rng(seed); rates=rng.uniform(.08,.35,10); draws=rng.random((30,6)); output={}
    for adaptive in (False,True):
        ts=[dict(id=i,name=str(i),deps=[],mastery=.55,rate=.08,ease=2.,accuracy=.5,latency=30,confidence=3,n=0,last=0,streak=0,difficulty=float(rates[i]*2),deadline=30) for i in range(10)]; strength=np.full(10,.55); last=np.zeros(10); history=[]; series=[]
        for d in range(30):
            for j in range(6):
                model=fit(history) if adaptive else None
                true=strength*np.exp(-rates*(d-last)/2)
                i=rank(ts,d,model)[0]['id'] if adaptive else (d*6+j)%10
                t=ts[i]; p=predict(t,d,model); actual=float(draws[d,j]<true[i]); history.append(dict(x=features(t,d),actual=actual,predicted=p)); strength[i]=min(.99,true[i]+.22); last[i]=d; t.update(update(t,actual,30,3,d))
            recall=strength*np.exp(-rates*(d-last)/2); series.append(dict(day=d+1,retention=float(recall.mean()),mastery=float(strength.mean()),**metrics(history[-30:])))
        output['adaptive' if adaptive else 'static']=series
    return output
if __name__=='__main__':
    import json
    print(json.dumps(benchmark()))
