def order(topics):
    remaining={t['id']:set(t['deps']) for t in topics}; result=[]
    while remaining:
        ready=sorted(k for k,v in remaining.items() if not v)
        if not ready: raise ValueError('Cycle or unknown prerequisite')
        result.extend(ready)
        for k in ready: del remaining[k]
        for v in remaining.values(): v.difference_update(ready)
    return result

def ready(t, topics):
    return all(topics[k]['mastery']>=.55 for k in t['deps'])

def impact(k, topics):
    seen=set(); frontier=[k]
    while frontier:
        x=frontier.pop()
        for t in topics.values():
            if x in t['deps'] and t['id'] not in seen: seen.add(t['id']); frontier.append(t['id'])
    return len(seen)
