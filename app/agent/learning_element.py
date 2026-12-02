from .student_model import update
from .retention_model import fit,features,predict
from .critic import feedback
def learn(t,day,actual,seconds,confidence,history):
    model=fit(history); p=predict(t,day,model); row=dict(topic=t['id'],day=day,x=features(t,day),predicted=p,actual=actual,seconds=seconds,confidence=confidence,**feedback(p,actual)); changes=update(t,actual,seconds,confidence,day); return row,changes
