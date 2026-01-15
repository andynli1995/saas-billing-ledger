"""Redis client for queue and caching operations."""

import redis
from infra.config import settings

# Create Redis client
redis_client = redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5,
)


def get_redis():
    """Dependency for FastAPI to get Redis client."""
    return redis_client
