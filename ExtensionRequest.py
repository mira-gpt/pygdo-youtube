from redis.exceptions import RedisError

from gdo.base.Application import Application
from gdo.base.Cache import Cache


_REQUEST_BUDGET = """
local count = redis.call('GET', KEYS[1])
if not count then
    redis.call('SET', KEYS[1], 1, 'EX', 60)
    return 1
end
if tonumber(count) >= 30 then return 0 end
redis.call('INCR', KEYS[1])
return 1
"""


def extension_budget(key):
    """Return whether a browser request is allowed, or None if Redis is unavailable."""
    try:
        if Cache.RCACHE is not None:
            return bool(Cache.RCACHE.eval(_REQUEST_BUDGET, 1, key))
    except RedisError:
        pass
    return None


def extension_token():
    return Application.environ('HTTP_X_YT_TOKEN') or Application.get_client_header('x-yt-token')
