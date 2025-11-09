"""
FastAPI routes for tournament-style debates.
Handles automated multi-round competitive debate tournaments.
"""

import logging
from fastapi import APIRouter, HTTPException, Depends, status, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime
from database.db import get_db
from services.tournament_service import TournamentService
from services.debate_service import DebateService
from database.models import DebateModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tournament", tags=["tournament"])


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class TournamentStartRequest(BaseModel):
    """Request to start a tournament"""
    topic: str
    difficulty: str = "normal"
    agent_model: str = "qwen2.5:1.5b"  # Model for debating agents


class TournamentStartResponse(BaseModel):
    """Response after starting tournament"""
    debate_id: str
    topic: str
    difficulty: str
    status: str
    active_agents: List[str]
    current_round: int
    created_at: datetime


class RoundExecutionResponse(BaseModel):
    """Response after executing a round"""
    debate_id: str
    round_number: int
    turns_generated: int
    active_agents: List[str]
    status: str


class ScoringResponse(BaseModel):
    """Response after judge scoring"""
    debate_id: str
    round_number: int
    scores_generated: int
    agent_scores: Dict[str, float]


class EliminationResponse(BaseModel):
    """Response after elimination"""
    debate_id: str
    advancing_agents: List[str]
    eliminated_agents: List[str]
    is_tie: bool
    scores: Dict[str, float]


class Round2TopicResponse(BaseModel):
    """Response after Round 2 topic generation"""
    debate_id: str
    round2_topic: str


class WinnerResponse(BaseModel):
    """Response with winner information"""
    debate_id: str
    winner_id: Optional[str]
    winner_name: Optional[str]
    is_tie: bool
    final_scores: Dict[str, float]


class AnnouncementResponse(BaseModel):
    """Response with curator announcement"""
    announcement_id: str
    announcement_type: str
    content: str
    round_number: Optional[int]


class TournamentStatusResponse(BaseModel):
    """Complete tournament status"""
    debate_id: str
    topic: str
    status: str
    current_round: int
    round1_topic: Optional[str]
    round2_topic: Optional[str]
    active_agents: List[str]
    eliminated_agents: List[str]
    winner_agent_id: Optional[str]
    turn_count: int
    announcements: List[Dict]
    recent_turns: List[Dict]


# ============================================================================
# TOURNAMENT ENDPOINTS
# ============================================================================

@router.post("/start", response_model=TournamentStartResponse, status_code=status.HTTP_201_CREATED)
async def start_tournament(
    request: TournamentStartRequest,
    db: Session = Depends(get_db),
):
    """
    Start a new tournament-style debate.
    Initializes 5 agents for competitive multi-round debate.
    
    Args:
        request: Tournament start parameters (topic, difficulty)
        
    Returns:
        Tournament initialization information
    """
    try:
        import httpx
        from core.config import settings
        
        # Get available models (filtering out embedding models)
        available_models = []
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{settings.OLLAMA_BASE_URL}/api/tags"
                )
                data = response.json()
                for model_info in data.get("models", []):
                    model_name = model_info.get("name", "")
                    # Filter out embedding models - they can't generate text
                    if "embedding" not in model_name.lower():
                        available_models.append(model_name)
                logger.info(f"Detected {len(available_models)} available models (filtered): {available_models}")
        except Exception as e:
            logger.warning(f"Failed to detect models: {e}")
            pass
        
        # Choose best available models for judges and curator
        # Use qwen3:8b for judges (better reasoning), qwen3:4b for curator (small & fast)
        judge_model = "qwen3:8b" if "qwen3:8b" in available_models else (available_models[0] if available_models else "qwen3:8b")
        curator_model = "qwen3:4b" if "qwen3:4b" in available_models else (available_models[0] if available_models else "qwen3:4b")
        
        if not available_models:
            logger.warning("No models detected! Using fallback models (may cause 404 errors)")
        else:
            logger.info(f"Using judge_model={judge_model}, curator_model={curator_model}")
        
        # Create debate
        debate_service = DebateService(db)
        debate = debate_service.create_debate(
            topic=request.topic,
            difficulty=request.difficulty,
            agent_model=request.agent_model,
            judge_model=judge_model,
            curator_model=curator_model,
        )
        
        # Initialize tournament structure
        tournament_service = TournamentService(db)
        debate = tournament_service.initialize_tournament(debate.id)
        
        active_agents = debate.active_agents.split(",") if debate.active_agents else []
        
        logger.info(f"Started tournament {debate.id} with {len(active_agents)} agents using models: agent={request.agent_model}, judge={judge_model}, curator={curator_model}")
        
        return TournamentStartResponse(
            debate_id=debate.id,
            topic=debate.topic,
            difficulty=debate.difficulty,
            status=debate.status,
            active_agents=active_agents,
            current_round=debate.current_round,
            created_at=debate.created_at,
        )
    
    except Exception as e:
        logger.error(f"Error starting tournament: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


class AnnouncementRequest(BaseModel):
    """Request for generating announcement"""
    round_number: Optional[int] = None
    advancing_agents: Optional[List[str]] = None
    winner_id: Optional[str] = None
    is_tie: bool = False


@router.post("/{debate_id}/announcement/{announcement_type}", response_model=AnnouncementResponse)
async def generate_announcement(
    debate_id: str,
    announcement_type: str,
    request: AnnouncementRequest = AnnouncementRequest(),
    db: Session = Depends(get_db),
):
    """
    Generate a curator announcement.
    
    Args:
        debate_id: ID of debate
        announcement_type: Type (opening, round_start, advancing, winner)
        request: Announcement parameters
        
    Returns:
        Generated announcement
    """
    try:
        tournament_service = TournamentService(db)
        
        # Build context based on announcement type
        context = {}
        if request.advancing_agents:
            context["advancing_agents"] = request.advancing_agents
        if request.winner_id:
            context["winner_id"] = request.winner_id
        if request.is_tie:
            context["is_tie"] = request.is_tie
        
        announcement = await tournament_service.generate_curator_announcement(
            debate_id=debate_id,
            announcement_type=announcement_type,
            round_number=request.round_number,
            context=context if context else None,
        )
        
        return AnnouncementResponse(
            announcement_id=announcement.id,
            announcement_type=announcement.announcement_type,
            content=announcement.content,
            round_number=announcement.round_number,
        )
    
    except Exception as e:
        logger.error(f"Error generating announcement: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/execute-round/{round_number}", response_model=RoundExecutionResponse)
async def execute_round(
    debate_id: str,
    round_number: int,
    db: Session = Depends(get_db),
):
    """
    Execute a complete round with automated turn generation.
    All active agents respond automatically with delays.
    
    Args:
        debate_id: ID of debate
        round_number: Round number (1 or 2)
        
    Returns:
        Round execution results
    """
    try:
        tournament_service = TournamentService(db)
        
        # Execute round (fully automated)
        turns = await tournament_service.execute_round(
            debate_id=debate_id,
            round_number=round_number,
        )
        
        # Get updated debate state
        debate = db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        active_agents = debate.active_agents.split(",") if debate.active_agents else []
        
        logger.info(f"Executed Round {round_number} for debate {debate_id}: {len(turns)} turns")
        
        return RoundExecutionResponse(
            debate_id=debate_id,
            round_number=round_number,
            turns_generated=len(turns),
            active_agents=active_agents,
            status=debate.status,
        )
    
    except Exception as e:
        logger.error(f"Error executing round: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/score-round/{round_number}", response_model=ScoringResponse)
async def score_round(
    debate_id: str,
    round_number: int,
    db: Session = Depends(get_db),
):
    """
    Have judges score all agents for a round.
    Each of 3 judges scores each agent independently.
    
    Args:
        debate_id: ID of debate
        round_number: Round number to score
        
    Returns:
        Scoring results with aggregated scores
    """
    try:
        tournament_service = TournamentService(db)
        
        # Execute scoring
        scores = await tournament_service.score_round(
            debate_id=debate_id,
            round_number=round_number,
        )
        
        # Aggregate scores by agent
        from collections import defaultdict
        agent_totals = defaultdict(float)
        for score in scores:
            agent_totals[score.agent_id] += score.total_score
        
        logger.info(f"Scored Round {round_number} for debate {debate_id}: {len(scores)} scores")
        
        return ScoringResponse(
            debate_id=debate_id,
            round_number=round_number,
            scores_generated=len(scores),
            agent_scores=dict(agent_totals),
        )
    
    except Exception as e:
        logger.error(f"Error scoring round: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/eliminate", response_model=EliminationResponse)
async def eliminate_agents(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    Determine advancing agents and eliminate bottom 2.
    Based on Round 1 judge scores.
    
    Args:
        debate_id: ID of debate
        
    Returns:
        Elimination results
    """
    try:
        tournament_service = TournamentService(db)
        
        # Determine who advances
        result = tournament_service.determine_advancing_agents(
            debate_id=debate_id,
            round_number=1,
        )
        
        # Apply elimination if not a tie
        if not result["is_tie"]:
            tournament_service.apply_elimination(
                debate_id=debate_id,
                eliminated_agent_ids=result["eliminated_agents"],
            )
        
        # Get agent names for response
        from agents.agent_definitions import DEBATING_AGENTS
        
        logger.info(f"Elimination complete for debate {debate_id}")
        
        return EliminationResponse(
            debate_id=debate_id,
            advancing_agents=result["advancing_agents"],
            eliminated_agents=result["eliminated_agents"],
            is_tie=result["is_tie"],
            scores=result["scores"],
        )
    
    except Exception as e:
        logger.error(f"Error eliminating agents: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/generate-round2-topic", response_model=Round2TopicResponse)
async def generate_round2_topic(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    Judges discuss and generate new topic for Round 2.
    
    Args:
        debate_id: ID of debate
        
    Returns:
        Generated Round 2 topic
    """
    try:
        tournament_service = TournamentService(db)
        
        # Generate topic
        new_topic = await tournament_service.generate_round2_topic(debate_id=debate_id)
        
        logger.info(f"Generated Round 2 topic for debate {debate_id}: {new_topic}")
        
        return Round2TopicResponse(
            debate_id=debate_id,
            round2_topic=new_topic,
        )
    
    except Exception as e:
        logger.error(f"Error generating Round 2 topic: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/determine-winner", response_model=WinnerResponse)
async def determine_winner(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    Determine final tournament winner based on Round 2 scores.
    
    Args:
        debate_id: ID of debate
        
    Returns:
        Winner information
    """
    try:
        tournament_service = TournamentService(db)
        
        # Determine winner
        result = tournament_service.determine_winner(debate_id=debate_id)
        
        # Get winner name
        from agents.agent_definitions import DEBATING_AGENTS
        winner_name = None
        if result["winner_id"] and result["winner_id"] in DEBATING_AGENTS:
            winner_name = DEBATING_AGENTS[result["winner_id"]].name
        
        logger.info(f"Winner determined for debate {debate_id}: {result['winner_id']}")
        
        return WinnerResponse(
            debate_id=debate_id,
            winner_id=result["winner_id"],
            winner_name=winner_name,
            is_tie=result["is_tie"],
            final_scores=result["final_scores"],
        )
    
    except Exception as e:
        logger.error(f"Error determining winner: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/{debate_id}/status", response_model=TournamentStatusResponse)
async def get_tournament_status(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    Get complete tournament status including all data.
    
    Args:
        debate_id: ID of debate
        
    Returns:
        Complete tournament state
    """
    try:
        from database.models import TurnModel, AnnouncementModel
        
        debate = db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Debate not found: {debate_id}",
            )
        
        # Get all turns (no limit for full tournament view)
        recent_turns = db.query(TurnModel).filter(
            TurnModel.debate_id == debate_id
        ).order_by(TurnModel.turn_number.asc()).all()
        
        turns_data = [
            {
                "id": t.id,
                "agent_id": t.agent_id,
                "agent_name": t.agent_name,
                "agent_avatar": t.agent_avatar,
                "response": t.response,
                "turn_number": t.turn_number,
                "round_number": t.round_number,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in recent_turns
        ]
        
        # Get all announcements
        announcements = db.query(AnnouncementModel).filter(
            AnnouncementModel.debate_id == debate_id
        ).order_by(AnnouncementModel.created_at).all()
        
        announcements_data = [
            {
                "id": a.id,
                "type": a.announcement_type,
                "content": a.content,
                "round_number": a.round_number,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in announcements
        ]
        
        active_agents = debate.active_agents.split(",") if debate.active_agents else []
        eliminated_agents = debate.eliminated_agents.split(",") if debate.eliminated_agents else []
        
        return TournamentStatusResponse(
            debate_id=debate.id,
            topic=debate.topic,
            status=debate.status,
            current_round=debate.current_round,
            round1_topic=debate.round1_topic,
            round2_topic=debate.round2_topic,
            active_agents=active_agents,
            eliminated_agents=eliminated_agents,
            winner_agent_id=debate.winner_agent_id,
            turn_count=len(debate.turns),
            announcements=announcements_data,
            recent_turns=turns_data,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting tournament status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/{debate_id}/scores/{round_number}")
async def get_round_scores(
    debate_id: str,
    round_number: int,
    db: Session = Depends(get_db),
):
    """
    Get judge scores for a specific round.
    
    Args:
        debate_id: ID of debate
        round_number: Round number (1 or 2)
        
    Returns:
        Judge scores organized by agent and judge
    """
    try:
        from database.models import ScoreModel
        
        # Get all scores for this round
        scores = db.query(ScoreModel).filter(
            ScoreModel.debate_id == debate_id,
            ScoreModel.round_number == round_number
        ).all()
        
        if not scores:
            return {
                "debate_id": debate_id,
                "round_number": round_number,
                "scores": [],
                "by_agent": {},
                "by_judge": {},
                "final_totals": {}
            }
        
        # Organize by agent and judge
        by_agent = {}
        by_judge = {}
        final_totals = {}
        
        for score in scores:
            # By agent
            if score.agent_id not in by_agent:
                by_agent[score.agent_id] = []
            by_agent[score.agent_id].append({
                "judge_id": score.judge_id,
                "logic_score": score.logic_score,
                "persuasiveness_score": score.persuasiveness_score,
                "evidence_score": score.evidence_score,
                "refutation_score": score.refutation_score,
                "total_score": score.total_score,
            })
            
            # By judge
            if score.judge_id not in by_judge:
                by_judge[score.judge_id] = []
            by_judge[score.judge_id].append({
                "agent_id": score.agent_id,
                "logic_score": score.logic_score,
                "persuasiveness_score": score.persuasiveness_score,
                "evidence_score": score.evidence_score,
                "refutation_score": score.refutation_score,
                "total_score": score.total_score,
            })
            
            # Final totals
            if score.agent_id not in final_totals:
                final_totals[score.agent_id] = 0
            final_totals[score.agent_id] += score.total_score
        
        # Convert to list format
        scores_list = [{
            "agent_id": s.agent_id,
            "judge_id": s.judge_id,
            "logic_score": s.logic_score,
            "persuasiveness_score": s.persuasiveness_score,
            "evidence_score": s.evidence_score,
            "refutation_score": s.refutation_score,
            "total_score": s.total_score,
        } for s in scores]
        
        return {
            "debate_id": debate_id,
            "round_number": round_number,
            "scores": scores_list,
            "by_agent": by_agent,
            "by_judge": by_judge,
            "final_totals": final_totals
        }
    
    except Exception as e:
        logger.error(f"Error getting round scores: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.post("/{debate_id}/complete")
async def complete_tournament(
    debate_id: str,
    db: Session = Depends(get_db),
):
    """
    Mark tournament as completed.
    
    Args:
        debate_id: ID of debate
        
    Returns:
        Success message
    """
    try:
        debate_service = DebateService(db)
        debate = debate_service.complete_debate(debate_id)
        
        return {
            "message": "Tournament completed",
            "debate_id": debate.id,
            "winner": debate.winner_agent_id,
        }
    
    except Exception as e:
        logger.error(f"Error completing tournament: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ============================================================================
# ORCHESTRATION ENDPOINT - Run Complete Tournament
# ============================================================================

@router.post("/{debate_id}/run-complete", status_code=status.HTTP_202_ACCEPTED)
async def run_complete_tournament(
    debate_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Run the complete tournament flow in background.
    Executes both rounds, scoring, elimination, and winner determination.
    
    NOTE: This is a long-running operation. Check /status endpoint for progress.
    
    Args:
        debate_id: ID of initialized tournament
        
    Returns:
        Acceptance message
    """
    try:
        # Verify debate exists
        debate = db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Debate not found: {debate_id}",
            )
        
        # Schedule background task
        background_tasks.add_task(_run_tournament_background, debate_id)
        
        return {
            "message": "Tournament execution started",
            "debate_id": debate_id,
            "status": "processing",
            "check_status_at": f"/api/tournament/{debate_id}/status",
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting tournament execution: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


async def _run_tournament_background(debate_id: str):
    """
    Background task to run complete tournament.
    """
    from database.db import SessionLocal
    
    db = SessionLocal()
    try:
        tournament_service = TournamentService(db)
        
        logger.info(f"Starting complete tournament execution for {debate_id}")
        
        # 1. Opening announcement
        await tournament_service.generate_curator_announcement(
            debate_id=debate_id,
            announcement_type="opening",
            round_number=1,
        )
        
        # 2. Round 1 start announcement
        await tournament_service.generate_curator_announcement(
            debate_id=debate_id,
            announcement_type="round_start",
            round_number=1,
        )
        
        # 3. Execute Round 1
        await tournament_service.execute_round(debate_id=debate_id, round_number=1)
        
        # 4. Score Round 1
        await tournament_service.score_round(debate_id=debate_id, round_number=1)
        
        # 5. Determine advancing agents
        result = tournament_service.determine_advancing_agents(debate_id=debate_id, round_number=1)
        
        if result["is_tie"]:
            logger.warning(f"Tie detected in Round 1 for debate {debate_id}")
            # Resolve tiebreaker for Round 1
            tiebreaker_result = await tournament_service.resolve_tiebreaker(
                debate_id=debate_id,
                tied_agent_ids=result["tied_agents"],
            )
            
            # Use tiebreaker winner to determine who advances
            # The tiebreaker_result["winner_id"] is the top scorer from tiebreaker
            # But we need to pick the TOP agents (minus 2 to eliminate)
            # So use the tiebreaker result properly to reorder agents
            tiebreaker_winner = tiebreaker_result["winner_id"]
            
            # Reorder advancing_agents: put tiebreaker winner first, then others
            other_advancing = [a for a in result["advancing_agents"] if a != tiebreaker_winner]
            
            # Keep all original advancing agents (tiebreaker just resolves order)
            # But if multiple tied at same score, tiebreaker winner goes first
            advancing_agents = [tiebreaker_winner] + other_advancing
            
            result = {
                "advancing_agents": advancing_agents,
                "eliminated_agents": result["eliminated_agents"],
                "is_tie": False,
            }
        
        # 6. Apply elimination
        tournament_service.apply_elimination(
            debate_id=debate_id,
            eliminated_agent_ids=result["eliminated_agents"],
        )
        
        # 7. Announce advancing agents
        await tournament_service.generate_curator_announcement(
            debate_id=debate_id,
            announcement_type="advancing",
            round_number=1,
            context={"advancing_agents": result["advancing_agents"]},
        )
        
        # 8. Generate Round 2 topic
        await tournament_service.generate_round2_topic(debate_id=debate_id)
        
        # 9. Round 2 start announcement
        await tournament_service.generate_curator_announcement(
            debate_id=debate_id,
            announcement_type="round_start",
            round_number=2,
        )
        
        # 10. Execute Round 2
        debate = db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        debate.current_round = 2
        db.commit()
        
        await tournament_service.execute_round(debate_id=debate_id, round_number=2)
        
        # 11. Score Round 2
        await tournament_service.score_round(debate_id=debate_id, round_number=2)
        
        # 12. Determine winner
        winner_result = tournament_service.determine_winner(debate_id=debate_id)
        
        # If tie in Round 2, resolve with tiebreaker
        if winner_result["is_tie"]:
            logger.warning(f"Tie detected in Round 2 (Final) for debate {debate_id}")
            
            # Find all tied agents (those with the top score)
            final_scores = winner_result["final_scores"]
            max_score = max(final_scores.values())
            tied_agents = [agent_id for agent_id, score in final_scores.items() if score == max_score]
            
            logger.info(f"Tied agents for tiebreaker: {tied_agents}")
            
            # Resolve tiebreaker
            tiebreaker_result = await tournament_service.resolve_tiebreaker(
                debate_id=debate_id,
                tied_agent_ids=tied_agents,
            )
            winner_result["winner_id"] = tiebreaker_result["winner_id"]
            winner_result["is_tie"] = False
        
        # 13. Winner announcement
        await tournament_service.generate_curator_announcement(
            debate_id=debate_id,
            announcement_type="winner",
            round_number=2,
            context={
                "winner_id": winner_result["winner_id"],
                "is_tie": winner_result["is_tie"],
            },
        )
        
        # 14. Complete debate
        debate_service = DebateService(db)
        debate_service.complete_debate(debate_id)
        
        logger.info(f"Completed tournament execution for {debate_id}")
        
    except Exception as e:
        logger.error(f"Error in tournament background execution: {e}", exc_info=True)
    finally:
        db.close()


# ============================================================================
# UTILITY ENDPOINTS
# ============================================================================

@router.get("/models/available")
async def get_available_models():
    """
    Get list of available Ollama models in the system.
    Used to dynamically populate model selection dropdown.
    """
    try:
        import httpx
        from core.config import settings
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{settings.OLLAMA_BASE_URL}/api/tags"
            )
            data = response.json()
            
            models = []
            for model_info in data.get("models", []):
                model_name = model_info.get("name", "")
                # Skip embedding models - they're for embeddings, not conversation
                if "embedding" not in model_name.lower():
                    models.append(model_name)
            
            logger.info(f"Available models: {models}")
            return {
                "models": sorted(models),
                "count": len(models),
                "timestamp": datetime.now().isoformat()
            }
    
    except Exception as e:
        logger.error(f"Error fetching available models: {e}")
        return {
            "models": [],
            "count": 0,
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }
