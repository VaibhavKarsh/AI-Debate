"""
Pydantic models for request/response validation.
Ensures type safety and automatic documentation.
"""

from pydantic import BaseModel, Field, ConfigDict, field_serializer
from typing import Optional, List
from datetime import datetime
from enum import Enum


# ==================== Enums ====================
class DifficultyLevel(str, Enum):
    """Difficulty levels for debates"""
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"


class VoteType(str, Enum):
    """Types of votes users can cast"""
    AGREE = "agree"
    DISAGREE = "disagree"
    HIGHLIGHT = "highlight"


class DebateStatus(str, Enum):
    """Status of a debate"""
    ACTIVE = "active"
    COMPLETED = "completed"
    ERROR = "error"
    PAUSED = "paused"


# ==================== Request Models ====================
class DebateStartRequest(BaseModel):
    """Request to start a new debate"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "topic": "Should AI replace human teachers?",
            "difficulty": "normal"
        }
    })
    
    topic: str = Field(..., min_length=5, max_length=500, description="Debate topic")
    difficulty: DifficultyLevel = Field(default=DifficultyLevel.NORMAL, description="Difficulty level")


class GenerateResponseRequest(BaseModel):
    """Request to generate agent response"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "agent_id": "pragmatist",
            "turn_number": 1
        }
    })
    
    agent_id: str = Field(..., description="ID of agent to generate response")
    turn_number: Optional[int] = Field(default=None, description="Turn number in debate")


class VoteRequest(BaseModel):
    """Request to cast a vote"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "debate_id": "debate_123",
            "turn_id": "turn_456",
            "agent_id": "pragmatist",
            "vote_type": "agree"
        }
    })
    
    debate_id: str = Field(..., description="ID of debate")
    turn_id: str = Field(..., description="ID of turn being voted on")
    agent_id: str = Field(..., description="ID of agent being voted on")
    vote_type: VoteType = Field(..., description="Type of vote")
    user_id: Optional[str] = Field(default=None, description="Optional user ID")


# ==================== Response Models ====================
class AgentResponseModel(BaseModel):
    """A single agent response in a debate"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "id": "turn_456",  # Turn ID for voting
            "agent_id": "pragmatist",
            "agent_name": "The Pragmatist",
            "avatar": "🎯",
            "response": "Based on practical outcomes...",
            "timestamp": "2025-11-07T10:30:00",
            "turn_number": 1,
            "votes": {
                "agree": 2,
                "disagree": 1,
                "highlight": 0,
                "total": 3
            }
        }
    })
    
    id: str  # ✅ Add turn ID for voting
    agent_id: str
    agent_name: str
    avatar: str
    response: str
    timestamp: datetime
    turn_number: int
    votes: dict = {}  # ✅ Add votes field


class VoteCountResponse(BaseModel):
    """Vote counts for an agent"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "agree": 5,
            "disagree": 2,
            "highlight": 3,
            "total": 10
        }
    })
    
    agree: int
    disagree: int
    highlight: int
    total: int


class DebateSessionResponse(BaseModel):
    """Complete debate session information"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "id": "debate_123",
            "topic": "Should AI replace human teachers?",
            "created_at": "2025-11-07T10:00:00",
            "updated_at": "2025-11-07T10:15:00",
            "status": "active",
            "difficulty": "normal",
            "turns": [],
            "turn_count": 0
        }
    })
    
    id: str
    topic: str
    created_at: datetime
    updated_at: datetime
    status: DebateStatus
    difficulty: DifficultyLevel
    turns: List[AgentResponseModel] = []
    turn_count: int = 0
    
    @field_serializer('created_at', 'updated_at')
    def serialize_datetime(self, value: datetime) -> str:
        """Serialize datetime to ISO format string"""
        return value.isoformat() if value else None


class DebateHistoryResponse(BaseModel):
    """Debate history entry"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "id": "debate_123",
            "topic": "Should AI replace human teachers?",
            "created_at": "2025-11-07T10:00:00",
            "completed_at": "2025-11-07T10:15:00",
            "turn_count": 4,
            "status": "completed",
            "difficulty": "normal"
        }
    })
    
    id: str
    topic: str
    created_at: datetime
    completed_at: Optional[datetime]
    turn_count: int
    status: DebateStatus
    difficulty: DifficultyLevel
    
    @field_serializer('created_at', 'completed_at')
    def serialize_datetime(self, value: datetime) -> str:
        """Serialize datetime to ISO format string"""
        return value.isoformat() if value else None


class HealthCheckResponse(BaseModel):
    """Health check response"""
    model_config = ConfigDict()
    
    status: str = "healthy"
    version: str
    ollama_available: bool
    database_available: bool


class ErrorResponse(BaseModel):
    """Error response model"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "error": "Topic too short",
            "detail": "Topic must be at least 5 characters",
            "code": "VALIDATION_ERROR"
        }
    })
    
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(default=None, description="Detailed error information")
    code: Optional[str] = Field(default=None, description="Error code")


class AgentInfoResponse(BaseModel):
    """Information about an agent"""
    model_config = ConfigDict()
    
    id: str
    name: str
    avatar: str
    color: str
    description: str


class DebateStartResponse(BaseModel):
    """Response when starting a debate"""
    model_config = ConfigDict()
    
    id: str
    topic: str
    difficulty: DifficultyLevel
    status: DebateStatus
    created_at: datetime


class VotesResponse(BaseModel):
    """Response after casting a vote"""
    model_config = ConfigDict()
    
    id: str
    debate_id: str
    turn_id: str
    vote_type: VoteType
    created_at: datetime


# ==================== Authentication Models ====================
class UserCreate(BaseModel):
    """Request to create a new user account"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "email": "user@example.com",
            "username": "john_doe",
            "password": "securepassword123"
        }
    })
    
    email: str = Field(..., description="User email address")
    username: str = Field(..., min_length=3, max_length=50, description="Username")
    password: str = Field(..., min_length=8, description="Password (minimum 8 characters)")


class UserResponse(BaseModel):
    """Response model for user information"""
    model_config = ConfigDict()
    
    id: str
    email: str
    username: str
    avatar_url: Optional[str] = None
    created_at: datetime


class LoginRequest(BaseModel):
    """Request to login user"""
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "email": "user@example.com",
            "password": "securepassword123"
        }
    })
    
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class TokenResponse(BaseModel):
    """Response containing JWT tokens"""
    model_config = ConfigDict()
    
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserUpdate(BaseModel):
    """Request to update user profile"""
    model_config = ConfigDict()
    
    avatar_url: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    """Request to change password"""
    model_config = ConfigDict()
    
    old_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=8, description="New password")


class UserProfileResponse(BaseModel):
    """Response for user profile"""
    model_config = ConfigDict()
    
    user_id: str
    bio: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None
    theme: str = "light"
    language: str = "en"


class UserStatisticsResponse(BaseModel):
    """Response for user statistics"""
    model_config = ConfigDict()
    
    debates_created: int
    debates_participated: int
    total_votes_cast: int
    total_votes_received: int
    average_rating: float
    total_comments: int
    total_bookmarks: int
    followers_count: int
    following_count: int
