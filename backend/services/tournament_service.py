"""
Tournament service for managing multi-round competitive debates.
Handles automated debate flow, judge scoring, elimination, and winner determination.
"""

import logging
import asyncio
import re
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from database.models import DebateModel, TurnModel, ScoreModel, AnnouncementModel
from agents.agent_definitions import (
    get_debating_agents, get_judges, get_curator, get_agent_system_prompt,
    get_difficulty_settings, DEBATING_AGENTS
)
from services.ollama_service import stream_response
import time

logger = logging.getLogger(__name__)

class TournamentService:
    """
    Service for managing tournament-style debates.
    Orchestrates multi-round competitive debates with automated flow.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    # ========================================================================
    # TOURNAMENT INITIALIZATION
    # ========================================================================
    
    def initialize_tournament(self, debate_id: str) -> DebateModel:
        """
        Initialize tournament structure for a debate.
        Sets up 5 active agents and prepares for Round 1.
        
        Args:
            debate_id: ID of debate to initialize
            
        Returns:
            Updated DebateModel
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        # Get all 5 debating agents
        agents = get_debating_agents()
        active_agent_ids = [agent.agent_id for agent in agents]
        
        # Set tournament state
        debate.current_round = 1
        debate.round1_topic = debate.topic  # User-provided topic for Round 1
        debate.active_agents = ",".join(active_agent_ids)
        debate.eliminated_agents = ""
        
        self.db.commit()
        logger.info(f"Initialized tournament for debate {debate_id} with {len(active_agent_ids)} agents")
        
        return debate
    
    # ========================================================================
    # CURATOR ANNOUNCEMENTS
    # ========================================================================
    
    async def generate_curator_announcement(
        self,
        debate_id: str,
        announcement_type: str,
        round_number: Optional[int] = None,
        context: Optional[Dict] = None,
    ) -> AnnouncementModel:
        """
        Generate dramatic announcement from curator.
        
        Args:
            debate_id: ID of debate
            announcement_type: Type of announcement (opening, round_start, elimination, winner)
            round_number: Round number (1 or 2)
            context: Additional context (e.g., advancing agents, winner info)
            
        Returns:
            Created AnnouncementModel
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        curator = get_curator()
        
        # Build prompt based on announcement type
        if announcement_type == "opening":
            prompt = f"""Generate a dramatic opening announcement for a competitive debate tournament.

Topic: {debate.topic}
Format: 5 agents competing in 2 rounds
Round 1: All 5 agents debate, judges eliminate 2
Round 2: Final 3 agents compete for victory

Make it theatrical, engaging, and build anticipation. Keep it concise (3-4 sentences)."""
        
        elif announcement_type == "round_start":
            if round_number == 1:
                prompt = f"""Announce the start of Round 1 of the debate tournament.

Topic: {debate.round1_topic}
Agents competing: 5 agents
Format: Each agent will present 2 turns

Be dramatic and emphasize the competitive nature. Keep it brief (2-3 sentences)."""
            else:
                prompt = f"""Announce the start of Round 2 (FINAL ROUND) of the debate tournament.

New Topic (from judges): {debate.round2_topic}
Remaining agents: 3 finalists
Format: Each agent will present 2 turns, then a winner is declared

Build suspense and excitement. Keep it concise (2-3 sentences)."""
        
        elif announcement_type == "advancing":
            advancing_agents = context.get("advancing_agents", [])
            agent_names = [DEBATING_AGENTS[aid].name for aid in advancing_agents]
            
            prompt = f"""You are about to announce which 3 agents are advancing to the final round.

Advancing agents: {', '.join(agent_names)}

Generate a suspenseful announcement. Announce ONE agent at a time with dramatic pauses.
Format as: "Advancing to the final round... [pause] ...The Philosopher!"
Keep each announcement brief and impactful."""
        
        elif announcement_type == "winner":
            winner_id = context.get("winner_id")
            winner_name = DEBATING_AGENTS[winner_id].name if winner_id in DEBATING_AGENTS else "Unknown"
            is_tie = context.get("is_tie", False)
            
            if is_tie:
                prompt = f"""Announce that the judges have reached a TIE decision.

Request the audience to cast tiebreaker votes.
Be dramatic but acknowledge the closeness of the competition. Keep it brief (2-3 sentences)."""
            else:
                prompt = f"""Announce the WINNER of the debate tournament with maximum drama and fanfare.

Winner: {winner_name}

Make it theatrical, celebratory, and memorable. Use vivid language. Keep it concise (2-3 sentences)."""
        
        elif announcement_type == "agent_introduction":
            agent_id = context.get("agent_id")
            agent_name = context.get("agent_name", "Agent")
            turn_number = context.get("turn_number", 1)
            agent_description = context.get("agent_description", "")
            
            prompt = f"""Introduce the next debater who is about to speak (Turn {turn_number}).

Agent: {agent_name}
Personality: {agent_description}

Generate a BRIEF introduction (1-2 sentences) that:
- Announces their name
- Hints at their unique perspective
- Builds anticipation for their argument

Example tone: "Now, let's hear from {agent_name}, who brings a {agent_description.lower()} to this debate."

Keep it short and energetic."""
        
        else:
            raise ValueError(f"Unknown announcement type: {announcement_type}")
        
        # Generate announcement using curator's voice
        logger.debug(f"Generating {announcement_type} announcement")
        
        announcement_text = ""
        async for chunk in stream_response(
            prompt=prompt,
            system=curator.system_prompt,
            model=debate.curator_model,  # Use curator model from debate
            temperature=0.9,  # High temperature for creativity
            top_p=0.95,
        ):
            announcement_text += chunk
        
        # Store announcement
        announcement = AnnouncementModel(
            debate_id=debate_id,
            announcement_type=announcement_type,
            round_number=round_number,
            content=announcement_text.strip(),
        )
        
        self.db.add(announcement)
        self.db.commit()
        
        logger.info(f"Generated {announcement_type} announcement for debate {debate_id}")
        return announcement
    
    # ========================================================================
    # AUTOMATED ROUND EXECUTION
    # ========================================================================
    
    async def execute_round(
        self,
        debate_id: str,
        round_number: int,
    ) -> List[TurnModel]:
        """
        Execute a complete round with automated turn generation.
        
        Args:
            debate_id: ID of debate
            round_number: Round number (1 or 2)
            
        Returns:
            List of generated turns
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        # Get active agents for this round
        active_agent_ids = debate.active_agents.split(",") if debate.active_agents else []
        if not active_agent_ids:
            raise ValueError(f"No active agents for round {round_number}")
        
        # Get topic for this round
        topic = debate.round1_topic if round_number == 1 else debate.round2_topic
        
        # Get difficulty settings
        settings = get_difficulty_settings(debate.difficulty)
        turns_per_round = settings.get("turns_per_round", 2)
        response_delay = settings.get("response_delay", 2.5)
        
        logger.info(f"Executing Round {round_number}: {len(active_agent_ids)} agents, {turns_per_round} turns each")
        
        all_turns = []
        
        # Execute each turn for each agent
        for turn_num in range(1, turns_per_round + 1):
            logger.info(f"Round {round_number}, Turn {turn_num}/{turns_per_round}")
            
            # Each agent responds in sequence
            for agent_id in active_agent_ids:
                # Generate curator introduction for this agent BEFORE their response
                agent_config = DEBATING_AGENTS.get(agent_id)
                agent_name = agent_config.name if agent_config else agent_id
                agent_description = agent_config.description if agent_config else ""
                
                await self.generate_curator_announcement(
                    debate_id=debate_id,
                    announcement_type="agent_introduction",
                    round_number=round_number,
                    context={
                        "agent_id": agent_id,
                        "agent_name": agent_name,
                        "agent_description": agent_description,
                        "turn_number": turn_num,
                    },
                )
                
                # Build context from previous turns in this debate
                context = self._build_debate_context(debate_id)
                
                # Generate turn
                turn = await self._generate_agent_turn(
                    debate_id=debate_id,
                    agent_id=agent_id,
                    topic=topic,
                    round_number=round_number,
                    turn_number=turn_num,
                    context=context,
                )
                
                all_turns.append(turn)
                
                # Dramatic delay between agents
                logger.debug(f"Waiting {response_delay}s before next agent...")
                await asyncio.sleep(response_delay)
        
        logger.info(f"Completed Round {round_number}: {len(all_turns)} turns generated")
        return all_turns
    
    async def _generate_agent_turn(
        self,
        debate_id: str,
        agent_id: str,
        topic: str,
        round_number: int,
        turn_number: int,
        context: str,
    ) -> TurnModel:
        """
        Generate a single agent turn.
        
        Args:
            debate_id: ID of debate
            agent_id: Agent making this turn
            topic: Topic for this round
            round_number: Round number (1 or 2)
            turn_number: Turn number within round (1 or 2)
            context: Previous debate context
            
        Returns:
            Created TurnModel
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        agent = DEBATING_AGENTS.get(agent_id)
        if not agent:
            raise ValueError(f"Agent not found: {agent_id}")
        
        # Get system prompt with round/turn context
        system_prompt = get_agent_system_prompt(agent_id, topic, round_number, turn_number)
        
        # Build prompt
        prompt = self._build_turn_prompt(topic, context, agent_id, round_number, turn_number)
        
        # Generate response
        logger.debug(f"Generating turn for {agent.name} (Round {round_number}, Turn {turn_number})")
        
        start_time = time.time()
        response_text = ""
        
        settings = get_difficulty_settings(debate.difficulty)
        
        async for chunk in stream_response(
            prompt=prompt,
            system=system_prompt,
            model=debate.agent_model,  # Use model from debate, not difficulty settings
            temperature=settings.get("temperature", 0.8),
            top_p=settings.get("top_p", 0.95),
        ):
            response_text += chunk
        
        generation_time_ms = int((time.time() - start_time) * 1000)
        
        # Calculate global turn number
        existing_turns = self.db.query(TurnModel).filter(TurnModel.debate_id == debate_id).count()
        global_turn_number = existing_turns + 1
        
        # Create turn record
        turn = TurnModel(
            debate_id=debate_id,
            agent_id=agent_id,
            agent_name=agent.name,
            agent_avatar=agent.avatar,
            response=response_text.strip(),
            turn_number=global_turn_number,
            round_number=debate.current_round,
            generation_time_ms=generation_time_ms,
        )
        
        self.db.add(turn)
        self.db.commit()
        
        logger.info(f"Generated turn for {agent.name}: {len(response_text)} chars in {generation_time_ms}ms")
        return turn
    
    def _build_debate_context(self, debate_id: str, max_turns: int = 10) -> str:
        """
        Build context string from recent debate turns.
        Agents can reference others' arguments indirectly.
        
        Args:
            debate_id: ID of debate
            max_turns: Maximum number of recent turns to include
            
        Returns:
            Formatted context string
        """
        turns = self.db.query(TurnModel).filter(
            TurnModel.debate_id == debate_id
        ).order_by(TurnModel.turn_number.desc()).limit(max_turns).all()
        
        if not turns:
            return "No previous arguments yet. You are first to speak."
        
        context_parts = ["Previous arguments in this debate:\n"]
        for turn in reversed(turns):  # Show chronologically
            context_parts.append(f"\n{turn.agent_name}: {turn.response[:300]}...")
        
        return "\n".join(context_parts)
    
    def _build_turn_prompt(
        self,
        topic: str,
        context: str,
        agent_id: str,
        round_number: int,
        turn_number: int,
    ) -> str:
        """Build prompt for agent turn generation"""
        
        if round_number == 1:
            # Round 1: Opening argument (no word limit)
            return f"""Topic: {topic}

{context}

Present your OPENING ARGUMENT on this topic. Assert your position confidently and establish your framework for analysis. Be competitive and persuasive.

Do not mention other agents by name, but you may reference their general arguments if relevant."""
        
        else:  # round_number == 2
            # Round 2: STRICT 200-word limit with penalties
            return f"""Topic: {topic}

{context}

IMPORTANT: Keep your response to APPROXIMATELY 200 WORDS MAXIMUM.
- Responses significantly over 200 words will be PENALIZED in scoring
- Aim for concise, powerful arguments
- Every word counts - eliminate filler

Present your FINAL ARGUMENT. Build on Round 1, counter weaknesses in others' positions, and make your strongest case. Be strategic and persuasive.

Reference others' points indirectly. Focus quality over quantity - make every word matter.

Target: 180-200 words"""
    
    # ========================================================================
    # JUDGE SCORING
    # ========================================================================
    
    async def score_round(
        self,
        debate_id: str,
        round_number: int,
    ) -> List[ScoreModel]:
        """
        Have judges score all agents for a completed round.
        Each judge scores independently based on their criteria.
        
        Args:
            debate_id: ID of debate
            round_number: Round number to score
            
        Returns:
            List of created ScoreModel instances
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        # Get active agents
        active_agent_ids = debate.active_agents.split(",") if debate.active_agents else []
        
        # Get turns for this round (need to identify round boundaries)
        # For simplicity, score ALL turns up to this point
        turns = self.db.query(TurnModel).filter(
            TurnModel.debate_id == debate_id,
            TurnModel.agent_id.in_(active_agent_ids)
        ).order_by(TurnModel.turn_number).all()
        
        # Build context for each agent
        agent_responses = {}
        for agent_id in active_agent_ids:
            agent_turns = [t for t in turns if t.agent_id == agent_id]
            agent_responses[agent_id] = agent_turns
        
        # Get judges
        judges = get_judges()
        
        all_scores = []
        
        # Each judge scores each agent
        for judge in judges:
            logger.info(f"{judge.name} scoring Round {round_number}")
            
            for agent_id in active_agent_ids:
                agent_turns = agent_responses[agent_id]
                agent_name = DEBATING_AGENTS[agent_id].name if agent_id in DEBATING_AGENTS else agent_id
                
                # Generate score using judge's criteria
                score = await self._generate_judge_score(
                    debate_id=debate_id,
                    judge=judge,
                    agent_id=agent_id,
                    agent_name=agent_name,
                    agent_turns=agent_turns,
                    round_number=round_number,
                )
                
                all_scores.append(score)
        
        logger.info(f"Completed scoring for Round {round_number}: {len(all_scores)} scores generated")
        return all_scores
    
    async def _generate_judge_score(
        self,
        debate_id: str,
        judge,
        agent_id: str,
        agent_name: str,
        agent_turns: List[TurnModel],
        round_number: int,
    ) -> ScoreModel:
        """
        Generate score from a single judge for a single agent.
        
        Returns:
            Created ScoreModel
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        
        # Compile agent's arguments
        arguments = "\n\n".join([f"Turn {t.turn_number}: {t.response}" for t in agent_turns])
        
        # Calculate word count for Round 2 penalty
        word_count = len(arguments.split())
        word_penalty = 0
        if round_number == 2 and word_count > 220:
            # Penalty: 1 point per 20 words over limit (max 5 point penalty)
            excess_words = word_count - 220
            word_penalty = min(5, (excess_words // 20) + 1)
        
        # Build scoring prompt based on judge
        if judge.agent_id == "judge_1":
            # Logic specialist - STRICTER criteria
            round2_note = f"\n\n⚠️ ROUND 2 WORD PENALTY: Response is {word_count} words. Deduct {word_penalty} points if over 220 words." if round_number == 2 else ""
            prompt = f"""As Judge Aria, critically evaluate {agent_name}'s LOGIC and reasoning.

Arguments:
{arguments}{round2_note}

Be CRITICAL and STRICT. Deduct points heavily for:
- Logical fallacies or contradictions
- Weak or unsupported claims
- Vague reasoning
- Circular arguments

Rate on LOGIC (0-25):
- Logical coherence (0-10): Is reasoning sound? Are there contradictions?
- Quality of reasoning (0-8): How deep and thorough is the logic?
- Absence of fallacies (0-7): Are all arguments valid? Any logical errors?

STRICT SCORING: Most arguments score 15-20. Only excellent logic scores 22+.

Respond with:
logic_score: <0-25>
explanation: <one sentence on main weakness>"""
        
        elif judge.agent_id == "judge_2":
            # Persuasiveness specialist - STRICTER criteria
            round2_note = f"\n\n⚠️ ROUND 2 WORD PENALTY: Response is {word_count} words. Deduct {word_penalty} points if over 220 words." if round_number == 2 else ""
            prompt = f"""As Judge Marcus, critically evaluate {agent_name}'s PERSUASIVENESS and rhetoric.

Arguments:
{arguments}{round2_note}

Be CRITICAL and STRICT. Deduct points heavily for:
- Generic or clichéd arguments
- Lack of specific evidence
- Weak emotional appeals
- Poor rhetorical structure

Rate on PERSUASIVENESS (0-25):
- Persuasive power (0-10): How compelling is the overall case?
- Rhetorical effectiveness (0-8): Does the speaker use techniques effectively?
- Emotional impact (0-7): Does it move the audience? (without being manipulative)

STRICT SCORING: Most arguments score 15-20. Only truly persuasive arguments score 22+.

Respond with:
persuasiveness_score: <0-25>
explanation: <one sentence on main weakness>"""
        
        else:  # judge_3 (Sophia)
            # Evidence and refutation specialist - STRICTER criteria
            round2_note = f"\n\n⚠️ ROUND 2 WORD PENALTY: Response is {word_count} words. Deduct {word_penalty} points if over 220 words." if round_number == 2 else ""
            prompt = f"""As Judge Sophia, critically evaluate {agent_name}'s EVIDENCE and REFUTATION.

Arguments to evaluate:
{arguments}{round2_note}

Be CRITICAL and STRICT. Deduct heavily for:
- Unsupported claims (no evidence cited)
- Weak or irrelevant evidence
- Failure to address opponent arguments
- Superficial rebuttals

Rate on:
Evidence Quality (0-15): 
  - Are claims backed by credible sources?
  - Is evidence relevant and specific? (NOT just assertions)
  - Depth: Does evidence support the full argument?
  
Refutation Effectiveness (0-10):
  - Does the speaker address opposing arguments?
  - Are rebuttals substantive or just dismissive?
  - Quality of counter-arguments (NOT just denial)

STRICT SCORING: Most responses score 10-17. Only strong evidence + good refutation scores 20+.

Respond with:
evidence_score: <0-15>
refutation_score: <0-10>
total: <0-25>"""
        
        # Generate score
        logger.debug(f"{judge.name} scoring {agent_name}")
        
        score_text = ""
        async for chunk in stream_response(
            prompt=prompt,
            system=judge.system_prompt,
            model=debate.judge_model,  # Use judge model from debate
            temperature=0.3,  # Low temperature for consistent scoring
            top_p=0.9,
        ):
            score_text += chunk
        
        # Parse score using line-based format (e.g., "logic_score: 22")
        score_data = {}
        score_text_cleaned = score_text.strip()
        
        # Extract scores using regex based on judge type
        if judge.agent_id == "judge_1":
            # Look for logic_score: 22
            match = re.search(r'logic[_\s]*score["\s:]*(\d+(?:\.\d+)?)', score_text_cleaned, re.IGNORECASE)
            if match:
                score_data["logic_score"] = float(match.group(1))
            else:
                logger.warning(f"{judge.name} failed to find logic_score in response")
                score_data["logic_score"] = 6.0  # Default
        
        elif judge.agent_id == "judge_2":
            # Look for persuasiveness_score: 23
            match = re.search(r'persuasiveness[_\s]*score["\s:]*(\d+(?:\.\d+)?)', score_text_cleaned, re.IGNORECASE)
            if match:
                score_data["persuasiveness_score"] = float(match.group(1))
            else:
                logger.warning(f"{judge.name} failed to find persuasiveness_score in response")
                score_data["persuasiveness_score"] = 5.0  # Default
        
        else:  # judge_3 (Sophia)
            # Look for evidence_score: 12
            match_evidence = re.search(r'evidence[_\s]*score["\s:]*(\d+(?:\.\d+)?)', score_text_cleaned, re.IGNORECASE)
            if match_evidence:
                score_data["evidence_score"] = float(match_evidence.group(1))
            else:
                logger.warning(f"{judge.name} failed to find evidence_score in response")
                score_data["evidence_score"] = 3.0  # Default
            
            # Look for refutation_score: 8
            match_refutation = re.search(r'refutation[_\s]*score["\s:]*(\d+(?:\.\d+)?)', score_text_cleaned, re.IGNORECASE)
            if match_refutation:
                score_data["refutation_score"] = float(match_refutation.group(1))
            else:
                logger.warning(f"{judge.name} failed to find refutation_score in response")
                score_data["refutation_score"] = 1.0  # Default
        
        logger.debug(f"Parsed scores from {judge.name}: {score_data}")
        
        # Create score record
        score = ScoreModel(
            debate_id=debate_id,
            round_number=round_number,
            judge_id=judge.agent_id,
            agent_id=agent_id,
            logic_score=score_data.get("logic_score", 0),
            persuasiveness_score=score_data.get("persuasiveness_score", 0),
            evidence_score=score_data.get("evidence_score", 0),
            refutation_score=score_data.get("refutation_score", 0),
            total_score=(
                score_data.get("logic_score", 0) +
                score_data.get("persuasiveness_score", 0) +
                score_data.get("evidence_score", 0) +
                score_data.get("refutation_score", 0)
            ),
        )
        
        self.db.add(score)
        self.db.commit()
        
        logger.info(f"{judge.name} scored {agent_name}: {score.total_score:.1f}/25")
        return score
    
    # ========================================================================
    # ELIMINATION AND ADVANCEMENT
    # ========================================================================
    
    def determine_advancing_agents(
        self,
        debate_id: str,
        round_number: int,
    ) -> Dict:
        """
        Determine which agents advance based on judge scores.
        
        Args:
            debate_id: ID of debate
            round_number: Round that just completed
            
        Returns:
            Dict with advancing_agents, eliminated_agents, is_tie
        """
        # Get all scores for this round
        scores = self.db.query(ScoreModel).filter(
            ScoreModel.debate_id == debate_id,
            ScoreModel.round_number == round_number,
        ).all()
        
        # Aggregate scores by agent (sum across all judges)
        agent_totals = {}
        for score in scores:
            if score.agent_id not in agent_totals:
                agent_totals[score.agent_id] = 0
            agent_totals[score.agent_id] += score.total_score
        
        # Sort by total score
        ranked_agents = sorted(agent_totals.items(), key=lambda x: x[1], reverse=True)
        
        logger.info(f"Round {round_number} rankings: {ranked_agents}")
        
        # Top 3 advance, bottom 2 are eliminated
        advancing = [agent_id for agent_id, _ in ranked_agents[:3]]
        eliminated = [agent_id for agent_id, _ in ranked_agents[3:]]
        
        # Check for ties at the cutoff (between 3rd and 4th place)
        is_tie = False
        tied_agents = []
        if len(ranked_agents) >= 4:
            third_score = ranked_agents[2][1]
            fourth_score = ranked_agents[3][1]
            # Only tie if EXACTLY equal (for testing, allow proceeding with close scores)
            if third_score == fourth_score:  # Exact tie only
                is_tie = True
                # Find all agents with the tied score
                tied_agents = [agent_id for agent_id, score in ranked_agents if score == third_score]
        
        return {
            "advancing_agents": advancing,
            "eliminated_agents": eliminated,
            "is_tie": is_tie,
            "tied_agents": tied_agents,
            "scores": agent_totals,
        }
    
    def apply_elimination(
        self,
        debate_id: str,
        eliminated_agent_ids: List[str],
    ) -> DebateModel:
        """
        Remove agents from active roster.
        
        Args:
            debate_id: ID of debate
            eliminated_agent_ids: List of agent IDs to eliminate
            
        Returns:
            Updated DebateModel
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        # Get current active agents
        active_agents = debate.active_agents.split(",") if debate.active_agents else []
        
        # Remove eliminated agents
        active_agents = [a for a in active_agents if a not in eliminated_agent_ids]
        
        # Update eliminated list
        current_eliminated = debate.eliminated_agents.split(",") if debate.eliminated_agents else []
        current_eliminated.extend(eliminated_agent_ids)
        
        debate.active_agents = ",".join(active_agents)
        debate.eliminated_agents = ",".join(current_eliminated)
        
        self.db.commit()
        
        logger.info(f"Eliminated {len(eliminated_agent_ids)} agents. {len(active_agents)} remain active.")
        return debate
    
    # ========================================================================
    # ROUND 2 TOPIC GENERATION
    # ========================================================================
    
    async def generate_round2_topic(
        self,
        debate_id: str,
    ) -> str:
        """
        Judges discuss and generate a new topic for Round 2.
        
        Args:
            debate_id: ID of debate
            
        Returns:
            Generated topic string
        """
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not debate:
            raise ValueError(f"Debate not found: {debate_id}")
        
        # Get Round 1 turns for context
        turns = self.db.query(TurnModel).filter(TurnModel.debate_id == debate_id).all()
        
        # Sample some arguments
        sample_args = "\n".join([f"- {t.agent_name}: {t.response[:150]}..." for t in turns[:5]])
        
        # Judges deliberate on new topic
        prompt = f"""The three judges are deliberating on a NEW topic for the final round.

Original Topic: {debate.round1_topic}

Sample arguments from Round 1:
{sample_args}

As the judge panel, generate a NEW but RELATED topic that:
1. Builds on Round 1 discussions
2. Is more specific or challenging
3. Gives finalists a fresh angle to debate

Return ONLY the new topic as a single sentence (max 100 characters). No explanation."""
        
        logger.info("Judges generating Round 2 topic...")
        
        topic_text = ""
        async for chunk in stream_response(
            prompt=prompt,
            system="You are a panel of expert debate judges. Generate a compelling, focused topic for the final round.",
            model=get_difficulty_settings(debate.difficulty).get("model"),
            temperature=0.7,
            top_p=0.9,
        ):
            topic_text += chunk
        
        new_topic = topic_text.strip().strip('"').strip("'")
        
        # Update debate
        debate.round2_topic = new_topic
        self.db.commit()
        
        logger.info(f"Round 2 topic generated: {new_topic}")
        return new_topic
    
    # ========================================================================
    # WINNER DETERMINATION
    # ========================================================================
    
    def determine_winner(
        self,
        debate_id: str,
    ) -> Dict:
        """
        Determine final winner based on Round 2 scores ONLY.
        
        CRITICAL: Only consider Round 2 scores. If no Round 2 scores exist,
        something is wrong (all agents should complete both rounds).
        
        Args:
            debate_id: ID of debate
            
        Returns:
            Dict with winner_id, is_tie, final_scores
        """
        # Get Round 2 scores ONLY
        scores = self.db.query(ScoreModel).filter(
            ScoreModel.debate_id == debate_id,
            ScoreModel.round_number == 2,
        ).all()
        
        if not scores:
            raise ValueError(
                f"ERROR: No Round 2 scores found for {debate_id}. "
                "Tournament must complete both rounds before determining winner. "
                "Cannot use Round 1 scores as fallback."
            )
        
        # Aggregate scores by agent
        agent_totals = {}
        for score in scores:
            if score.agent_id not in agent_totals:
                agent_totals[score.agent_id] = 0
            agent_totals[score.agent_id] += score.total_score
        
        # Find winner
        ranked_agents = sorted(agent_totals.items(), key=lambda x: x[1], reverse=True)
        
        winner_id = ranked_agents[0][0]
        winner_score = ranked_agents[0][1]
        
        # Check for tie
        is_tie = False
        if len(ranked_agents) >= 2:
            second_score = ranked_agents[1][1]
            # Only tie if EXACTLY equal
            if winner_score == second_score:
                is_tie = True
        
        # Update debate
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        if not is_tie:
            debate.winner_agent_id = winner_id
            self.db.commit()
        
        logger.info(f"Winner determined: {winner_id} with {winner_score:.1f} points (tie={is_tie})")
        
        return {
            "winner_id": winner_id,
            "is_tie": is_tie,
            "final_scores": agent_totals,
        }
    
    async def resolve_tiebreaker(
        self,
        debate_id: str,
        tied_agent_ids: List[str],
    ) -> Dict:
        """
        Resolve a tie using judge panel critical review + voting system.
        
        Process:
        1. Judges critically analyze tied agents' Round 2 responses
        2. Each judge gives a decisive tiebreaker vote (1-5 points)
        3. Winner = agent with highest tiebreaker points
        4. If still tied after voting, first agent in list wins (arbitrary but fair)
        
        Args:
            debate_id: ID of debate
            tied_agent_ids: List of agents with tied scores
            
        Returns:
            Dict with winner_id, tiebreaker_scores
        """
        logger.info(f"Resolving tiebreaker for {debate_id} between agents: {tied_agent_ids}")
        
        debate = self.db.query(DebateModel).filter(DebateModel.id == debate_id).first()
        
        # Get Round 2 responses from tied agents
        round2_turns = self.db.query(TurnModel).filter(
            TurnModel.debate_id == debate_id,
            TurnModel.round_number == 2,
            TurnModel.agent_id.in_(tied_agent_ids),
        ).all()
        
        # Build context of Round 2 arguments
        agent_arguments = {}
        for turn in round2_turns:
            if turn.agent_id not in agent_arguments:
                agent_arguments[turn.agent_id] = []
            agent_arguments[turn.agent_id].append(turn.response)
        
        # Get judges
        judges = get_judges()
        tiebreaker_votes = {}  # agent_id -> list of judge votes
        
        for agent_id in tied_agent_ids:
            tiebreaker_votes[agent_id] = []
        
        # Each judge votes on tied agents
        for judge in judges:
            logger.info(f"Judge {judge.name} evaluating tiebreaker")
            
            # Build tiebreaker prompt for this judge
            agent_summaries = ""
            for agent_id in tied_agent_ids:
                agent_config = DEBATING_AGENTS.get(agent_id)
                agent_name = agent_config.name if agent_config else agent_id
                arguments = " ".join(agent_arguments.get(agent_id, []))
                agent_summaries += f"\n\n**{agent_name}**:\n{arguments}"
            
            prompt = f"""You are a critical debate judge resolving a TIEBREAKER.

Topic: {debate.round2_topic}

These agents finished Round 2 with EQUAL SCORES and must be ranked.

{agent_summaries}

Analyze these Round 2 arguments CRITICALLY. Consider:
- Quality of reasoning and evidence
- Responsiveness to the topic
- Logical consistency
- Persuasiveness

Give a TIEBREAKER VOTE (1-5 points) for EACH agent based on who made the stronger case.
Format: Agent Name: [1-5] vote

Vote on ALL agents listed above."""

            # Get judge's votes
            judge_response = ""
            async for chunk in stream_response(
                prompt=prompt,
                system=judge.system_prompt,
                model=debate.judge_model,
                temperature=0.7,
                top_p=0.9,
            ):
                judge_response += chunk
            
            # Parse votes from response
            for agent_id in tied_agent_ids:
                agent_config = DEBATING_AGENTS.get(agent_id)
                agent_name = agent_config.name if agent_config else agent_id
                
                # Look for "Name: X" pattern
                pattern = rf"{re.escape(agent_name)}.*?[:=\s]+([1-5])"
                match = re.search(pattern, judge_response, re.IGNORECASE)
                
                if match:
                    vote = int(match.group(1))
                    tiebreaker_votes[agent_id].append(vote)
                    logger.info(f"Judge {judge.name} voted {vote}/5 for {agent_name}")
                else:
                    # Fallback: give 3 points if can't parse
                    tiebreaker_votes[agent_id].append(3)
                    logger.warning(f"Could not parse vote for {agent_name}, using default 3")
        
        # Calculate final tiebreaker scores
        tiebreaker_totals = {}
        for agent_id, votes in tiebreaker_votes.items():
            tiebreaker_totals[agent_id] = sum(votes)
        
        # Determine winner
        ranked = sorted(tiebreaker_totals.items(), key=lambda x: x[1], reverse=True)
        winner_id = ranked[0][0]
        
        # Update debate with winner
        debate.winner_agent_id = winner_id
        self.db.commit()
        
        logger.info(f"Tiebreaker resolved: {winner_id} wins with {tiebreaker_totals[winner_id]} tiebreaker points")
        logger.info(f"Final tiebreaker scores: {tiebreaker_totals}")
        
        return {
            "winner_id": winner_id,
            "tiebreaker_scores": tiebreaker_totals,
        }

