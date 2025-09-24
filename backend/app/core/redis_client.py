import redis
from app.core.config import settings
import logging
import json
from typing import Any, Optional, Union
import pickle

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client for caching and session management."""
    
    def __init__(self):
        self.redis_client = None
        self.connect()
    
    def connect(self):
        """Connect to Redis server."""
        try:
            self.redis_client = redis.from_url(
                settings.REDIS_URL,
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
                health_check_interval=30
            )
            # Test connection
            self.redis_client.ping()
            logger.info("Connected to Redis successfully")
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from Redis."""
        try:
            if not self.redis_client:
                return None
                
            value = self.redis_client.get(key)
            if value:
                # Try to unpickle first, then JSON, then return as string
                try:
                    return pickle.loads(value)
                except:
                    try:
                        return json.loads(value.decode('utf-8'))
                    except:
                        return value.decode('utf-8')
            return None
            
        except Exception as e:
            logger.error(f"Error getting key {key} from Redis: {e}")
            return None
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire: Optional[int] = None,
        serialize: str = "pickle"
    ) -> bool:
        """Set value in Redis."""
        try:
            if not self.redis_client:
                return False
            
            # Serialize value
            if serialize == "pickle":
                serialized_value = pickle.dumps(value)
            elif serialize == "json":
                serialized_value = json.dumps(value)
            else:
                serialized_value = str(value)
            
            result = self.redis_client.set(key, serialized_value, ex=expire)
            return bool(result)
            
        except Exception as e:
            logger.error(f"Error setting key {key} in Redis: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from Redis."""
        try:
            if not self.redis_client:
                return False
                
            result = self.redis_client.delete(key)
            return bool(result)
            
        except Exception as e:
            logger.error(f"Error deleting key {key} from Redis: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in Redis."""
        try:
            if not self.redis_client:
                return False
                
            return bool(self.redis_client.exists(key))
            
        except Exception as e:
            logger.error(f"Error checking key {key} existence in Redis: {e}")
            return False
    
    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment value in Redis."""
        try:
            if not self.redis_client:
                return None
                
            return self.redis_client.incr(key, amount)
            
        except Exception as e:
            logger.error(f"Error incrementing key {key} in Redis: {e}")
            return None
    
    async def set_hash(self, key: str, mapping: dict, expire: Optional[int] = None) -> bool:
        """Set hash in Redis."""
        try:
            if not self.redis_client:
                return False
            
            # Serialize hash values
            serialized_mapping = {}
            for k, v in mapping.items():
                if isinstance(v, (dict, list)):
                    serialized_mapping[k] = json.dumps(v)
                else:
                    serialized_mapping[k] = str(v)
            
            result = self.redis_client.hset(key, mapping=serialized_mapping)
            
            if expire:
                self.redis_client.expire(key, expire)
                
            return bool(result)
            
        except Exception as e:
            logger.error(f"Error setting hash {key} in Redis: {e}")
            return False
    
    async def get_hash(self, key: str) -> Optional[dict]:
        """Get hash from Redis."""
        try:
            if not self.redis_client:
                return None
                
            hash_data = self.redis_client.hgetall(key)
            if not hash_data:
                return None
            
            # Deserialize hash values
            result = {}
            for k, v in hash_data.items():
                k_str = k.decode('utf-8') if isinstance(k, bytes) else k
                v_str = v.decode('utf-8') if isinstance(v, bytes) else v
                
                try:
                    result[k_str] = json.loads(v_str)
                except:
                    result[k_str] = v_str
                    
            return result
            
        except Exception as e:
            logger.error(f"Error getting hash {key} from Redis: {e}")
            return None
    
    def close(self):
        """Close Redis connection."""
        try:
            if self.redis_client:
                self.redis_client.close()
                logger.info("Redis connection closed")
        except Exception as e:
            logger.error(f"Error closing Redis connection: {e}")


# Global Redis client instance
redis_client = RedisClient()