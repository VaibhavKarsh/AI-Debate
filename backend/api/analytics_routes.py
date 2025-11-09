"""
Analytics API endpoints for Phase 2.
Provides statistics, trends, and performance metrics.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database.db import get_db
from services.analytics_service import AnalyticsService


# Create router
analytics_router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@analytics_router.get("/platform-stats")
async def get_platform_stats(db: Session = Depends(get_db)):
    """
    Get overall platform statistics.
    
    Returns:
    - total_users: Total number of registered users
    - active_users_30d: Users active in the last 30 days
    - total_debates: Total number of debates created
    - total_turns: Total number of turns played
    - total_votes: Total number of votes cast
    - average_turns_per_debate: Average turn count per debate
    """
    stats = AnalyticsService.get_platform_statistics(db)
    return stats


@analytics_router.get("/engagement")
async def get_engagement_metrics(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """
    Get engagement metrics for the last N days.
    
    - days: Number of days to analyze (default: 30)
    
    Returns:
    - new_users: New users in period
    - new_debates: New debates in period
    - new_turns: New turns in period
    - new_votes: New votes in period
    """
    metrics = AnalyticsService.get_user_engagement_metrics(db, days)
    return metrics


@analytics_router.get("/top-users")
async def get_top_users(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get top users by debate creation and engagement.
    
    - limit: Number of users to return (default: 10)
    
    Returns list of top users with:
    - username
    - debates_created
    - average_rating
    - followers
    """
    users = AnalyticsService.get_top_users(db, limit)
    return users


@analytics_router.get("/trending-debates")
async def get_trending_debates(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get trending debates based on engagement (votes and turns).
    
    - limit: Number of debates to return (default: 10)
    
    Returns list of trending debates with:
    - topic
    - difficulty
    - vote_count
    - turn_count
    - engagement_score
    """
    debates = AnalyticsService.get_trending_debates(db, limit)
    return debates


@analytics_router.get("/difficulty-distribution")
async def get_difficulty_distribution(db: Session = Depends(get_db)):
    """
    Get distribution of debates by difficulty level.
    
    Returns:
    - easy: Number of easy debates
    - normal: Number of normal debates
    - hard: Number of hard debates
    """
    distribution = AnalyticsService.get_difficulty_distribution(db)
    return distribution


@analytics_router.get("/timeline")
async def get_timeline_stats(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """
    Get daily statistics for the last N days.
    
    - days: Number of days to analyze (default: 30)
    
    Returns list of daily stats with:
    - date
    - debates: Debates created that day
    - votes: Votes cast that day
    """
    timeline = AnalyticsService.get_timeline_stats(db, days)
    return timeline


@analytics_router.get("/user/{user_id}/performance")
async def get_user_performance(user_id: str, db: Session = Depends(get_db)):
    """
    Get detailed performance metrics for a specific user.
    
    Returns:
    - debates_created
    - debates_participated
    - average_rating
    - total_votes_received
    - followers
    - average_debate_turns
    - total_comments
    """
    performance = AnalyticsService.get_user_performance(db, user_id)
    return performance


@analytics_router.get("/debate/{debate_id}/votes")
async def get_vote_distribution(debate_id: str, db: Session = Depends(get_db)):
    """
    Get vote distribution for a specific debate.
    
    Returns vote counts by type:
    - agree
    - disagree
    - highlight
    """
    distribution = AnalyticsService.get_vote_distribution(db, debate_id)
    return distribution
