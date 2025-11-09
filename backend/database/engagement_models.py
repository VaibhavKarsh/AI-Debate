"""
Phase 5: User Engagement Models
Database models for voting, reactions, side selection, and engagement tracking.
"""

from sqlalchemy import Column, String, DateTime, Text, Integer, Float, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import uuid
from database.db import Base


class ArgumentVote(Base):
    """
    User votes on individual arguments (turns) in a debate.
    Supports upvote/downvote or star ratings.
    """
    __tablename__ = "argument_votes"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    turn_id = Column(String(36), ForeignKey("turns.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Vote data
    vote_value = Column(Integer, nullable=False)  # 1 (upvote) or -1 (downvote), or 1-5 for star rating
    vote_type = Column(String(20), default="upvote", nullable=False)  # "upvote", "star_rating"
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    turn = relationship("TurnModel", foreign_keys=[turn_id])
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<ArgumentVote(id={self.id}, turn_id={self.turn_id}, value={self.vote_value})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "turn_id": self.turn_id,
            "user_id": self.user_id,
            "vote_value": self.vote_value,
            "vote_type": self.vote_type,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class AgentVote(Base):
    """
    User votes on overall agent performance in a debate.
    Used for agent rankings and leaderboards.
    """
    __tablename__ = "agent_votes"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Vote data
    agent_id = Column(String(50), nullable=False, index=True)
    agent_name = Column(String(100), nullable=False)
    rating = Column(Integer, nullable=False)  # 1-5 star rating
    
    # Optional feedback
    comment = Column(Text, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<AgentVote(id={self.id}, agent={self.agent_name}, rating={self.rating})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "rating": self.rating,
            "comment": self.comment,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class SideSelection(Base):
    """
    User's side selection in a debate (pro/con or specific position).
    Tracks which users support which positions.
    """
    __tablename__ = "side_selections"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Side data
    side = Column(String(50), nullable=False)  # "pro", "con", or specific position name
    side_name = Column(String(100), nullable=False)
    confidence_level = Column(Integer, nullable=True)  # 1-5 scale (optional)
    
    # Tracking
    selection_count = Column(Integer, default=1, nullable=False)  # Tracks how many times user switched
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_switched_at = Column(DateTime, nullable=True)
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<SideSelection(id={self.id}, side={self.side}, user={self.user_id})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "user_id": self.user_id,
            "side": self.side,
            "side_name": self.side_name,
            "confidence_level": self.confidence_level,
            "selection_count": self.selection_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_switched_at": self.last_switched_at,
        }


class Reaction(Base):
    """
    Emoji reactions on arguments (🔥, 💯, 🤔, etc.).
    Allows multiple reactions per user per argument.
    """
    __tablename__ = "reactions"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    turn_id = Column(String(36), ForeignKey("turns.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Reaction data
    reaction_type = Column(String(50), nullable=False)  # "fire", "hundred", "thinking", etc.
    emoji = Column(String(10), nullable=False)  # Actual emoji character
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    turn = relationship("TurnModel", foreign_keys=[turn_id])
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<Reaction(id={self.id}, emoji={self.emoji}, turn_id={self.turn_id})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "turn_id": self.turn_id,
            "user_id": self.user_id,
            "reaction_type": self.reaction_type,
            "emoji": self.emoji,
            "created_at": self.created_at,
        }


class ArgumentBookmark(Base):
    """
    User bookmarks/highlights of strong arguments.
    Allows users to save and share favorite arguments.
    """
    __tablename__ = "argument_bookmarks"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    turn_id = Column(String(36), ForeignKey("turns.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Bookmark data
    note = Column(Text, nullable=True)  # Optional user note on why bookmarked
    is_public = Column(Boolean, default=False, nullable=False)  # Can others see this bookmark?
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    turn = relationship("TurnModel", foreign_keys=[turn_id])
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<ArgumentBookmark(id={self.id}, user={self.user_id}, turn={self.turn_id})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "turn_id": self.turn_id,
            "user_id": self.user_id,
            "note": self.note,
            "is_public": self.is_public,
            "created_at": self.created_at,
        }


class EngagementMetrics(Base):
    """
    Tracks user engagement metrics for a debate session.
    Measures participation, time spent, and interaction levels.
    """
    __tablename__ = "engagement_metrics"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign keys
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Engagement data
    time_spent_seconds = Column(Integer, default=0, nullable=False)
    votes_cast = Column(Integer, default=0, nullable=False)
    reactions_added = Column(Integer, default=0, nullable=False)
    bookmarks_created = Column(Integer, default=0, nullable=False)
    side_switches = Column(Integer, default=0, nullable=False)
    
    # Participation tracking
    first_interaction_at = Column(DateTime, nullable=True)
    last_interaction_at = Column(DateTime, nullable=True)
    
    # Engagement score (calculated)
    engagement_score = Column(Float, default=0.0, nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<EngagementMetrics(user={self.user_id}, score={self.engagement_score})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "user_id": self.user_id,
            "time_spent_seconds": self.time_spent_seconds,
            "votes_cast": self.votes_cast,
            "reactions_added": self.reactions_added,
            "bookmarks_created": self.bookmarks_created,
            "side_switches": self.side_switches,
            "first_interaction_at": self.first_interaction_at,
            "last_interaction_at": self.last_interaction_at,
            "engagement_score": self.engagement_score,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class VoteAggregation(Base):
    """
    Cached aggregation of votes for performance.
    Updated periodically to avoid expensive real-time queries.
    """
    __tablename__ = "vote_aggregations"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Reference
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, index=True)
    turn_id = Column(String(36), ForeignKey("turns.id"), nullable=True, index=True)  # Null for debate-level aggregation
    agent_id = Column(String(50), nullable=True, index=True)
    
    # Aggregated data
    total_votes = Column(Integer, default=0, nullable=False)
    upvotes = Column(Integer, default=0, nullable=False)
    downvotes = Column(Integer, default=0, nullable=False)
    average_rating = Column(Float, default=0.0, nullable=False)
    
    # Metadata
    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    turn = relationship("TurnModel", foreign_keys=[turn_id])
    
    def __repr__(self):
        return f"<VoteAggregation(id={self.id}, total_votes={self.total_votes})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "turn_id": self.turn_id,
            "agent_id": self.agent_id,
            "total_votes": self.total_votes,
            "upvotes": self.upvotes,
            "downvotes": self.downvotes,
            "average_rating": self.average_rating,
            "last_updated": self.last_updated,
        }


class DebateSummary(Base):
    """
    Vote-based summary and winner declaration for completed debates.
    Generated after debate completion based on all engagement data.
    """
    __tablename__ = "debate_summaries"
    
    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Foreign key
    debate_id = Column(String(36), ForeignKey("debates.id"), nullable=False, unique=True, index=True)
    
    # Winner information
    winning_side = Column(String(50), nullable=True)
    winning_agent_id = Column(String(50), nullable=True)
    winning_agent_name = Column(String(100), nullable=True)
    is_tie = Column(Boolean, default=False, nullable=False)
    
    # Best arguments
    best_argument_turn_id = Column(String(36), nullable=True)
    best_argument_score = Column(Float, nullable=True)
    
    # Statistics
    total_participants = Column(Integer, default=0, nullable=False)
    total_votes = Column(Integer, default=0, nullable=False)
    total_reactions = Column(Integer, default=0, nullable=False)
    average_engagement_score = Column(Float, default=0.0, nullable=False)
    
    # Side distribution
    side_distribution = Column(JSON, nullable=True)  # {"pro": 60, "con": 40}
    
    # Summary text
    summary_text = Column(Text, nullable=True)
    justification = Column(Text, nullable=True)
    
    # Metadata
    generated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    debate = relationship("DebateModel", foreign_keys=[debate_id])
    
    def __repr__(self):
        return f"<DebateSummary(debate_id={self.debate_id}, winner={self.winning_side})>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "debate_id": self.debate_id,
            "winning_side": self.winning_side,
            "winning_agent_id": self.winning_agent_id,
            "winning_agent_name": self.winning_agent_name,
            "is_tie": self.is_tie,
            "best_argument_turn_id": self.best_argument_turn_id,
            "best_argument_score": self.best_argument_score,
            "total_participants": self.total_participants,
            "total_votes": self.total_votes,
            "total_reactions": self.total_reactions,
            "average_engagement_score": self.average_engagement_score,
            "side_distribution": self.side_distribution,
            "summary_text": self.summary_text,
            "justification": self.justification,
            "generated_at": self.generated_at,
        }
