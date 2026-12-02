import math

def update(t,correct,seconds,confidence,day):
    n=t['n']+1; quality=correct*(.75+.25*confidence/5)*(.85+.15*min(1,30/max(1,seconds)))
    return dict(mastery=min(.99,max(.05,t['mastery']+.18*(quality-t['mastery'])+.06)),rate=max(.025,min(.6,t['rate']*math.exp(.12*(.65-quality)))),ease=max(1.3,min(3,t['ease']+.08*(quality-.5))),accuracy=(t['accuracy']*t['n']+correct)/n,latency=(t['latency']*t['n']+seconds)/n,streak=t['streak']+1 if correct else 0,n=n,last=day,confidence=confidence)
