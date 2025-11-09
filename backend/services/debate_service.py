"""
Debate service for managing debate logic and orchestration.
Handles debate creation, turn execution, voting, and storage.
"""

import logging
import json
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy.orm import Session
from database.models import DebateModel, TurnModel, VoteModel, DebateArchiveModel
from core.models import DebateStatus, VoteType, DebateSessionResponse, DifficultyLevel
from core.config import settings
from agents.agent_definitions import get_agent, AGENTS, get_difficulty_settings
from services.ollama_service import stream_response
import asyncio
import time

logger = logging.getLogger(__name__)


class DebateService:
    """
    Service for managing debates.
    Handles creation, orchestration, and persistence.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    # ========================================================================
    # DEBATE CREATION AND MANAGEMENT
    # ========================================================================
    
    def create_debate(
        self, 
        topic: str, 
        difficulty: str = "normal",
        agent_model: str = "qwen2.5:1.5b",
        judge_model: str = "qwen2.5:3b",
        curator_model: str = "qwen2.5:3b"
    ) -> DebateModel:
        """
        Create a new debate session.
        
        Args:
            topic: Debate topic
            difficulty: Difficulty level (easy, normal, hard)
            agent_model: Ollama model for debating agents
            judge_model: Ollama model for judges
            curator_model: Ollama model for curator
            
        Returns:
            Created DebateModel instance
        """
        # Validate difficulty
        if difficulty not in ["easy", "normal", "hard"]:
            difficulty = "normal"
        
        debate = DebateModel(
            topic=topic,
            difficulty=difficulty,
            status=DebateStatus.ACTIVE.value,
            agent_model=agent_model,
            judge_model=judge_model,
            curator_model=curator_model,
        )
        
        self.db.add(debate)
        self.db.commit()
        
        logger.info(f"Created debate: {debate.id} - Topic: {topic}, Agent Model: {agent_model}")
        return debate
    
    def get_debate(self, debate_id: str) -> Optional[DebateModel]:
        """Get debate by ID"""
        return self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
    
    def get_all_debates(self, limit: int = 100, offset: int = 0) -> List[DebateModel]:
        """Get all debates with pagination"""
        return self.db.query(DebateModel).order_by(
            DebateModel.created_at.desc()
        ).offset(offset).limit(limit).all()
    
    def complete_debate(self, debate_id: str) -> DebateModel:
        """
        Mark debate as completed and archive if enabled.
        
        Args:
            debate_id: ID of debate to complete
            
        Returns:
            Updated DebateModel
        """
        debate = self.get_debate(debate_id)
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        debate.status = DebateStatus.COMPLETED.value
        debate.completed_at = datetime.now(timezone.utc)
        
        # Archive if enabled
        if settings.DEBATES_ARCHIVE_ENABLED:
            self._archive_debate(debate)
        
        self.db.commit()
        logger.info(f"Completed debate: {debate_id}")
        
        return debate
    
    # ========================================================================
    # TURN MANAGEMENT
    # ========================================================================
    
    async def generate_turn(
        self,
        debate_id: str,
        agent_id: str,
        turn_number: int,
    ) -> TurnModel:
        """
        Generate a turn (agent response) in the debate.
        
        Args:
            debate_id: ID of debate
            agent_id: ID of agent (pragmatist, skeptic)
            turn_number: Turn number in sequence
            
        Returns:
            Created TurnModel
        """
        debate = self.get_debate(debate_id)
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        agent = get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent not found: {agent_id}")
        
        # Get difficulty settings
        settings_dict = get_difficulty_settings(debate.difficulty)
        
        # Build context from previous turns
        context = self._build_debate_context(debate)
        
        # Build prompt
        prompt = self._build_prompt(debate.topic, context, agent_id, turn_number)
        system = agent.get_system_message(debate.topic)
        
        # Generate response
        logger.debug(f"Generating turn {turn_number} for agent {agent_id}")
        
        start_time = time.time()
        response_text = ""
        
        async for chunk in stream_response(
            prompt=prompt,
            system=system,
            model=settings_dict.get("model"),
            temperature=settings_dict.get("temperature", 0.8),
            top_p=settings_dict.get("top_p", 0.95),
        ):
            response_text += chunk
        
        generation_time_ms = int((time.time() - start_time) * 1000)
        
        # No character limit - use full AI response
        logger.info(f"Response length: {len(response_text)} characters")
        
        # Create turn record
        turn = TurnModel(
            debate_id=debate_id,
            agent_id=agent_id,
            agent_name=agent.name,
            agent_avatar=agent.avatar,
            response=response_text.strip(),
            turn_number=turn_number,
            generation_time_ms=generation_time_ms,
        )
        
        self.db.add(turn)
        self.db.commit()
        
        logger.info(f"Generated turn {turn_number} ({generation_time_ms}ms)")
        return turn
    
    def get_debate_turns(self, debate_id: str) -> List[TurnModel]:
        """Get all turns for a debate"""
        return self.db.query(TurnModel).filter(
            TurnModel.debate_id == debate_id
        ).order_by(TurnModel.turn_number).all()
    
    def get_last_turn_number(self, debate_id: str) -> int:
        """Get the last turn number in a debate"""
        last_turn = self.db.query(TurnModel).filter(
            TurnModel.debate_id == debate_id
        ).order_by(TurnModel.turn_number.desc()).first()
        
        return last_turn.turn_number if last_turn else 0
    
    # ========================================================================
    # VOTING
    # ========================================================================
    
    def vote_on_turn(
        self,
        debate_id: str,
        turn_id: str,
        agent_id: str,
        vote_type: str,
        user_id: Optional[str] = None,
    ) -> VoteModel:
        """
        Record a vote on a turn.
        
        Args:
            debate_id: ID of debate
            turn_id: ID of turn being voted on
            agent_id: ID of agent who made the turn
            vote_type: Type of vote (agree, disagree, highlight)
            user_id: Optional user ID for tracking
            
        Returns:
            Created VoteModel
        """
        # Validate vote type
        if vote_type not in [v.value for v in VoteType]:
            raise ValueError(f"Invalid vote type: {vote_type}")
        
        vote = VoteModel(
            debate_id=debate_id,
            turn_id=turn_id,
            agent_id=agent_id,
            vote_type=vote_type,
            user_id=user_id,
        )
        
        self.db.add(vote)
        self.db.commit()
        
        logger.info(f"Recorded vote: {vote_type} on turn {turn_id}")
        return vote
    
    def get_turn_votes(self, turn_id: str) -> dict:
        """
        Get vote summary for a turn.
        
        Returns:
            Dictionary with vote counts by type
        """
        votes = self.db.query(VoteModel).filter(VoteModel.turn_id == turn_id).all()
        
        summary = {
            "agree": 0,
            "disagree": 0,
            "highlight": 0,
            "total": len(votes),
        }
        
        for vote in votes:
            if vote.vote_type in summary:
                summary[vote.vote_type] += 1
        
        return summary
    
    def get_agent_votes(self, debate_id: str, agent_id: str) -> dict:
        """
        Get vote summary for an agent in a debate.
        
        Returns:
            Dictionary with vote counts by type
        """
        votes = self.db.query(VoteModel).filter(
            VoteModel.debate_id == debate_id,
            VoteModel.agent_id == agent_id,
        ).all()
        
        summary = {
            "agree": 0,
            "disagree": 0,
            "highlight": 0,
            "total": len(votes),
        }
        
        for vote in votes:
            if vote.vote_type in summary:
                summary[vote.vote_type] += 1
        
        return summary
    
    # ========================================================================
    # ARCHIVING (Permanent Storage - New Feature)
    # ========================================================================
    
    def _archive_debate(self, debate: DebateModel) -> DebateArchiveModel:
        """
        Archive completed debate for permanent storage.
        
        Args:
            debate: Completed debate to archive
            
        Returns:
            Created DebateArchiveModel
        """
        # Build complete debate JSON
        turns = self.get_debate_turns(debate.id)
        turns_data = []
        for turn in turns:
            td = turn.to_dict()
            # ensure datetimes are serializable
            td["created_at"] = td["created_at"].isoformat() if td.get("created_at") else None
            turns_data.append(td)

        debate_data = {
            "id": debate.id,
            "topic": debate.topic,
            "difficulty": debate.difficulty,
            "created_at": debate.created_at.isoformat() if debate.created_at else None,
            "completed_at": debate.completed_at.isoformat() if debate.completed_at else None,
            "status": debate.status,
            "turns": turns_data,
            "turn_count": len(turns),
        }
        
        archive = DebateArchiveModel(
            original_debate_id=debate.id,
            debate_json=json.dumps(debate_data, indent=2),
        )
        
        self.db.add(archive)
        self.db.commit()
        
        logger.info(f"Archived debate: {debate.id}")
        return archive
    
    def get_debate_archive(self, debate_id: str) -> Optional[DebateArchiveModel]:
        """Get archived debate"""
        return self.db.query(DebateArchiveModel).filter(
            DebateArchiveModel.original_debate_id == debate_id
        ).first()
    
    def get_all_archives(self, limit: int = 100, offset: int = 0) -> List[DebateArchiveModel]:
        """Get all archived debates with pagination"""
        return self.db.query(DebateArchiveModel).order_by(
            DebateArchiveModel.archived_at.desc()
        ).offset(offset).limit(limit).all()
    
    def replay_debate(self, debate_id: str) -> dict:
        """
        Get full debate replay data for viewing.
        
        Args:
            debate_id: ID of debate to replay
            
        Returns:
            Complete debate data for replay
        """
        # First try to get from archive (preferred for completed debates)
        archive = self.get_debate_archive(debate_id)
        if archive:
            return json.loads(archive.debate_json)
        
        # Otherwise get live debate data
        debate = self.get_debate(debate_id)
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        turns = self.get_debate_turns(debate_id)
        turns_data = [turn.to_dict() for turn in turns]
        
        return {
            "id": debate.id,
            "topic": debate.topic,
            "difficulty": debate.difficulty,
            "created_at": debate.created_at.isoformat(),
            "completed_at": debate.completed_at.isoformat() if debate.completed_at else None,
            "status": debate.status,
            "turns": turns_data,
            "turn_count": len(turns),
        }
    
    # ========================================================================
    # HELPERS
    # ========================================================================
    
    def _build_debate_context(self, debate: DebateModel) -> str:
        """Build context from previous turns"""
        turns = self.get_debate_turns(debate.id)
        
        if not turns:
            return ""
        
        context_lines = ["Previous arguments in this debate:"]
        for turn in turns[-5:]:  # Last 5 turns for context
            context_lines.append(f"\n{turn.agent_name}: {turn.response}")
        
        return "\n".join(context_lines)
    
    def _build_prompt(
        self,
        topic: str,
        context: str,
        agent_id: str,
        turn_number: int,
    ) -> str:
        """Build prompt for debate turn"""
        agent = get_agent(agent_id)
        
        prompt = f"Debate topic: {topic}\n\n"
        
        if context:
            prompt += f"{context}\n\n"
        
        prompt += f"As the {agent.name}, provide your argument for turn {turn_number}. "
        prompt += "Keep your response focused and direct."
        
        return prompt
    
    def to_response(self, debate: DebateModel) -> DebateSessionResponse:
        """Convert debate model to response format"""
        turns = self.get_debate_turns(debate.id)
        turns_data = []
        for turn in turns:
            td = {
                "id": turn.id,  # ✅ Add turn ID for voting
                "agent_id": turn.agent_id,
                "agent_name": turn.agent_name,
                "avatar": turn.agent_avatar,
                "response": turn.response,
                "timestamp": turn.created_at,
                "turn_number": turn.turn_number,
                "votes": self.get_turn_votes(turn.id),
            }
            turns_data.append(td)

        # Use updated_at if available, otherwise fallback to created_at
        updated_at = debate.updated_at if getattr(debate, 'updated_at', None) else debate.created_at

        return DebateSessionResponse(
            id=debate.id,
            topic=debate.topic,
            difficulty=debate.difficulty,
            status=debate.status,
            created_at=debate.created_at,
            updated_at=updated_at,
            turns=turns_data,
            turn_count=len(turns),
        )
    
    def calculate_winner(self, debate_id: str) -> dict:
        """
        Calculate debate winner based on votes.
        
        Returns:
            Dictionary with winner info and vote totals
        """
        turns = self.get_debate_turns(debate_id)
        
        agent_scores = {}
        
        for turn in turns:
            votes = self.get_turn_votes(turn.id)
            agent_id = turn.agent_id
            
            if agent_id not in agent_scores:
                agent_scores[agent_id] = {"agree": 0, "disagree": 0, "highlight": 0}
            
            agent_scores[agent_id]["agree"] += votes.get("agree", 0)
            agent_scores[agent_id]["disagree"] += votes.get("disagree", 0)
            agent_scores[agent_id]["highlight"] += votes.get("highlight", 0)
        
        # Calculate score: agree = +2, highlight = +1, disagree = -1
        agent_final_scores = {}
        for agent_id, votes in agent_scores.items():
            score = (votes["agree"] * 2) + (votes["highlight"] * 1) - (votes["disagree"] * 1)
            agent_final_scores[agent_id] = {
                "score": score,
                "agree": votes["agree"],
                "disagree": votes["disagree"],
                "highlight": votes["highlight"],
            }
        
        if not agent_final_scores:
            return {
                "winner": None,
                "scores": {},
                "message": "No votes cast"
            }
        
        # Find winner
        winner = max(agent_final_scores.items(), key=lambda x: x[1]["score"])[0]
        max_score = agent_final_scores[winner]["score"]
        
        # Check for tie
        tied_agents = [agent for agent, data in agent_final_scores.items() 
                      if data["score"] == max_score]
        
        return {
            "winner": winner if len(tied_agents) == 1 else None,
            "is_tie": len(tied_agents) > 1,
            "tied_agents": tied_agents if len(tied_agents) > 1 else None,
            "scores": agent_final_scores,
            "message": f"Winner: {winner.title()}" if len(tied_agents) == 1 else f"Tie between {', '.join([a.title() for a in tied_agents])}"
        }

