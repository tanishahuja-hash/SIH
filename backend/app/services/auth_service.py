from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.hash import bcrypt
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Authentication and authorization service."""
    
    def __init__(self):
        self.secret_key = settings.JWT_SECRET
        self.algorithm = settings.JWT_ALGORITHM
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.refresh_token_expire_days = settings.REFRESH_TOKEN_EXPIRE_DAYS
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plain password against its hash."""
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception as e:
            logger.error(f"Error verifying password: {e}")
            return False
    
    def hash_password(self, password: str) -> str:
        """Hash a password."""
        return pwd_context.hash(password)
    
    def create_access_token(self, data: Dict[str, Any]) -> str:
        """Create a JWT access token."""
        try:
            to_encode = data.copy()
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
            to_encode.update({
                "exp": expire,
                "type": "access"
            })
            
            encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
            return encoded_jwt
            
        except Exception as e:
            logger.error(f"Error creating access token: {e}")
            raise ValueError("Failed to create access token")
    
    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        """Create a JWT refresh token."""
        try:
            to_encode = data.copy()
            expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire_days)
            to_encode.update({
                "exp": expire,
                "type": "refresh"
            })
            
            encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
            return encoded_jwt
            
        except Exception as e:
            logger.error(f"Error creating refresh token: {e}")
            raise ValueError("Failed to create refresh token")
    
    def verify_token(self, token: str, token_type: str = "access") -> Optional[Dict[str, Any]]:
        """Verify and decode a JWT token."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            # Check token type
            if payload.get("type") != token_type:
                logger.warning(f"Invalid token type: expected {token_type}, got {payload.get('type')}")
                return None
            
            # Check expiration
            exp = payload.get("exp")
            if exp and datetime.fromtimestamp(exp) < datetime.utcnow():
                logger.warning("Token has expired")
                return None
            
            return payload
            
        except JWTError as e:
            logger.warning(f"JWT decode error: {e}")
            return None
        except Exception as e:
            logger.error(f"Error verifying token: {e}")
            return None
    
    def get_user_id_from_token(self, token: str) -> Optional[str]:
        """Extract user ID from token."""
        payload = self.verify_token(token)
        if payload:
            return payload.get("sub")
        return None
    
    def get_user_role_from_token(self, token: str) -> Optional[str]:
        """Extract user role from token."""
        payload = self.verify_token(token)
        if payload:
            return payload.get("role")
        return None
    
    def create_token_pair(self, user_data: Dict[str, Any]) -> Dict[str, str]:
        """Create both access and refresh tokens for a user."""
        access_token = self.create_access_token(user_data)
        refresh_token = self.create_refresh_token(user_data)
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": self.access_token_expire_minutes * 60
        }
    
    def refresh_access_token(self, refresh_token: str) -> Optional[Dict[str, str]]:
        """Create a new access token from a refresh token."""
        payload = self.verify_token(refresh_token, token_type="refresh")
        
        if not payload:
            return None
        
        # Create new token data (excluding exp and type)
        new_token_data = {
            key: value for key, value in payload.items() 
            if key not in ["exp", "type", "iat"]
        }
        
        return self.create_token_pair(new_token_data)
    
    def check_permission(self, user_role: str, required_permission: str) -> bool:
        """Check if user role has required permission."""
        role_permissions = {
            "ADMIN": ["*"],
            "MANAGER": [
                "read", "write", "review", "approve", "manage_users",
                "view_analytics", "export_data", "manage_schemes"
            ],
            "OPERATOR": [
                "read", "write", "upload_documents", "process_documents",
                "view_claims", "update_claims"
            ],
            "REVIEWER": [
                "read", "review", "approve", "view_claims", "view_analytics"
            ],
            "VIEWER": [
                "read", "view_claims", "view_analytics"
            ],
            "USER": [
                "read", "view_own_claims"
            ]
        }
        
        user_permissions = role_permissions.get(user_role, [])
        return "*" in user_permissions or required_permission in user_permissions
    
    def generate_password_reset_token(self, user_id: str) -> str:
        """Generate a password reset token."""
        data = {
            "sub": user_id,
            "type": "password_reset",
            "exp": datetime.utcnow() + timedelta(hours=1)  # 1 hour expiry
        }
        return jwt.encode(data, self.secret_key, algorithm=self.algorithm)
    
    def verify_password_reset_token(self, token: str) -> Optional[str]:
        """Verify password reset token and return user ID."""
        payload = self.verify_token(token, token_type="password_reset")
        if payload:
            return payload.get("sub")
        return None
    
    def generate_email_verification_token(self, user_id: str, email: str) -> str:
        """Generate an email verification token."""
        data = {
            "sub": user_id,
            "email": email,
            "type": "email_verification",
            "exp": datetime.utcnow() + timedelta(days=7)  # 7 days expiry
        }
        return jwt.encode(data, self.secret_key, algorithm=self.algorithm)
    
    def verify_email_verification_token(self, token: str) -> Optional[Dict[str, str]]:
        """Verify email verification token and return user data."""
        payload = self.verify_token(token, token_type="email_verification")
        if payload:
            return {
                "user_id": payload.get("sub"),
                "email": payload.get("email")
            }
        return None


# Global auth service instance
auth_service = AuthService()