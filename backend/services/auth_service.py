"""
Authentication service for user management.
Handles JWT token generation, password hashing, and user validation.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from database.user_models import User, UserProfile, UserStatistics
from core.config import settings
from core.models import UserCreate, UserResponse, TokenResponse


# Password hashing context
# Using bcrypt for password hashing with explicit backend
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=12
)


class AuthService:
    """Service for handling user authentication and JWT tokens."""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password using bcrypt."""
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a plain password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def create_access_token(user_id: str, expires_delta: Optional[timedelta] = None) -> str:
        """Create a JWT access token."""
        if expires_delta is None:
            expires_delta = timedelta(hours=settings.ACCESS_TOKEN_EXPIRE_HOURS)
        
        expire = datetime.now(timezone.utc) + expires_delta
        to_encode = {
            "sub": user_id,
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "type": "access"
        }
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        return encoded_jwt
    
    @staticmethod
    def create_refresh_token(user_id: str, expires_delta: Optional[timedelta] = None) -> str:
        """Create a JWT refresh token."""
        if expires_delta is None:
            expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
        expire = datetime.now(timezone.utc) + expires_delta
        to_encode = {
            "sub": user_id,
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "type": "refresh"
        }
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        return encoded_jwt
    
    @staticmethod
    def verify_token(token: str) -> Optional[str]:
        """
        Verify a JWT token and return the user ID.
        Returns None if token is invalid or expired.
        """
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM]
            )
            user_id: str = payload.get("sub")
            if user_id is None:
                return None
            return user_id
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    @staticmethod
    def register_user(
        db: Session,
        user_data: UserCreate
    ) -> Tuple[Optional[User], Optional[str]]:
        """
        Register a new user.
        Returns tuple of (User, error_message).
        Error message is None if successful.
        """
        # Check if user already exists
        existing_user = db.query(User).filter(
            (User.email == user_data.email) |
            (User.username == user_data.username)
        ).first()
        
        if existing_user:
            if existing_user.email == user_data.email:
                return None, "Email already registered"
            else:
                return None, "Username already taken"
        
        # Create new user
        hashed_password = AuthService.hash_password(user_data.password)
        new_user = User(
            email=user_data.email,
            username=user_data.username,
            password_hash=hashed_password,
            avatar_url=None
        )
        
        db.add(new_user)
        db.flush()  # Get the user ID
        
        # Create user profile
        profile = UserProfile(user_id=new_user.id)
        db.add(profile)
        
        # Create user statistics
        statistics = UserStatistics(user_id=new_user.id)
        db.add(statistics)
        
        db.commit()
        db.refresh(new_user)
        
        return new_user, None
    
    @staticmethod
    def authenticate_user(
        db: Session,
        email: str,
        password: str
    ) -> Optional[User]:
        """
        Authenticate a user by email and password.
        Returns User if successful, None otherwise.
        """
        user = db.query(User).filter(User.email == email).first()
        
        if not user:
            return None
        
        if not AuthService.verify_password(password, user.password_hash):
            return None
        
        return user
    
    @staticmethod
    def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
        """Get a user by ID."""
        return db.query(User).filter(User.id == user_id).first()
    
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Get a user by email."""
        return db.query(User).filter(User.email == email).first()
    
    @staticmethod
    def get_user_by_username(db: Session, username: str) -> Optional[User]:
        """Get a user by username."""
        return db.query(User).filter(User.username == username).first()
    
    @staticmethod
    def update_user_profile(
        db: Session,
        user_id: str,
        **kwargs
    ) -> Optional[User]:
        """Update user profile information."""
        user = AuthService.get_user_by_id(db, user_id)
        if not user:
            return None
        
        # Update avatar_url if provided
        if "avatar_url" in kwargs:
            user.avatar_url = kwargs["avatar_url"]
        
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def change_password(
        db: Session,
        user_id: str,
        old_password: str,
        new_password: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Change user password.
        Returns tuple of (success, error_message).
        """
        user = AuthService.get_user_by_id(db, user_id)
        if not user:
            return False, "User not found"
        
        # Verify old password
        if not AuthService.verify_password(old_password, user.password_hash):
            return False, "Current password is incorrect"
        
        # Update password
        user.password_hash = AuthService.hash_password(new_password)
        db.commit()
        
        return True, None
    
    @staticmethod
    def delete_user(db: Session, user_id: str) -> Tuple[bool, Optional[str]]:
        """
        Delete a user account and all related data.
        Returns tuple of (success, error_message).
        """
        user = AuthService.get_user_by_id(db, user_id)
        if not user:
            return False, "User not found"
        
        try:
            # Cascade delete will handle related tables
            db.delete(user)
            db.commit()
            return True, None
        except Exception as e:
            db.rollback()
            return False, str(e)
