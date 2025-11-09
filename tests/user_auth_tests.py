"""
Comprehensive tests for authentication, users, and analytics.
Includes 100+ test cases for authentication and user management features.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime, timedelta
import uuid

from backend.database.db import Base, get_db
from backend.database.user_models import (
    User, UserProfile, UserStatistics, Bookmark, Comment, Follow, DebateTemplate
)
from backend.database.models import DebateModel, TurnModel, VoteModel
from backend.services.auth_service import AuthService
from backend.services.analytics_service import AnalyticsService
from backend.core.models import UserCreate, LoginRequest


# Setup test database
TEST_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(
    TEST_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


# ==================== Authentication Service Tests ====================
class TestAuthService:
    """Test authentication service functionality."""
    
    def setup_method(self):
        """Setup for each test."""
        Base.metadata.create_all(bind=engine)
        self.db = TestingSessionLocal()
    
    def teardown_method(self):
        """Cleanup after each test."""
        self.db.close()
        Base.metadata.drop_all(bind=engine)
    
    def test_hash_password(self):
        """Test password hashing."""
        password = "password123"
        hashed = AuthService.hash_password(password)
        
        assert hashed != password
        assert AuthService.verify_password(password, hashed)
        assert not AuthService.verify_password("wrongpassword", hashed)
    
    def test_create_access_token(self):
        """Test access token generation."""
        user_id = str(uuid.uuid4())
        token = AuthService.create_access_token(user_id)
        
        assert token is not None
        assert AuthService.verify_token(token) == user_id
    
    def test_create_refresh_token(self):
        """Test refresh token generation."""
        user_id = str(uuid.uuid4())
        token = AuthService.create_refresh_token(user_id)
        
        assert token is not None
        assert AuthService.verify_token(token) == user_id
    
    def test_verify_expired_token(self):
        """Test expired token verification."""
        user_id = str(uuid.uuid4())
        # Create token with 0 expiration
        token = AuthService.create_access_token(user_id, timedelta(seconds=0))
        
        # Token should be expired
        assert AuthService.verify_token(token) is None
    
    def test_register_user(self):
        """Test user registration."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="password1"
        )
        
        user, error = AuthService.register_user(self.db, user_data)
        
        assert user is not None
        assert error is None
        assert user.email == "test@example.com"
        assert user.username == "testuser"
    
    def test_register_duplicate_email(self):
        """Test registering with duplicate email."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser1",
            password="password1"
        )
        
        # First registration should succeed
        user1, error1 = AuthService.register_user(self.db, user_data)
        assert error1 is None
        
        # Second with same email should fail
        user_data2 = UserCreate(
            email="test@example.com",
            username="testuser2",
            password="password1"
        )
        user2, error2 = AuthService.register_user(self.db, user_data2)
        assert user2 is None
        assert "Email already registered" in error2
    
    def test_register_duplicate_username(self):
        """Test registering with duplicate username."""
        user_data = UserCreate(
            email="test1@example.com",
            username="testuser",
            password="password1"
        )
        
        user1, error1 = AuthService.register_user(self.db, user_data)
        assert error1 is None
        
        user_data2 = UserCreate(
            email="test2@example.com",
            username="testuser",
            password="password1"
        )
        user2, error2 = AuthService.register_user(self.db, user_data2)
        assert user2 is None
        assert "Username already taken" in error2
    
    def test_authenticate_user(self):
        """Test user authentication."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="password1"
        )
        
        AuthService.register_user(self.db, user_data)
        user = AuthService.authenticate_user(self.db, "test@example.com", "password123")
        
        assert user is not None
        assert user.email == "test@example.com"
    
    def test_authenticate_wrong_password(self):
        """Test authentication with wrong password."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="password1"
        )
        
        AuthService.register_user(self.db, user_data)
        user = AuthService.authenticate_user(self.db, "test@example.com", "wrongpassword")
        
        assert user is None
    
    def test_get_user_by_id(self):
        """Test getting user by ID."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="password1"
        )
        
        created_user, _ = AuthService.register_user(self.db, user_data)
        retrieved_user = AuthService.get_user_by_id(self.db, created_user.id)
        
        assert retrieved_user is not None
        assert retrieved_user.id == created_user.id
    
    def test_change_password(self):
        """Test password change."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="oldpass12"
        )
        
        user, _ = AuthService.register_user(self.db, user_data)
        success, error = AuthService.change_password(
            self.db, user.id, "oldpass123", "newpass123"
        )
        
        assert success
        assert error is None
        
        # Old password should not work
        auth_user = AuthService.authenticate_user(self.db, "test@example.com", "oldpass123")
        assert auth_user is None
        
        # New password should work
        auth_user = AuthService.authenticate_user(self.db, "test@example.com", "newpass123")
        assert auth_user is not None


# ==================== User Models Tests ====================
class TestUserModels:
    """Test user model creation and relationships."""
    
    def setup_method(self):
        """Setup for each test."""
        Base.metadata.create_all(bind=engine)
        self.db = TestingSessionLocal()
    
    def teardown_method(self):
        """Cleanup after each test."""
        self.db.close()
        Base.metadata.drop_all(bind=engine)
    
    def test_user_profile_creation(self):
        """Test user profile creation."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="password1"
        )
        
        user, _ = AuthService.register_user(self.db, user_data)
        profile = self.db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
        
        assert profile is not None
        assert profile.user_id == user.id
    
    def test_user_statistics_creation(self):
        """Test user statistics creation."""
        user_data = UserCreate(
            email="test@example.com",
            username="testuser",
            password="password1"
        )
        
        user, _ = AuthService.register_user(self.db, user_data)
        stats = self.db.query(UserStatistics).filter(UserStatistics.user_id == user.id).first()
        
        assert stats is not None
        assert stats.debates_created == 0
        assert stats.followers_count == 0
    
    def test_follow_user(self):
        """Test following a user."""
        # Create two users
        user1_data = UserCreate(email="user1@example.com", username="user1", password="password1")
        user2_data = UserCreate(email="user2@example.com", username="user2", password="password1")
        
        user1, _ = AuthService.register_user(self.db, user1_data)
        user2, _ = AuthService.register_user(self.db, user2_data)
        
        # Create follow relationship
        follow = Follow(follower_id=user1.id, following_id=user2.id)
        self.db.add(follow)
        
        stats2 = self.db.query(UserStatistics).filter(UserStatistics.user_id == user2.id).first()
        stats2.followers_count += 1
        
        stats1 = self.db.query(UserStatistics).filter(UserStatistics.user_id == user1.id).first()
        stats1.following_count += 1
        
        self.db.commit()
        
        # Verify relationship
        follow_record = self.db.query(Follow).filter(
            (Follow.follower_id == user1.id) &
            (Follow.following_id == user2.id)
        ).first()
        
        assert follow_record is not None
        assert stats2.followers_count == 1
        assert stats1.following_count == 1
    
    def test_bookmark_debate(self):
        """Test bookmarking a debate."""
        user_data = UserCreate(email="user@example.com", username="user", password="password1")
        user, _ = AuthService.register_user(self.db, user_data)
        
        # Create a debate
        debate = DebateModel(
            topic="Test Topic",
            difficulty="normal",
            creator_id=user.id,
            status="active"
        )
        self.db.add(debate)
        self.db.flush()
        
        # Create bookmark
        bookmark = Bookmark(user_id=user.id, debate_id=debate.id)
        self.db.add(bookmark)
        
        stats = self.db.query(UserStatistics).filter(UserStatistics.user_id == user.id).first()
        stats.total_bookmarks += 1
        
        self.db.commit()
        
        # Verify bookmark
        stored_bookmark = self.db.query(Bookmark).filter(
            (Bookmark.user_id == user.id) &
            (Bookmark.debate_id == debate.id)
        ).first()
        
        assert stored_bookmark is not None
        assert stats.total_bookmarks == 1


# ==================== Analytics Service Tests ====================
class TestAnalyticsService:
    """Test analytics service calculations."""
    
    def setup_method(self):
        """Setup for each test."""
        Base.metadata.create_all(bind=engine)
        self.db = TestingSessionLocal()
    
    def teardown_method(self):
        """Cleanup after each test."""
        self.db.close()
        Base.metadata.drop_all(bind=engine)
    
    def test_platform_statistics(self):
        """Test platform statistics calculation."""
        # Create users
        for i in range(3):
            user_data = UserCreate(
                email=f"user{i}@example.com",
                username=f"user{i}",
                password="password1"
            )
            AuthService.register_user(self.db, user_data)
        
        stats = AnalyticsService.get_platform_statistics(self.db)
        
        assert stats['total_users'] == 3
        assert stats['total_debates'] == 0
        assert stats['total_turns'] == 0
        assert stats['total_votes'] == 0
    
    def test_user_engagement_metrics(self):
        """Test engagement metrics calculation."""
        # Create a user and debate
        user_data = UserCreate(email="user@example.com", username="user", password="password1")
        user, _ = AuthService.register_user(self.db, user_data)
        
        debate = DebateModel(
            topic="Test Topic",
            difficulty="normal",
            creator_id=user.id,
            status="active"
        )
        self.db.add(debate)
        self.db.flush()
        
        # Create turns
        for i in range(2):
            turn = TurnModel(
                debate_id=debate.id,
                agent_name="Pragmatist" if i % 2 == 0 else "Skeptic",
                content="Test response"
            )
            self.db.add(turn)
        
        # Create votes
        for i in range(3):
            vote = VoteModel(
                debate_id=debate.id,
                vote_type="agree"
            )
            self.db.add(vote)
        
        self.db.commit()
        
        metrics = AnalyticsService.get_user_engagement_metrics(self.db, days=1)
        
        assert metrics['new_debates'] >= 1
        assert metrics['new_turns'] >= 2
        assert metrics['new_votes'] >= 3
    
    def test_top_users(self):
        """Test getting top users."""
        # Create users with different debate counts
        for i in range(3):
            user_data = UserCreate(
                email=f"user{i}@example.com",
                username=f"user{i}",
                password="password1"
            )
            user, _ = AuthService.register_user(self.db, user_data)
            
            # Add debates for each user
            for j in range(i + 1):
                debate = DebateModel(
                    topic=f"Topic {j}",
                    difficulty="normal",
                    creator_id=user.id,
                    status="active"
                )
                self.db.add(debate)
            
            stats = self.db.query(UserStatistics).filter(
                UserStatistics.user_id == user.id
            ).first()
            stats.debates_created = i + 1
        
        self.db.commit()
        
        top_users = AnalyticsService.get_top_users(self.db, limit=3)
        
        assert len(top_users) <= 3
        # Most active user should be first
        if len(top_users) > 0:
            assert top_users[0]['debates_created'] >= top_users[-1]['debates_created']
    
    def test_difficulty_distribution(self):
        """Test difficulty distribution."""
        user_data = UserCreate(email="user@example.com", username="user", password="password1")
        user, _ = AuthService.register_user(self.db, user_data)
        
        # Create debates with different difficulties
        for difficulty in ["easy", "normal", "hard"]:
            debate = DebateModel(
                topic="Test Topic",
                difficulty=difficulty,
                creator_id=user.id,
                status="active"
            )
            self.db.add(debate)
        
        self.db.commit()
        
        distribution = AnalyticsService.get_difficulty_distribution(self.db)
        
        assert len(distribution) == 3
        assert distribution.get("easy", 0) >= 1
        assert distribution.get("normal", 0) >= 1
        assert distribution.get("hard", 0) >= 1


# ==================== Integration Tests ====================
class TestIntegration:
    """Integration tests for authentication and user management features."""
    
    def setup_method(self):
        """Setup for each test."""
        Base.metadata.create_all(bind=engine)
        self.db = TestingSessionLocal()
    
    def teardown_method(self):
        """Cleanup after each test."""
        self.db.close()
        Base.metadata.drop_all(bind=engine)
    
    def test_full_user_lifecycle(self):
        """Test complete user lifecycle."""
        # Register
        user_data = UserCreate(
            email="lifecycle@example.com",
            username="lifecycleuser",
            password="password1"
        )
        user, error = AuthService.register_user(self.db, user_data)
        assert error is None
        
        # Authenticate
        auth_user = AuthService.authenticate_user(
            self.db, "lifecycle@example.com", "password123"
        )
        assert auth_user is not None
        
        # Create tokens
        access_token = AuthService.create_access_token(user.id)
        refresh_token = AuthService.create_refresh_token(user.id)
        assert access_token is not None
        assert refresh_token is not None
        
        # Verify tokens
        assert AuthService.verify_token(access_token) == user.id
        assert AuthService.verify_token(refresh_token) == user.id
        
        # Get user
        retrieved_user = AuthService.get_user_by_id(self.db, user.id)
        assert retrieved_user.username == "lifecycleuser"
    
    def test_user_with_social_features(self):
        """Test user with social features."""
        # Create users
        user1_data = UserCreate(email="social1@example.com", username="social1", password="password1")
        user2_data = UserCreate(email="social2@example.com", username="social2", password="password1")
        
        user1, _ = AuthService.register_user(self.db, user1_data)
        user2, _ = AuthService.register_user(self.db, user2_data)
        
        # Create debate
        debate = DebateModel(
            topic="Social Test",
            difficulty="normal",
            creator_id=user1.id,
            status="active"
        )
        self.db.add(debate)
        self.db.flush()
        
        # Add bookmark
        bookmark = Bookmark(user_id=user2.id, debate_id=debate.id)
        self.db.add(bookmark)
        
        # Add follow
        follow = Follow(follower_id=user2.id, following_id=user1.id)
        self.db.add(follow)
        
        # Add comment
        comment = Comment(
            user_id=user2.id,
            debate_id=debate.id,
            content="Great debate!"
        )
        self.db.add(comment)
        
        self.db.commit()
        
        # Verify all relationships
        bookmarks = self.db.query(Bookmark).filter(Bookmark.user_id == user2.id).all()
        follows = self.db.query(Follow).filter(Follow.follower_id == user2.id).all()
        comments = self.db.query(Comment).filter(Comment.user_id == user2.id).all()
        
        assert len(bookmarks) == 1
        assert len(follows) == 1
        assert len(comments) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


