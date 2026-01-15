"""Simple queue abstraction using Redis."""

import json
from typing import Any, Optional

from infra.redis_client import get_redis


class Queue:
    """
    Simple queue abstraction using Redis lists.
    
    This provides a basic FIFO queue for background job processing.
    In production, you might want to use a more robust queue system
    like Celery or RQ, but this keeps dependencies minimal.
    """

    def __init__(self, name: str):
        """
        Initialize a queue.
        
        Args:
            name: Queue name (used as Redis key prefix)
        """
        self.name = name
        self.redis = get_redis()

    def enqueue(self, job_data: dict[str, Any]) -> None:
        """
        Add a job to the queue.
        
        Args:
            job_data: Dictionary containing job data (must be JSON-serializable)
        """
        job_json = json.dumps(job_data)
        self.redis.lpush(f"queue:{self.name}", job_json)

    def dequeue(self, timeout: int = 0) -> Optional[dict[str, Any]]:
        """
        Remove and return a job from the queue.
        
        Args:
            timeout: Blocking timeout in seconds (0 = non-blocking)
            
        Returns:
            Job data dictionary, or None if queue is empty
        """
        result = self.redis.brpop(f"queue:{self.name}", timeout=timeout)
        if result:
            _, job_json = result
            return json.loads(job_json)
        return None

    def size(self) -> int:
        """Get the current queue size."""
        return self.redis.llen(f"queue:{self.name}")
