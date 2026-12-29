import redis
from redis import Redis

from app.model.model import settings

pool = redis.ConnectionPool(host=settings.redis_host, port=6379,password=settings.redis_password,db=settings.redis_db, decode_responses=settings.redis_decode_responses)
_redis_client : None|Redis = None

def get_redis_client():
    global  _redis_client
    if _redis_client is not None:
        return _redis_client
    _redis_client = redis.Redis(connection_pool=pool)
    return _redis_client
