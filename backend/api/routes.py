"""FastAPI routes for debate management and voting."""

import logging
from fastapi import APIRouter, HTTPException, Depends, status
from sqlalchemy.orm import Session
from core.models import (
    DebateStartRequest,
    DebateStartResponse,
    DebateSessionResponse,
    VoteRequest,
    VotesResponse,
    DebateHistoryResponse,
)
from database.db import get_db
from services.debate_service import DebateService
from agents.agent_definitions import get_all_agents

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/debates", tags=["debates"])


@router.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "ok",
        "message": "Debate API is running",
    }


@router.get("/agents", tags=["agents"])
async def list_agents():
    """List available debate agents"""
    agents = get_all_agents()
    return {
        "agents": [
            {
                "id": agent.agent_id,
                "name": agent.name,
                "description": agent.description,
                "avatar": agent.avatar,
                "traits": agent.personality_traits,
            }
            for agent in agents
        ]
    }


# ============================================================================
# DEBATE MANAGEMENT
# ============================================================================

@router.post("/start", response_model=DebateStartResponse, status_code=status.HTTP_201_CREATED)
async def start_debate(
    request: DebateStartRequest,
    db: Session = Depends(get_db),
):
    """
    Start a new debate session.
    
    Args:
        request: Debate start parameters (topic, difficulty)
        
    Returns:
        New debate session information
    """
    try:
        service = DebateService(db)
        debate = service.create_debate(
            topic=request.topic,
            difficulty=request.difficulty,
        )
        
        return DebateStartResponse(
            id=debate.id,
            topic=debate.topic,
            difficulty=debate.difficulty,
            status=debate.status,
            created_at=debate.created_at,
        )
    
    except Exception as e:
        logger.error(f"Error starting debate: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/{debate_id}", response_model=DebateSessionResponse)
async def get_debate(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """Get current debate state"""
    try:
        service = DebateService(db)
        debate = service.get_debate(debate_id)
        
        if not debate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Debate not found: {debate_id}",
            )
        
        return service.to_response(debate)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting debate: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/", response_model=dict)
async def list_debates(
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Get list of all debates"""
    try:
        service = DebateService(db)
        debates = service.get_all_debates(limit=limit, offset=offset)
        
        return {
            "debates": [service.to_response(d) for d in debates],
            "total": len(debates),
        }
    
    except Exception as e:
        logger.error(f"Error listing debates: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/end", response_model=dict)
async def complete_debate(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    End a debate and mark as completed.
    Returns winner information.
    """
    try:
        service = DebateService(db)
        debate = service.complete_debate(debate_id)
        
        # Calculate winner
        winner_info = service.calculate_winner(debate_id)
        
        # Return debate + winner info
        response = service.to_response(debate)
        response_dict = response.model_dump()
        response_dict["winner"] = winner_info
        
        return response_dict
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error completing debate: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================================================
# DEBATE TURNS (Argument Generation)
# ============================================================================

@router.post("/{debate_id}/turn", response_model=dict, status_code=status.HTTP_201_CREATED)
async def generate_turn(
    debate_id: str,
    agent_id: str = "pragmatist",
    db: Session = Depends(get_db),
):
    """
    Generate a turn (argument) from specified agent.
    
    Args:
        debate_id: ID of debate
        agent_id: Agent to generate turn from (pragmatist, skeptic)
        
    Returns:
        Generated turn information
    """
    try:
        service = DebateService(db)
        
        # Check debate exists
        debate = service.get_debate(debate_id)
        if not debate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Debate not found: {debate_id}",
            )
        
        # Get last turn number
        last_turn = service.get_last_turn_number(debate_id)
        turn_number = last_turn + 1
        
        # Generate turn
        turn = await service.generate_turn(debate_id, agent_id, turn_number)
        
        return turn.to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating turn: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/{debate_id}/turns", response_model=dict)
async def get_debate_turns(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """Get all turns from a debate"""
    try:
        service = DebateService(db)
        
        debate = service.get_debate(debate_id)
        if not debate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Debate not found: {debate_id}",
            )
        
        turns = service.get_debate_turns(debate_id)
        
        return {
            "debate_id": debate_id,
            "turns": [turn.to_dict() for turn in turns],
            "count": len(turns),
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting turns: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================================================
# VOTING
# ============================================================================

@router.post("/{debate_id}/vote", response_model=VotesResponse, status_code=status.HTTP_201_CREATED)
async def vote_on_turn(
    debate_id: str,
    request: VoteRequest,
    db: Session = Depends(get_db),
):
    """
    Vote on a turn (argument).
    
    Args:
        debate_id: ID of debate
        request: Vote information
        
    Returns:
        Vote confirmation
    """
    try:
        service = DebateService(db)
        
        # Check debate exists
        debate = service.get_debate(debate_id)
        if not debate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Debate not found: {debate_id}",
            )
        
        # Record vote
        vote = service.vote_on_turn(
            debate_id=debate_id,
            turn_id=request.turn_id,
            agent_id=request.agent_id,
            vote_type=request.vote_type,
            user_id=request.user_id,
        )
        
        return VotesResponse(
            id=vote.id,
            debate_id=vote.debate_id,
            turn_id=vote.turn_id,
            vote_type=vote.vote_type,
            created_at=vote.created_at,
        )
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error recording vote: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/{debate_id}/turn/{turn_id}/votes", response_model=dict)
async def get_turn_votes(
    debate_id: str,
    turn_id: str,
    db: Session = Depends(get_db),
):
    """Get vote summary for a specific turn"""
    try:
        service = DebateService(db)
        
        votes = service.get_turn_votes(turn_id)
        
        return {
            "turn_id": turn_id,
            "votes": votes,
        }
    
    except Exception as e:
        logger.error(f"Error getting turn votes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/{debate_id}/agent/{agent_id}/votes", response_model=dict)
async def get_agent_votes(
    debate_id: str,
    agent_id: str,
    db: Session = Depends(get_db),
):
    """Get vote summary for an agent in a debate"""
    try:
        service = DebateService(db)
        
        votes = service.get_agent_votes(debate_id, agent_id)
        
        return {
            "debate_id": debate_id,
            "agent_id": agent_id,
            "votes": votes,
        }
    
    except Exception as e:
        logger.error(f"Error getting agent votes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================================================
# DEBATE HISTORY & ARCHIVING
# ============================================================================

@router.get("/{debate_id}/replay", response_model=dict)
async def replay_debate(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    Get complete debate replay data.
    Returns stored archive if available, otherwise live debate data.
    """
    try:
        service = DebateService(db)
        
        replay_data = service.replay_debate(debate_id)
        
        return replay_data
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error getting replay: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/archive/list", response_model=dict)
async def list_archives(
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Get list of archived debates"""
    try:
        service = DebateService(db)
        
        archives = service.get_all_archives(limit=limit, offset=offset)
        
        return {
            "archives": [
                {
                    "id": archive.id,
                    "debate_id": archive.original_debate_id,
                    "archived_at": archive.archived_at,
                }
                for archive in archives
            ],
            "count": len(archives),
        }
    
    except Exception as e:
        logger.error(f"Error listing archives: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/archive/{debate_id}", response_model=dict)
async def get_archive(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """Get specific archived debate"""
    try:
        service = DebateService(db)
        
        archive = service.get_debate_archive(debate_id)
        if not archive:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Archive not found: {debate_id}",
            )
        
        import json
        return json.loads(archive.debate_json)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting archive: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
