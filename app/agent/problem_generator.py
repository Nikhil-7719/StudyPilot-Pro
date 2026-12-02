from .retention_model import predict
def choose(topics,questions,day,model,history):
    by={t['id']:t for t in topics}; counts={q['id']:0 for q in questions}
    for h in history:
        if h.get('question') in counts:counts[h['question']]+=1
    return max(questions,key=lambda q: 1/(1+by[q['topic']]['n'])+1-abs(predict(by[q['topic']],day,model)-.5)-.3*counts[q['id']]-.3*abs(q['difficulty']-by[q['topic']]['mastery']))
