import numpy as np
def metrics(history):
    if not history:return dict(mae=None,rmse=None,brier=None)
    e=np.array([h['predicted']-h['actual'] for h in history]); return dict(mae=float(abs(e).mean()),rmse=float(np.sqrt((e**2).mean())),brier=float((e**2).mean()))
def feedback(predicted,actual):
    return dict(error=actual-predicted,reward=actual*(1-predicted),**metrics([dict(predicted=predicted,actual=actual)]))
