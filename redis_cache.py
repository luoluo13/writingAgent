import redis
import json
import hashlib

class RedisCache:
    def __init__(self, host='localhost', port=6379, db=0):
        try:
            self.client = redis.Redis(host=host, port=port, db=db, decode_responses=True)
            self.client.ping()
            self.enabled = True
        except Exception:
            self.enabled = False
            self.memory_cache = {}

    def get_key(self, mode, user_input, extra_hash=""):
        raw = f"{mode}:{user_input}:{extra_hash}"
        return f"gen:{hashlib.md5(raw.encode()).hexdigest()}"

    def get(self, key):
        if self.enabled:
            return self.client.get(key)
        return self.memory_cache.get(key)

    def set(self, key, value, ttl=3600):
        if self.enabled:
            self.client.setex(key, ttl, value)
        else:
            self.memory_cache[key] = value

cache = RedisCache()
