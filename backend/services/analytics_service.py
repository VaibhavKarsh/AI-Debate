"""
Analytics service for user and debate metrics.
Provides aggregated statistics, trends, and performance data.
"""

from sqlalchemy.orm import Session
from sqlalchemy import func, desc, and_
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any
from database.models import DebateModel, TurnModel, VoteModel
from database.user_models import User, UserStatistics


class AnalyticsService:
    """Service for calculating and retrieving analytics data."""
    
    @staticmethod
    def get_user_engagement_metrics(db: Session, days: int = 30) -> Dict[str, Any]:
        """
        Get engagement metrics for all users in the last N days.
        """
        cutoff_date = datetime.now(timezone.utc)() - timedelta(days=days)
        
        # Total users created in period
        new_users = db.query(func.count(User.id)).filter(
            User.created_at >= cutoff_date
        ).scalar() or 0
        
        # Total debates created in period
        new_debates = db.query(func.count(DebateModel.id)).filter(
            DebateModel.created_at >= cutoff_date
        ).scalar() or 0
        
        # Total turns generated in period
        new_turns = db.query(func.count(TurnModel.id)).filter(
            TurnModel.created_at >= cutoff_date
        ).scalar() or 0
        
        # Total votes cast in period
        new_votes = db.query(func.count(VoteModel.id)).filter(
            VoteModel.created_at >= cutoff_date
        ).scalar() or 0
        
        return {
            "period_days": days,
            "new_users": new_users,
            "new_debates": new_debates,
            "new_turns": new_turns,
            "new_votes": new_votes,
            "timestamp": datetime.now(timezone.utc)()
        }
    
    @staticmethod
    def get_top_users(db: Session, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get top users by debate creation and engagement.
        """
        top_creators = db.query(
            User.id,
            User.username,
            User.avatar_url,
            UserStatistics.debates_created,
            UserStatistics.average_rating,
            UserStatistics.followers_count
        ).join(
            UserStatistics, User.id == UserStatistics.user_id
        ).order_by(
            desc(UserStatistics.debates_created)
        ).limit(limit).all()
        
        result = []
        for user in top_creators:
            result.append({
                "user_id": user[0],
                "username": user[1],
                "avatar_url": user[2],
                "debates_created": user[3],
                "average_rating": float(user[4]) if user[4] else 0.0,
                "followers": user[5]
            })
        
        return result
    
    @staticmethod
    def get_trending_debates(db: Session, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get trending debates based on engagement (votes and turns).
        """
        trending = db.query(
            DebateModel.id,
            DebateModel.topic,
            DebateModel.difficulty,
            DebateModel.created_at,
            func.count(VoteModel.id).label('vote_count'),
            func.count(TurnModel.id).label('turn_count')
        ).outerjoin(VoteModel, DebateModel.id == VoteModel.debate_id).outerjoin(
            TurnModel, DebateModel.id == TurnModel.debate_id
        ).group_by(DebateModel.id).order_by(
            desc('turn_count'), desc('vote_count')
        ).limit(limit).all()
        
        result = []
        for debate in trending:
            result.append({
                "debate_id": debate[0],
                "topic": debate[1],
                "difficulty": debate[2],
                "created_at": debate[3],
                "vote_count": debate[4] or 0,
                "turn_count": debate[5] or 0,
                "engagement_score": (debate[4] or 0) * 0.5 + (debate[5] or 0) * 0.5
            })
        
        return result
    
    @staticmethod
    def get_difficulty_distribution(db: Session) -> Dict[str, int]:
        """
        Get distribution of debates by difficulty level.
        """
        distribution = db.query(
            DebateModel.difficulty,
            func.count(DebateModel.id)
        ).group_by(DebateModel.difficulty).all()
        
        return {difficulty: count for difficulty, count in distribution}
    
    @staticmethod
    def get_user_performance(db: Session, user_id: str) -> Dict[str, Any]:
        """
        Get detailed performance metrics for a specific user.
        """
        user_stats = db.query(UserStatistics).filter(
            UserStatistics.user_id == user_id
        ).first()
        
        if not user_stats:
            return {}
        
        # Get average debate length (turns)
        avg_turns = db.query(
            func.avg(func.count(TurnModel.id))
        ).filter(
            DebateModel.creator_id == user_id
        ).join(
            DebateModel, TurnModel.debate_id == DebateModel.id
        ).group_by(DebateModel.id).scalar() or 0
        
        return {
            "user_id": user_id,
            "debates_created": user_stats.debates_created,
            "debates_participated": user_stats.debates_participated,
            "average_rating": float(user_stats.average_rating),
            "total_votes_received": user_stats.total_votes_received,
            "followers": user_stats.followers_count,
            "average_debate_turns": float(avg_turns),
            "total_comments": user_stats.total_comments
        }
    
    @staticmethod
    def get_vote_distribution(db: Session, debate_id: str) -> Dict[str, int]:
        """
        Get vote distribution for a specific debate.
        """
        votes = db.query(
            VoteModel.vote_type,
            func.count(VoteModel.id)
        ).filter(
            VoteModel.debate_id == debate_id
        ).group_by(VoteModel.vote_type).all()
        
        return {vote_type: count for vote_type, count in votes}
    
    @staticmethod
    def get_timeline_stats(db: Session, days: int = 30) -> List[Dict[str, Any]]:
        """
        Get daily statistics for the last N days.
        """
        result = []
        
        for i in range(days):
            date = datetime.now(timezone.utc)() - timedelta(days=days - i - 1)
            date_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
            date_end = date_start + timedelta(days=1)
            
            debates_count = db.query(func.count(DebateModel.id)).filter(
                and_(
                    DebateModel.created_at >= date_start,
                    DebateModel.created_at < date_end
                )
            ).scalar() or 0
            
            votes_count = db.query(func.count(VoteModel.id)).filter(
                and_(
                    VoteModel.created_at >= date_start,
                    VoteModel.created_at < date_end
                )
            ).scalar() or 0
            
            result.append({
                "date": date_start.date(),
                "debates": debates_count,
                "votes": votes_count
            })
        
        return result
    
    @staticmethod
    def calculate_user_rating(
        db: Session,
        user_id: str
    ) -> float:
        """
        Calculate overall rating for a user based on received votes.
        """
        user_debates = db.query(DebateModel.id).filter(
            DebateModel.creator_id == user_id
        ).all()
        
        if not user_debates:
            return 0.0
        
        debate_ids = [d[0] for d in user_debates]
        
        # Count votes for this user's debates
        agree_votes = db.query(func.count(VoteModel.id)).filter(
            and_(
                VoteModel.debate_id.in_(debate_ids),
                VoteModel.vote_type == "agree"
            )
        ).scalar() or 0
        
        disagree_votes = db.query(func.count(VoteModel.id)).filter(
            and_(
                VoteModel.debate_id.in_(debate_ids),
                VoteModel.vote_type == "disagree"
            )
        ).scalar() or 0
        
        total_votes = agree_votes + disagree_votes
        
        if total_votes == 0:
            return 0.0
        
        # Calculate rating (0-5 scale)
        rating = (agree_votes / total_votes) * 5.0
        return round(rating, 2)
    
    @staticmethod
    def get_platform_statistics(db: Session) -> Dict[str, Any]:
        """
        Get overall platform statistics.
        """
        total_users = db.query(func.count(User.id)).scalar() or 0
        total_debates = db.query(func.count(DebateModel.id)).scalar() or 0
        total_turns = db.query(func.count(TurnModel.id)).scalar() or 0
        total_votes = db.query(func.count(VoteModel.id)).scalar() or 0
        
        # Average debate length
        avg_turns_per_debate = 0
        if total_debates > 0:
            total_turns_val = db.query(func.count(TurnModel.id)).scalar() or 0
            avg_turns_per_debate = round(total_turns_val / total_debates, 2)
        
        # Active users (with at least one debate in last 30 days)
        cutoff = datetime.now(timezone.utc)() - timedelta(days=30)
        active_users = db.query(func.count(func.distinct(DebateModel.creator_id))).filter(
            DebateModel.created_at >= cutoff
        ).scalar() or 0
        
        return {
            "total_users": total_users,
            "active_users_30d": active_users,
            "total_debates": total_debates,
            "total_turns": total_turns,
            "total_votes": total_votes,
            "average_turns_per_debate": avg_turns_per_debate,
            "timestamp": datetime.now(timezone.utc)()
        }
