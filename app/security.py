"""Bounded public demo traffic and response security headers.

Single-process rate limiter by default; Redis is optional across replicas.
"""
from collections import OrderedDict
from threading import Lock
import os
import time
import hashlib

buckets=OrderedDict()
lock=Lock()
def allowed(identity,limit=30,window=60):
    key=hashlib.sha256(identity.encode()).hexdigest()
    url=os.getenv("REDIS_URL")
    if url:
        try:
            import redis
            client=redis.Redis.from_url(url,socket_connect_timeout=2,socket_timeout=2)
            bucket="finresolve:rate:"+key+":"+str(int(time.time()//window))
            with client.pipeline(transaction=True) as pipe:
                count,_=pipe.incr(bucket).expire(bucket,window*2).execute()
            return count<=limit
        except Exception: return False
    now=time.monotonic()
    with lock:
        data=buckets.get(key,(now,0))
        start,count=data if now-data[0]<window else (now,0)
        if count>=limit: return False
        buckets[key]=(start,count+1);buckets.move_to_end(key)
        while len(buckets)>4096: buckets.popitem(last=False)
        return True
