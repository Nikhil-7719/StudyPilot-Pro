from .retention_model import predict
def interval(t,day,model=None):
    return next((i for i in range(1,61) if predict(t,day+i,model)<.65),60)
