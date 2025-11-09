"""
Phase 5: Voting and Engagement API Routes
REST endpoints for voting, reactions, side selection, and engagement features.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from database.db import get_db
from services.voting_service import VotingService
from core.engagement_schemas import (
    ArgumentVoteRequest, ArgumentVoteResponse,
    AgentVoteRequest, AgentVoteResponse, AgentRankingResponse,
    SideSelectionRequest, SideSelectionResponse, SideDistributionResponse,
    ReactionRequest, ReactionResponse, ReactionSummaryResponse,
    BookmarkRequest, BookmarkResponse,
    EngagementMetricsResponse, VoteAggregationResponse,
    DebateSummaryResponse, EngagementDashboardResponse
)

router = APIRouter(
    prefix="/api/debates/{debate_id}/engagement",
    tags=["engagement", "voting"]
)


# ==================== Argument Voting ====================

@router.post("/vote/argument", response_model=ArgumentVoteResponse)
async def vote_on_argument(
    debate_id: str,
    request: ArgumentVoteRequest,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """
    Cast or update vote on an argument.
    
    - **turn_id**: ID of the argument/turn to vote on
    - **vote_value**: 1 (upvote), -1 (downvote), or 1-5 (star rating)
    - **vote_type**: Type of vote (upvote/downvote or star_rating)
    
    Returns the vote with aggregated totals.
    """
    service = VotingService(db)
    return await service.vote_on_argument(debate_id, user_id, request)


@router.get("/vote/argument/{turn_id}", response_model=List[ArgumentVoteResponse])
async def get_argument_votes(
    debate_id: str,
    turn_id: str,
    db: Session = Depends(get_db)
):
    """Get all votes for a specific argument"""
    service = VotingService(db)
    return await service.get_argument_votes(turn_id)


@router.delete("/vote/argument/{turn_id}")
async def delete_argument_vote(
    debate_id: str,
    turn_id: str,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """Remove user's vote on an argument"""
    service = VotingService(db)
    success = await service.delete_vote(debate_id, user_id, turn_id)
    
    if success:
        return {"message": "Vote deleted successfully"}
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vote not found"
        )


@router.get("/vote/aggregation", response_model=Optional[VoteAggregationResponse])
async def get_vote_aggregation(
    debate_id: str,
    turn_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get aggregated vote data for debate, argument, or agent"""
    service = VotingService(db)
    return await service.get_vote_aggregation(debate_id, turn_id=turn_id, agent_id=agent_id)


# ==================== Agent Voting ====================

@router.post("/vote/agent", response_model=AgentVoteResponse)
async def vote_on_agent(
    debate_id: str,
    request: AgentVoteRequest,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """
    Rate an agent's performance in the debate.
    
    - **agent_id**: ID of the agent to rate
    - **rating**: 1-5 star rating
    - **comment**: Optional feedback comment
    
    Returns the agent vote record.
    """
    service = VotingService(db)
    return await service.vote_on_agent(debate_id, user_id, request)


@router.get("/rankings", response_model=List[AgentRankingResponse])
async def get_agent_rankings(
    debate_id: str,
    db: Session = Depends(get_db)
):
    """
    Get ranked list of agents by performance.
    
    Returns agents sorted by average rating and total votes.
    """
    service = VotingService(db)
    return await service.get_agent_rankings(debate_id)


# ==================== Side Selection ====================

@router.post("/side", response_model=SideSelectionResponse)
async def select_side(
    debate_id: str,
    request: SideSelectionRequest,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """
    Select or switch to a side in the debate.
    
    - **side**: Side identifier (e.g., "pro", "con")
    - **side_name**: Display name for the side
    - **confidence_level**: Optional 1-5 confidence rating
    
    Tracks side switching frequency.
    """
    service = VotingService(db)
    return await service.select_side(debate_id, user_id, request)


@router.get("/side/distribution", response_model=List[SideDistributionResponse])
async def get_side_distribution(
    debate_id: str,
    db: Session = Depends(get_db)
):
    """
    Get distribution of users across debate sides.
    
    Returns side counts and percentages.
    """
    service = VotingService(db)
    return await service.get_side_distribution(debate_id)


# ==================== Reactions ====================

@router.post("/reaction", response_model=ReactionResponse)
async def add_reaction(
    debate_id: str,
    request: ReactionRequest,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """
    Add emoji reaction to an argument.
    
    - **turn_id**: ID of the argument to react to
    - **reaction_type**: Type of reaction (fire, thinking, clap, etc.)
    
    Returns the reaction record.
    """
    service = VotingService(db)
    return await service.add_reaction(debate_id, user_id, request)


@router.delete("/reaction/{turn_id}/{reaction_type}")
async def remove_reaction(
    debate_id: str,
    turn_id: str,
    reaction_type: str,
    user_id: str = "default_user",  # TODO: Get from auth middleware
    db: Session = Depends(get_db)
):
    """Remove user's reaction from an argument"""
    service = VotingService(db)
    success = await service.remove_reaction(user_id, turn_id, reaction_type)
    
    if success:
        return {"message": "Reaction removed successfully"}
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reaction not found"
        )


@router.get("/reaction/{turn_id}/summary", response_model=ReactionSummaryResponse)
async def get_reaction_summary(
    debate_id: str,
    turn_id: str,
    db: Session = Depends(get_db)
):
    """Get summary of all reactions on an argument"""
    service = VotingService(db)
    return await service.get_reaction_summary(turn_id)


# ==================== Bookmarks ====================

@router.post("/bookmark", response_model=BookmarkResponse)
async def add_bookmark(
    debate_id: str,
    request: BookmarkRequest,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """Bookmark/highlight an argument."""
    service = VotingService(db)
    return await service.add_bookmark(debate_id, user_id, request)


@router.delete("/bookmark/{turn_id}")
async def remove_bookmark(
    debate_id: str,
    turn_id: str,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """Remove a bookmark"""
    service = VotingService(db)
    success = await service.remove_bookmark(user_id, turn_id)
    
    if success:
        return {"message": "Bookmark removed successfully"}
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found"
        )


@router.get("/bookmark", response_model=List[BookmarkResponse])
async def get_bookmarks(
    debate_id: str,
    user_id: str = "default_user",  # TODO: Get from auth middleware
    db: Session = Depends(get_db)
):
    """Get user's bookmarks for this debate"""
    service = VotingService(db)
    return await service.get_user_bookmarks(user_id, debate_id=debate_id)


# ==================== Engagement Metrics ====================

@router.get("/metrics", response_model=Optional[EngagementMetricsResponse])
async def get_engagement_metrics(
    debate_id: str,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """Get engagement metrics for this debate"""
    service = VotingService(db)
    return await service.get_engagement_metrics(debate_id, user_id)


@router.get("/dashboard", response_model=EngagementDashboardResponse)
async def get_engagement_dashboard(
    debate_id: str,
    db: Session = Depends(get_db)
):
    """Get live engagement dashboard data."""
    service = VotingService(db)
    return await service.get_engagement_dashboard(debate_id)


# ==================== Debate Summary ====================

@router.post("/summary", response_model=DebateSummaryResponse)
async def generate_debate_summary(
    debate_id: str,
    db: Session = Depends(get_db)
):
    """
    Generate comprehensive debate summary with winner declaration.
    
    Analyzes all votes, reactions, and engagement to determine:
    - Winning side
    - Most persuasive agent
    - Best arguments
    - Participation statistics
    
    Usually called after debate completion.
    """
    service = VotingService(db)
    return await service.generate_debate_summary(debate_id)


@router.get("/summary", response_model=Optional[DebateSummaryResponse])
async def get_debate_summary(
    debate_id: str,
    db: Session = Depends(get_db)
):
    """Get existing debate summary"""
    service = VotingService(db)
    return await service.get_debate_summary(debate_id)
