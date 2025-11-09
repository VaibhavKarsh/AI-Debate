"""
User models for database persistence.
Includes User, UserProfile, and UserStatistics models for Phase 2.
"""

from sqlalchemy import Column, String, DateTime, Text, Integer, Float, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from database.db import Base


class User(Base):
    """
    User account model for authentication.
    Stores user credentials and basic profile information.
    """
    __tablename__ = "users"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Credentials
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    
    # Profile
    avatar_url = Column(String(500), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    
    # Relationships
    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    statistics = relationship("UserStatistics", back_populates="user", uselist=False, cascade="all, delete-orphan")
    debates_created = relationship("DebateModel", back_populates="creator", foreign_keys="DebateModel.creator_id")
    bookmarks = relationship("Bookmark", back_populates="user", cascade="all, delete-orphan")
    comments = relationship("Comment", back_populates="user", cascade="all, delete-orphan")
    followers = relationship(
        "Follow",
        foreign_keys="Follow.following_id",
        back_populates="following",
        cascade="all, delete-orphan"
    )
    following = relationship(
        "Follow",
        foreign_keys="Follow.follower_id",
        back_populates="follower",
        cascade="all, delete-orphan"
    )
    
    def __repr__(self):
        return f"<User(id={self.id}, email={self.email}, username={self.username})>"
    
    def to_dict(self):
        """Convert user to dictionary"""
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "avatar_url": self.avatar_url,
            "created_at": self.created_at,
        }


class UserProfile(Base):
    """
    Extended user profile information.
    Stores bio, location, and preferences.
    """
    __tablename__ = "user_profiles"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign key
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, unique=True, index=True)
    
    # Profile information
    bio = Column(Text, nullable=True)
    location = Column(String(255), nullable=True)
    website = Column(String(500), nullable=True)
    
    # Preferences (stored as JSON in database)
    theme = Column(String(20), default="light")
    language = Column(String(10), default="en")
    email_notifications = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    
    # Relationship
    user = relationship("User", back_populates="profile")
    
    def __repr__(self):
        return f"<UserProfile(user_id={self.user_id})>"
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            "user_id": self.user_id,
            "bio": self.bio,
            "location": self.location,
            "website": self.website,
            "theme": self.theme,
            "language": self.language,
            "email_notifications": self.email_notifications,
        }


class UserStatistics(Base):
    """
    User debate statistics and performance metrics.
    Tracks user engagement and ratings.
    """
    __tablename__ = "user_statistics"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign key
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, unique=True, index=True)
    
    # Statistics
    debates_created = Column(Integer, default=0)
    debates_participated = Column(Integer, default=0)
    total_votes_cast = Column(Integer, default=0)
    total_votes_received = Column(Integer, default=0)
    average_rating = Column(Float, default=0.0)
    highest_rated_debate = Column(String(36), nullable=True)
    
    # Engagement
    total_comments = Column(Integer, default=0)
    total_bookmarks = Column(Integer, default=0)
    followers_count = Column(Integer, default=0)
    following_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    
    # Relationship
    user = relationship("User", back_populates="statistics")
    
    def __repr__(self):
        return f"<UserStatistics(user_id={self.user_id}, debates_created={self.debates_created})>"
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            "debates_created": self.debates_created,
            "debates_participated": self.debates_participated,
            "total_votes_cast": self.total_votes_cast,
            "total_votes_received": self.total_votes_received,
            "average_rating": self.average_rating,
            "total_comments": self.total_comments,
            "total_bookmarks": self.total_bookmarks,
            "followers_count": self.followers_count,
            "following_count": self.following_count,
        }


class Bookmark(Base):
    """
    User bookmarked debates.
    Allows users to save debates for later viewing.
    """
    __tablename__ = "bookmarks"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    
    # Timestamp
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)
    
    # Relationship
    user = relationship("User", back_populates="bookmarks")
    
    def __repr__(self):
        return f"<Bookmark(user_id={self.user_id}, debate_id={self.debate_id})>"


class Comment(Base):
    """
    User comments on debates.
    Allows discussions about debate content.
    """
    __tablename__ = "comments"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    
    # Content
    content = Column(Text, nullable=False)
    likes = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    
    # Relationship
    user = relationship("User", back_populates="comments")
    
    def __repr__(self):
        return f"<Comment(id={self.id}, user_id={self.user_id})>"
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "content": self.content,
            "likes": self.likes,
            "created_at": self.created_at,
        }


class Follow(Base):
    """
    User follow relationships.
    Allows users to follow other users.
    """
    __tablename__ = "follows"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    follower_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    following_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Timestamp
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    follower = relationship(
        "User",
        foreign_keys=[follower_id],
        back_populates="following"
    )
    following = relationship(
        "User",
        foreign_keys=[following_id],
        back_populates="followers"
    )
    
    def __repr__(self):
        return f"<Follow(follower={self.follower_id}, following={self.following_id})>"


class DebateTemplate(Base):
    """
    Pre-configured debate templates for quick start.
    Allows users to create debates from templates.
    """
    __tablename__ = "debate_templates"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Template information
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    topic_suggestion = Column(String(500), nullable=False)
    difficulty = Column(String(20), default="normal")
    category = Column(String(100), nullable=False, index=True)
    sample_prompt = Column(Text, nullable=True)
    
    # Timestamp
    created_at = Column(DateTime, default=datetime.now(timezone.utc), nullable=False)
    
    def __repr__(self):
        return f"<DebateTemplate(id={self.id}, title={self.title})>"
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "topic_suggestion": self.topic_suggestion,
            "difficulty": self.difficulty,
            "category": self.category,
        }
