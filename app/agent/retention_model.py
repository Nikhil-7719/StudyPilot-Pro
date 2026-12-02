import numpy as np
from sklearn.linear_model import Ridge
FEATURES=['curve','mastery','difficulty','accuracy','latency','confidence','elapsed','rate']
def features(t,day):
    d=max(0,day-t['last']); curve=t['mastery']*np.exp(-t['rate']*d/t['ease'])
    return [float(curve),t['mastery'],t['difficulty'],t['accuracy'],min(t['latency']/60,3),t['confidence']/5,min(d/30,3),t['rate']]
def fit(history):
    if len(history)<5:return None
    return Ridge(alpha=2).fit([h['x'] for h in history],[h['actual'] for h in history])
def predict(t,day,model=None):
    x=features(t,day); return float(np.clip(x[0] if model is None else .35*x[0]+.65*model.predict([x])[0],.01,.99))
