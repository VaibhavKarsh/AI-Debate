"""
Phase 5: User Engagement Pydantic Models
Request/response schemas for voting, reactions, and engagement features.
"""

from pydantic import BaseModel, Field, field_serializer
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# Enums
class VoteTypeEnum(str, Enum):
    """Type of vote"""
    UPVOTE = "upvote"
    DOWNVOTE = "downvote"
    STAR_RATING = "star_rating"


class ReactionTypeEnum(str, Enum):
    """Available reaction types"""
    FIRE = "fire"  # 🔥
    HUNDRED = "hundred"  # 💯
    THINKING = "thinking"  # 🤔
    CLAP = "clap"  # 👏
    BRAIN = "brain"  # 🧠
    HEART = "heart"  # ❤️
    LAUGH = "laugh"  # 😂
    SURPRISED = "surprised"  # 😮


class SideEnum(str, Enum):
    """Debate sides"""
    PRO = "pro"
    CON = "con"


# Request Models
class ArgumentVoteRequest(BaseModel):
    """Request to vote on an argument"""
    turn_id: str = Field(..., description="ID of the turn/argument to vote on")
    vote_value: int = Field(..., ge=-1, le=5, description="Vote value: 1 (upvote), -1 (downvote), or 1-5 (star rating)")
    vote_type: VoteTypeEnum = Field(VoteTypeEnum.UPVOTE, description="Type of vote")


class AgentVoteRequest(BaseModel):
    """Request to vote on an agent's performance"""
    agent_id: str = Field(..., description="ID of the agent to rate")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1-5 stars")
    comment: Optional[str] = Field(None, max_length=500, description="Optional feedback comment")


class SideSelectionRequest(BaseModel):
    """Request to select/change side in debate"""
    side: str = Field(..., description="Side to support (pro/con or specific position)")
    side_name: str = Field(..., max_length=100, description="Display name for the side")
    confidence_level: Optional[int] = Field(None, ge=1, le=5, description="Confidence level (1-5)")


class ReactionRequest(BaseModel):
    """Request to add a reaction to an argument"""
    turn_id: str = Field(..., description="ID of the turn/argument")
    reaction_type: ReactionTypeEnum = Field(..., description="Type of reaction")


class BookmarkRequest(BaseModel):
    """Request to bookmark an argument"""
    turn_id: str = Field(..., description="ID of the turn/argument to bookmark")
    note: Optional[str] = Field(None, max_length=500, description="Optional note about why bookmarked")
    is_public: bool = Field(False, description="Make bookmark visible to others")


# Response Models
class ArgumentVoteResponse(BaseModel):
    """Response after voting on an argument"""
    id: str
    debate_id: str
    turn_id: str
    user_id: str
    vote_value: int
    vote_type: str
    created_at: datetime
    updated_at: datetime
    
    # Aggregated data
    total_votes: int = 0
    upvotes: int = 0
    downvotes: int = 0
    average_rating: float = 0.0
    
    @field_serializer('created_at', 'updated_at')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class AgentVoteResponse(BaseModel):
    """Response after voting on an agent"""
    id: str
    debate_id: str
    user_id: str
    agent_id: str
    agent_name: str
    rating: int
    comment: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    @field_serializer('created_at', 'updated_at')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class AgentRankingResponse(BaseModel):
    """Agent ranking in a debate"""
    agent_id: str
    agent_name: str
    total_votes: int
    average_rating: float
    rank: int
    win_rate: Optional[float] = None  # Historical win rate across all debates


class SideSelectionResponse(BaseModel):
    """Response after selecting a side"""
    id: str
    debate_id: str
    user_id: str
    side: str
    side_name: str
    confidence_level: Optional[int] = None
    selection_count: int
    created_at: datetime
    updated_at: datetime
    last_switched_at: Optional[datetime] = None
    
    @field_serializer('created_at', 'updated_at', 'last_switched_at')
    def serialize_dt(self, dt: Optional[datetime], _info):
        return dt.isoformat() if dt else None


class SideDistributionResponse(BaseModel):
    """Distribution of users across sides"""
    side: str
    side_name: str
    user_count: int
    percentage: float
    
    
class ReactionResponse(BaseModel):
    """Response after adding a reaction"""
    id: str
    debate_id: str
    turn_id: str
    user_id: str
    reaction_type: str
    emoji: str
    created_at: datetime
    
    @field_serializer('created_at')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class ReactionSummaryResponse(BaseModel):
    """Summary of reactions on an argument"""
    turn_id: str
    reactions: Dict[str, int] = {}  # {"fire": 5, "thinking": 3, ...}
    total_reactions: int = 0


class BookmarkResponse(BaseModel):
    """Response after bookmarking"""
    id: str
    debate_id: str
    turn_id: str
    user_id: str
    note: Optional[str] = None
    is_public: bool
    created_at: datetime
    
    @field_serializer('created_at')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class EngagementMetricsResponse(BaseModel):
    """User's engagement metrics for a debate"""
    id: str
    debate_id: str
    user_id: str
    time_spent_seconds: int
    votes_cast: int
    reactions_added: int
    bookmarks_created: int
    side_switches: int
    first_interaction_at: Optional[datetime] = None
    last_interaction_at: Optional[datetime] = None
    engagement_score: float
    created_at: datetime
    updated_at: datetime
    
    @field_serializer('first_interaction_at', 'last_interaction_at', 'created_at', 'updated_at')
    def serialize_dt(self, dt: Optional[datetime], _info):
        return dt.isoformat() if dt else None


class VoteAggregationResponse(BaseModel):
    """Aggregated vote data"""
    debate_id: str
    turn_id: Optional[str] = None
    agent_id: Optional[str] = None
    total_votes: int
    upvotes: int
    downvotes: int
    average_rating: float
    last_updated: datetime
    
    @field_serializer('last_updated')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class DebateSummaryResponse(BaseModel):
    """Complete debate summary with winner declaration"""
    id: str
    debate_id: str
    winning_side: Optional[str] = None
    winning_agent_id: Optional[str] = None
    winning_agent_name: Optional[str] = None
    is_tie: bool
    best_argument_turn_id: Optional[str] = None
    best_argument_score: Optional[float] = None
    total_participants: int
    total_votes: int
    total_reactions: int
    average_engagement_score: float
    side_distribution: Optional[Dict[str, int]] = None
    summary_text: Optional[str] = None
    justification: Optional[str] = None
    generated_at: datetime
    
    @field_serializer('generated_at')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class EngagementDashboardResponse(BaseModel):
    """Live engagement dashboard data"""
    debate_id: str
    active_viewers: int
    total_participants: int
    participation_rate: float  # Percentage of viewers who voted
    side_distribution: List[SideDistributionResponse]
    agent_rankings: List[AgentRankingResponse]
    most_voted_argument_id: Optional[str] = None
    most_reacted_argument_id: Optional[str] = None
    engagement_timeline: List[Dict[str, Any]] = []  # Time-series engagement data


class UserVotingHistoryResponse(BaseModel):
    """User's voting history and statistics"""
    user_id: str
    total_votes_cast: int
    total_debates_participated: int
    favorite_side: Optional[str] = None
    average_engagement_score: float
    recent_votes: List[ArgumentVoteResponse] = []
    voting_trends: Dict[str, int] = {}  # {"upvotes": 50, "downvotes": 20, ...}


class LiveVoteUpdateMessage(BaseModel):
    """WebSocket message for live vote updates"""
    event_type: str = "vote_update"
    debate_id: str
    turn_id: Optional[str] = None
    agent_id: Optional[str] = None
    vote_delta: int  # Change in vote count (+1, -1, etc.)
    new_total: int
    timestamp: datetime
    
    @field_serializer('timestamp')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None


class LivePresenceUpdateMessage(BaseModel):
    """WebSocket message for user presence updates"""
    event_type: str = "presence_update"
    debate_id: str
    active_viewers: int
    recent_action: Optional[str] = None  # "user_joined_pro", "user_voted", etc.
    timestamp: datetime
    
    @field_serializer('timestamp')
    def serialize_dt(self, dt: datetime, _info):
        return dt.isoformat() if dt else None
