"""Comprehensive test suite for Debate Platform Phase 1."""

import pytest
import asyncio
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from backend.database.db import Base
from backend.database.models import DebateModel, TurnModel, VoteModel, DebateArchiveModel
from backend.services.debate_service import DebateService
from backend.agents.agent_definitions import get_agent, AGENTS, get_difficulty_settings
from backend.core.config import settings
from backend.core.models import DebateStatus, VoteType


@pytest.fixture
def test_db():
    """Create in-memory SQLite database for testing"""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    yield db
    
    db.close()


@pytest.fixture
def debate_service(test_db):
    """Create debate service instance"""
    return DebateService(test_db)


# ============================================================================
# UNIT TESTS - DATABASE MODELS
# ============================================================================

class TestDatabaseModels:
    """Test database model functionality"""
    
    def test_debate_creation(self, test_db):
        """Test creating a debate model"""
        debate = DebateModel(
            topic="Test Topic",
            difficulty="normal",
            status=DebateStatus.ACTIVE.value,
        )
        test_db.add(debate)
        test_db.commit()
        
        retrieved = test_db.query(DebateModel).filter_by(id=debate.id).first()
        assert retrieved is not None
        assert retrieved.topic == "Test Topic"
        assert retrieved.difficulty == "normal"
    
    def test_turn_creation_with_debate(self, test_db):
        """Test creating a turn linked to debate"""
        debate = DebateModel(topic="Test", difficulty="normal")
        test_db.add(debate)
        test_db.commit()
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test response",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        retrieved_turn = test_db.query(TurnModel).filter_by(id=turn.id).first()
        assert retrieved_turn is not None
        assert retrieved_turn.agent_id == "pragmatist"
        assert retrieved_turn.debate_id == debate.id
    
    def test_vote_creation(self, test_db):
        """Test creating a vote"""
        debate = DebateModel(topic="Test", difficulty="normal")
        test_db.add(debate)
        test_db.commit()
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test response",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        vote = VoteModel(
            debate_id=debate.id,
            turn_id=turn.id,
            agent_id="pragmatist",
            vote_type="agree",
        )
        test_db.add(vote)
        test_db.commit()
        
        retrieved_vote = test_db.query(VoteModel).filter_by(id=vote.id).first()
        assert retrieved_vote is not None
        assert retrieved_vote.vote_type == "agree"
    
    def test_debate_archive_creation(self, test_db):
        """Test creating debate archive"""
        import json
        
        debate = DebateModel(topic="Test", difficulty="normal")
        test_db.add(debate)
        test_db.commit()
        
        archive_data = {"topic": "Test", "turns": []}
        archive = DebateArchiveModel(
            original_debate_id=debate.id,
            debate_json=json.dumps(archive_data),
        )
        test_db.add(archive)
        test_db.commit()
        
        retrieved = test_db.query(DebateArchiveModel).filter_by(
            original_debate_id=debate.id
        ).first()
        assert retrieved is not None
        assert json.loads(retrieved.debate_json)["topic"] == "Test"


# ============================================================================
# UNIT TESTS - AGENTS
# ============================================================================

class TestAgents:
    """Test agent definitions"""
    
    def test_get_pragmatist_agent(self):
        """Test retrieving pragmatist agent"""
        agent = get_agent("pragmatist")
        assert agent is not None
        assert agent.name == "Pragmatist"
        assert agent.agent_id == "pragmatist_1"
    
    def test_get_skeptic_agent(self):
        """Test retrieving skeptic agent"""
        agent = get_agent("skeptic")
        assert agent is not None
        assert agent.name == "Skeptic"
        assert agent.agent_id == "skeptic_1"
    
    def test_get_nonexistent_agent(self):
        """Test retrieving non-existent agent"""
        agent = get_agent("nonexistent")
        assert agent is None
    
    def test_agent_system_message(self):
        """Test agent system message generation"""
        agent = get_agent("pragmatist")
        message = agent.get_system_message("Test Topic")
        
        assert "Test Topic" in message
        assert "Pragmatist" in message or "pragmatist" in message.lower()
    
    def test_get_all_agents(self):
        """Test retrieving all agents"""
        agents = list(AGENTS.values())
        assert len(agents) >= 2
        agent_ids = [a.agent_id for a in agents]
        assert "pragmatist_1" in agent_ids
        assert "skeptic_1" in agent_ids


class TestDifficultySettings:
    """Test difficulty level settings"""
    
    def test_easy_difficulty(self):
        """Test easy difficulty settings"""
        settings = get_difficulty_settings("easy")
        assert settings["turn_limit"] == 6
        assert settings["min_response_length"] == 50
        assert settings["max_response_length"] == 300
    
    def test_normal_difficulty(self):
        """Test normal difficulty settings"""
        settings = get_difficulty_settings("normal")
        assert settings["turn_limit"] == 12
        assert settings["min_response_length"] == 150
        assert settings["max_response_length"] == 500
    
    def test_hard_difficulty(self):
        """Test hard difficulty settings"""
        settings = get_difficulty_settings("hard")
        assert settings["turn_limit"] == 20
        assert settings["min_response_length"] == 250
        assert settings["max_response_length"] == 800
    
    def test_invalid_difficulty_defaults_to_normal(self):
        """Test invalid difficulty defaults to normal"""
        settings = get_difficulty_settings("invalid")
        assert settings == get_difficulty_settings("normal")


# ============================================================================
# INTEGRATION TESTS - DEBATE SERVICE
# ============================================================================

class TestDebateService:
    """Test debate service functionality"""
    
    def test_create_debate(self, debate_service):
        """Test creating a new debate"""
        debate = debate_service.create_debate("Should AI be regulated?", "normal")
        
        assert debate.id is not None
        assert debate.topic == "Should AI be regulated?"
        assert debate.difficulty == "normal"
        assert debate.status == DebateStatus.ACTIVE.value
    
    def test_get_debate(self, debate_service, test_db):
        """Test retrieving a debate"""
        debate = debate_service.create_debate("Test Topic")
        retrieved = debate_service.get_debate(debate.id)
        
        assert retrieved is not None
        assert retrieved.id == debate.id
        assert retrieved.topic == "Test Topic"
    
    def test_get_nonexistent_debate(self, debate_service):
        """Test retrieving non-existent debate"""
        debate = debate_service.get_debate("nonexistent")
        assert debate is None
    
    def test_get_all_debates(self, debate_service):
        """Test retrieving all debates"""
        debate_service.create_debate("Topic 1")
        debate_service.create_debate("Topic 2")
        debate_service.create_debate("Topic 3")
        
        debates = debate_service.get_all_debates()
        assert len(debates) >= 3
    
    def test_complete_debate(self, debate_service):
        """Test completing a debate"""
        debate = debate_service.create_debate("Test Topic")
        completed = debate_service.complete_debate(debate.id)
        
        assert completed.status == DebateStatus.COMPLETED.value
        assert completed.completed_at is not None
    
    def test_get_debate_turns_empty(self, debate_service):
        """Test getting turns from new debate"""
        debate = debate_service.create_debate("Test")
        turns = debate_service.get_debate_turns(debate.id)
        
        assert len(turns) == 0
    
    def test_get_last_turn_number_empty(self, debate_service):
        """Test getting last turn number from new debate"""
        debate = debate_service.create_debate("Test")
        turn_num = debate_service.get_last_turn_number(debate.id)
        
        assert turn_num == 0
    
    def test_vote_on_turn(self, debate_service, test_db):
        """Test voting on a turn"""
        debate = debate_service.create_debate("Test")
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test response",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        vote = debate_service.vote_on_turn(
            debate.id,
            turn.id,
            "pragmatist",
            "agree",
        )
        
        assert vote.vote_type == "agree"
    
    def test_invalid_vote_type(self, debate_service, test_db):
        """Test voting with invalid vote type"""
        debate = debate_service.create_debate("Test")
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        with pytest.raises(ValueError):
            debate_service.vote_on_turn(
                debate.id,
                turn.id,
                "pragmatist",
                "invalid_vote",
            )
    
    def test_get_turn_votes(self, debate_service, test_db):
        """Test getting vote summary for a turn"""
        debate = debate_service.create_debate("Test")
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        debate_service.vote_on_turn(debate.id, turn.id, "pragmatist", "agree")
        debate_service.vote_on_turn(debate.id, turn.id, "pragmatist", "agree")
        debate_service.vote_on_turn(debate.id, turn.id, "pragmatist", "disagree")
        
        votes = debate_service.get_turn_votes(turn.id)
        
        assert votes["agree"] == 2
        assert votes["disagree"] == 1
        assert votes["total"] == 3
    
    def test_get_agent_votes(self, debate_service, test_db):
        """Test getting vote summary for an agent"""
        debate = debate_service.create_debate("Test")
        
        turn1 = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test 1",
            turn_number=1,
        )
        turn2 = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test 2",
            turn_number=2,
        )
        test_db.add_all([turn1, turn2])
        test_db.commit()
        
        debate_service.vote_on_turn(debate.id, turn1.id, "pragmatist", "agree")
        debate_service.vote_on_turn(debate.id, turn2.id, "pragmatist", "highlight")
        
        votes = debate_service.get_agent_votes(debate.id, "pragmatist")
        
        assert votes["agree"] == 1
        assert votes["highlight"] == 1
        assert votes["total"] == 2
    
    def test_replay_debate(self, debate_service, test_db):
        """Test replaying a debate"""
        debate = debate_service.create_debate("Test Topic")
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test response",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        replay_data = debate_service.replay_debate(debate.id)
        
        assert replay_data["topic"] == "Test Topic"
        assert len(replay_data["turns"]) == 1
        assert replay_data["turns"][0]["response"] == "Test response"
    
    def test_debate_archive(self, debate_service, test_db):
        """Test archiving a debate"""
        debate = debate_service.create_debate("Test Topic")
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        completed_debate = debate_service.complete_debate(debate.id)
        
        archive = debate_service.get_debate_archive(debate.id)
        assert archive is not None
        assert archive.original_debate_id == debate.id
    
    def test_to_response(self, debate_service, test_db):
        """Test converting debate to response format"""
        debate = debate_service.create_debate("Test")
        
        turn = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="Test",
            turn_number=1,
        )
        test_db.add(turn)
        test_db.commit()
        
        response = debate_service.to_response(debate)
        
        assert response.id == debate.id
        assert response.topic == "Test"
        assert response.turn_count == 1


# ============================================================================
# INTEGRATION TESTS - DEBATE TOPICS
# ============================================================================

class TestDebateTopics:
    """Test various debate topics"""
    
    def test_ai_safety_debate(self, debate_service):
        """Test AI safety debate topic"""
        debate = debate_service.create_debate(
            "Should AI systems be required to have explicit value alignment?",
            "normal"
        )
        assert debate.topic is not None
        assert "AI" in debate.topic or "ai" in debate.topic
    
    def test_technology_debate(self, debate_service):
        """Test technology debate topic"""
        debate = debate_service.create_debate(
            "Is technological progress always beneficial?",
            "easy"
        )
        assert debate.status == DebateStatus.ACTIVE.value
    
    def test_ethics_debate(self, debate_service):
        """Test ethics debate topic"""
        debate = debate_service.create_debate(
            "Can ethics be quantified and optimized mathematically?",
            "hard"
        )
        assert debate.difficulty == "hard"
    
    def test_multiple_different_topics(self, debate_service):
        """Test creating debates with different topics"""
        topics = [
            "Should AI replace human decision-makers?",
            "Is privacy more important than security?",
            "Can machines truly understand language?",
            "Should AI development be regulated internationally?",
            "Is AGI achievable by 2030?",
        ]
        
        for topic in topics:
            debate = debate_service.create_debate(topic)
            assert debate.topic == topic


# ============================================================================
# COMPREHENSIVE SCENARIO TESTS
# ============================================================================

class TestDebateScenarios:
    """Test complete debate scenarios"""
    
    def test_complete_debate_flow(self, debate_service, test_db):
        """Test complete debate from start to archive"""
        # Create debate
        debate = debate_service.create_debate(
            "Should humans trust AI with critical decisions?",
            "normal"
        )
        assert debate is not None
        
        # Add turns from both agents
        turn1 = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="From a practical standpoint, AI shows promise in specific domains.",
            turn_number=1,
        )
        turn2 = TurnModel(
            debate_id=debate.id,
            agent_id="skeptic",
            agent_name="Skeptic",
            response="But can we truly ensure these systems won't have hidden biases?",
            turn_number=2,
        )
        turn3 = TurnModel(
            debate_id=debate.id,
            agent_id="pragmatist",
            agent_name="Pragmatist",
            response="We can implement rigorous testing and oversight mechanisms.",
            turn_number=3,
        )
        
        test_db.add_all([turn1, turn2, turn3])
        test_db.commit()
        
        # Add votes
        debate_service.vote_on_turn(debate.id, turn1.id, "pragmatist", "agree")
        debate_service.vote_on_turn(debate.id, turn2.id, "skeptic", "agree")
        debate_service.vote_on_turn(debate.id, turn3.id, "pragmatist", "highlight")
        
        # Complete debate
        completed = debate_service.complete_debate(debate.id)
        assert completed.status == DebateStatus.COMPLETED.value
        
        # Verify archive exists
        archive = debate_service.get_debate_archive(debate.id)
        assert archive is not None
        
        # Verify replay data
        replay = debate_service.replay_debate(debate.id)
        assert replay["turn_count"] == 3
        assert len(replay["turns"]) == 3
    
    def test_difficulty_levels_workflow(self, debate_service):
        """Test creating debates at different difficulty levels"""
        topics = ["Simple question?", "Complex question?", "Very complex question?"]
        difficulties = ["easy", "normal", "hard"]
        
        debates = []
        for topic, difficulty in zip(topics, difficulties):
            debate = debate_service.create_debate(topic, difficulty)
            debates.append(debate)
            assert debate.difficulty == difficulty
        
        assert len(debates) == 3


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
