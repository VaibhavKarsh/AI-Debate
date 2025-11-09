"""
Phase 5: User Engagement Testing
Comprehensive tests for voting, reactions, side selection, and engagement features.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database.db import Base
from backend.database.models import DebateModel, TurnModel
from backend.database.user_models import User
from backend.database.engagement_models import (
    ArgumentVote, AgentVote, SideSelection, Reaction, ArgumentBookmark,
    EngagementMetrics, VoteAggregation, DebateSummary
)
from backend.services.voting_service import VotingService
from backend.core.engagement_schemas import (
    ArgumentVoteRequest, AgentVoteRequest, SideSelectionRequest,
    ReactionRequest, BookmarkRequest, VoteTypeEnum, ReactionTypeEnum
)
from datetime import datetime
import uuid


# Helper function to create test users
def create_test_user(email: str, username: str) -> User:
    """Create a test user with valid fields"""
    return User(
        id=str(uuid.uuid4()),
        email=email,
        username=username,
        password_hash="hashed_password"
    )


# Test database setup
@pytest.fixture
def db_session():
    """Create test database session"""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    yield session
    
    session.close()


@pytest.fixture
def sample_debate(db_session):
    """Create a sample debate for testing"""
    # Create a user
    user = create_test_user("test@example.com", "testuser")
    db_session.add(user)
    
    # Create debate
    debate = DebateModel(
        id=str(uuid.uuid4()),
        topic="Should AI be regulated?",
        difficulty="normal",
        status="active",
        creator_id=user.id
    )
    db_session.add(debate)
    
    # Create some turns
    for i in range(3):
        turn = TurnModel(
            id=str(uuid.uuid4()),
            debate_id=debate.id,
            agent_id=f"agent_{i}",
            agent_name=f"Agent {i}",
            agent_avatar="👤",
            response=f"Argument {i}",
            turn_number=i + 1
        )
        db_session.add(turn)
    
    db_session.commit()
    db_session.refresh(debate)
    
    return debate, user


# ==================== Argument Voting Tests ====================

@pytest.mark.asyncio
async def test_vote_on_argument(db_session, sample_debate):
    """Test voting on an argument"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    request = ArgumentVoteRequest(
        turn_id=turn.id,
        vote_value=1,
        vote_type=VoteTypeEnum.UPVOTE
    )
    
    result = await service.vote_on_argument(debate.id, user.id, request)
    
    assert result.turn_id == turn.id
    assert result.vote_value == 1
    assert result.vote_type == "upvote"
    assert result.total_votes == 1
    assert result.upvotes == 1


@pytest.mark.asyncio
async def test_update_existing_vote(db_session, sample_debate):
    """Test updating an existing vote"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # First vote
    request1 = ArgumentVoteRequest(
        turn_id=turn.id,
        vote_value=1,
        vote_type=VoteTypeEnum.UPVOTE
    )
    await service.vote_on_argument(debate.id, user.id, request1)
    
    # Update vote
    request2 = ArgumentVoteRequest(
        turn_id=turn.id,
        vote_value=-1,
        vote_type=VoteTypeEnum.DOWNVOTE
    )
    result = await service.vote_on_argument(debate.id, user.id, request2)
    
    assert result.vote_value == -1
    assert result.vote_type == "downvote"
    
    # Should only have one vote total
    votes = await service.get_argument_votes(turn.id)
    assert len(votes) == 1


@pytest.mark.asyncio
async def test_delete_vote(db_session, sample_debate):
    """Test deleting a vote"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # Create vote
    request = ArgumentVoteRequest(
        turn_id=turn.id,
        vote_value=1,
        vote_type=VoteTypeEnum.UPVOTE
    )
    await service.vote_on_argument(debate.id, user.id, request)
    
    # Delete vote
    success = await service.delete_vote(debate.id, user.id, turn.id)
    assert success is True
    
    # Vote should be gone
    votes = await service.get_argument_votes(turn.id)
    assert len(votes) == 0


@pytest.mark.asyncio
async def test_star_rating_vote(db_session, sample_debate):
    """Test star rating vote"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    request = ArgumentVoteRequest(
        turn_id=turn.id,
        vote_value=5,
        vote_type=VoteTypeEnum.STAR_RATING
    )
    
    result = await service.vote_on_argument(debate.id, user.id, request)
    
    assert result.vote_value == 5
    assert result.vote_type == "star_rating"
    assert result.average_rating == 5.0


# ==================== Agent Voting Tests ====================

@pytest.mark.asyncio
async def test_vote_on_agent(db_session, sample_debate):
    """Test voting on agent performance"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    request = AgentVoteRequest(
        agent_id="agent_0",
        rating=4,
        comment="Great arguments!"
    )
    
    result = await service.vote_on_agent(debate.id, user.id, request)
    
    assert result.agent_id == "agent_0"
    assert result.rating == 4
    assert result.comment == "Great arguments!"


@pytest.mark.asyncio
async def test_agent_rankings(db_session, sample_debate):
    """Test getting agent rankings"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Create a second user
    user2 = create_test_user("user2@example.com", "user2")
    db_session.add(user2)
    db_session.commit()
    
    # Vote on agents
    await service.vote_on_agent(debate.id, user.id, AgentVoteRequest(agent_id="agent_0", rating=5))
    await service.vote_on_agent(debate.id, user2.id, AgentVoteRequest(agent_id="agent_0", rating=4))
    await service.vote_on_agent(debate.id, user.id, AgentVoteRequest(agent_id="agent_1", rating=3))
    
    rankings = await service.get_agent_rankings(debate.id)
    
    assert len(rankings) == 2
    assert rankings[0].agent_id == "agent_0"  # Higher rating
    assert rankings[0].rank == 1
    assert rankings[0].average_rating == 4.5
    assert rankings[1].agent_id == "agent_1"
    assert rankings[1].rank == 2


# ==================== Side Selection Tests ====================

@pytest.mark.asyncio
async def test_select_side(db_session, sample_debate):
    """Test side selection"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    request = SideSelectionRequest(
        side="pro",
        side_name="Pro-Regulation",
        confidence_level=4
    )
    
    result = await service.select_side(debate.id, user.id, request)
    
    assert result.side == "pro"
    assert result.side_name == "Pro-Regulation"
    assert result.confidence_level == 4
    assert result.selection_count == 1


@pytest.mark.asyncio
async def test_switch_sides(db_session, sample_debate):
    """Test switching sides"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Initial selection
    await service.select_side(
        debate.id, user.id, 
        SideSelectionRequest(side="pro", side_name="Pro-Regulation")
    )
    
    # Switch sides
    result = await service.select_side(
        debate.id, user.id,
        SideSelectionRequest(side="con", side_name="Against-Regulation")
    )
    
    assert result.side == "con"
    assert result.selection_count == 2
    assert result.last_switched_at is not None


@pytest.mark.asyncio
async def test_side_distribution(db_session, sample_debate):
    """Test getting side distribution"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Create multiple users and selections
    users = [user]
    for i in range(4):
        new_user = create_test_user(f"user{i}@example.com", f"user{i}")
        db_session.add(new_user)
        users.append(new_user)
    db_session.commit()
    
    # 3 users select pro, 2 select con
    for i in range(3):
        await service.select_side(
            debate.id, users[i].id,
            SideSelectionRequest(side="pro", side_name="Pro-Regulation")
        )
    
    for i in range(3, 5):
        await service.select_side(
            debate.id, users[i].id,
            SideSelectionRequest(side="con", side_name="Against-Regulation")
        )
    
    distribution = await service.get_side_distribution(debate.id)
    
    assert len(distribution) == 2
    pro_side = next(s for s in distribution if s.side == "pro")
    con_side = next(s for s in distribution if s.side == "con")
    
    assert pro_side.user_count == 3
    assert pro_side.percentage == 60.0
    assert con_side.user_count == 2
    assert con_side.percentage == 40.0


# ==================== Reactions Tests ====================

@pytest.mark.asyncio
async def test_add_reaction(db_session, sample_debate):
    """Test adding emoji reaction"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    request = ReactionRequest(
        turn_id=turn.id,
        reaction_type=ReactionTypeEnum.FIRE
    )
    
    result = await service.add_reaction(debate.id, user.id, request)
    
    assert result.turn_id == turn.id
    assert result.reaction_type == "fire"
    assert result.emoji == "🔥"


@pytest.mark.asyncio
async def test_duplicate_reaction_prevented(db_session, sample_debate):
    """Test that duplicate reactions are prevented"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    request = ReactionRequest(
        turn_id=turn.id,
        reaction_type=ReactionTypeEnum.FIRE
    )
    
    # Add reaction twice
    result1 = await service.add_reaction(debate.id, user.id, request)
    result2 = await service.add_reaction(debate.id, user.id, request)
    
    # Should return same reaction
    assert result1.id == result2.id


@pytest.mark.asyncio
async def test_remove_reaction(db_session, sample_debate):
    """Test removing a reaction"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # Add reaction
    request = ReactionRequest(
        turn_id=turn.id,
        reaction_type=ReactionTypeEnum.FIRE
    )
    await service.add_reaction(debate.id, user.id, request)
    
    # Remove reaction
    success = await service.remove_reaction(user.id, turn.id, "fire")
    assert success is True


@pytest.mark.asyncio
async def test_reaction_summary(db_session, sample_debate):
    """Test getting reaction summary"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # Create multiple users and reactions
    users = [user]
    for i in range(3):
        new_user = create_test_user(f"user{i}@example.com", f"user{i}")
        db_session.add(new_user)
        users.append(new_user)
    db_session.commit()
    
    # Add reactions
    await service.add_reaction(debate.id, users[0].id, ReactionRequest(turn_id=turn.id, reaction_type=ReactionTypeEnum.FIRE))
    await service.add_reaction(debate.id, users[1].id, ReactionRequest(turn_id=turn.id, reaction_type=ReactionTypeEnum.FIRE))
    await service.add_reaction(debate.id, users[2].id, ReactionRequest(turn_id=turn.id, reaction_type=ReactionTypeEnum.THINKING))
    await service.add_reaction(debate.id, users[3].id, ReactionRequest(turn_id=turn.id, reaction_type=ReactionTypeEnum.CLAP))
    
    summary = await service.get_reaction_summary(turn.id)
    
    assert summary.total_reactions == 4
    assert summary.reactions["fire"] == 2
    assert summary.reactions["thinking"] == 1
    assert summary.reactions["clap"] == 1


# ==================== Bookmarks Tests ====================

@pytest.mark.asyncio
async def test_add_bookmark(db_session, sample_debate):
    """Test bookmarking an argument"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    request = BookmarkRequest(
        turn_id=turn.id,
        note="Excellent point!",
        is_public=True
    )
    
    result = await service.add_bookmark(debate.id, user.id, request)
    
    assert result.turn_id == turn.id
    assert result.note == "Excellent point!"
    assert result.is_public is True


@pytest.mark.asyncio
async def test_remove_bookmark(db_session, sample_debate):
    """Test removing a bookmark"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # Add bookmark
    request = BookmarkRequest(turn_id=turn.id)
    await service.add_bookmark(debate.id, user.id, request)
    
    # Remove bookmark
    success = await service.remove_bookmark(user.id, turn.id)
    assert success is True


@pytest.mark.asyncio
async def test_get_user_bookmarks(db_session, sample_debate):
    """Test getting user's bookmarks"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Bookmark multiple arguments
    for turn in debate.turns[:2]:
        await service.add_bookmark(
            debate.id, user.id,
            BookmarkRequest(turn_id=turn.id)
        )
    
    bookmarks = await service.get_user_bookmarks(user.id, debate_id=debate.id)
    
    assert len(bookmarks) == 2


# ==================== Engagement Metrics Tests ====================

@pytest.mark.asyncio
async def test_engagement_metrics_creation(db_session, sample_debate):
    """Test that engagement metrics are created automatically"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # Perform actions that update engagement
    await service.vote_on_argument(
        debate.id, user.id,
        ArgumentVoteRequest(turn_id=turn.id, vote_value=1, vote_type=VoteTypeEnum.UPVOTE)
    )
    
    await service.add_reaction(
        debate.id, user.id,
        ReactionRequest(turn_id=turn.id, reaction_type=ReactionTypeEnum.FIRE)
    )
    
    await service.add_bookmark(
        debate.id, user.id,
        BookmarkRequest(turn_id=turn.id)
    )
    
    # Check metrics
    metrics = await service.get_engagement_metrics(debate.id, user.id)
    
    assert metrics is not None
    assert metrics.votes_cast == 1
    assert metrics.reactions_added == 1
    assert metrics.bookmarks_created == 1
    assert metrics.engagement_score > 0


@pytest.mark.asyncio
async def test_engagement_score_calculation(db_session, sample_debate):
    """Test engagement score calculation"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Perform various actions
    for turn in debate.turns:
        await service.vote_on_argument(
            debate.id, user.id,
            ArgumentVoteRequest(turn_id=turn.id, vote_value=1, vote_type=VoteTypeEnum.UPVOTE)
        )
    
    metrics = await service.get_engagement_metrics(debate.id, user.id)
    
    # Score should reflect 3 votes (3 * 2 = 6 points minimum)
    assert metrics.engagement_score >= 6.0


# ==================== Vote Aggregation Tests ====================

@pytest.mark.asyncio
async def test_vote_aggregation_auto_update(db_session, sample_debate):
    """Test that vote aggregation updates automatically"""
    debate, user = sample_debate
    turn = debate.turns[0]
    service = VotingService(db_session)
    
    # Create second user
    user2 = create_test_user("user2@example.com", "user2")
    db_session.add(user2)
    db_session.commit()
    
    # Cast votes
    await service.vote_on_argument(
        debate.id, user.id,
        ArgumentVoteRequest(turn_id=turn.id, vote_value=1, vote_type=VoteTypeEnum.UPVOTE)
    )
    
    await service.vote_on_argument(
        debate.id, user2.id,
        ArgumentVoteRequest(turn_id=turn.id, vote_value=-1, vote_type=VoteTypeEnum.DOWNVOTE)
    )
    
    # Check aggregation
    aggregation = await service.get_vote_aggregation(debate.id, turn_id=turn.id)
    
    assert aggregation.total_votes == 2
    assert aggregation.upvotes == 1
    assert aggregation.downvotes == 1


# ==================== Debate Summary Tests ====================

@pytest.mark.asyncio
async def test_generate_debate_summary(db_session, sample_debate):
    """Test generating comprehensive debate summary"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Create multiple users
    users = [user]
    for i in range(4):
        new_user = create_test_user(f"user{i}@example.com", f"user{i}")
        db_session.add(new_user)
        users.append(new_user)
    db_session.commit()
    
    # Users select sides (3 pro, 2 con)
    for i in range(3):
        await service.select_side(
            debate.id, users[i].id,
            SideSelectionRequest(side="pro", side_name="Pro")
        )
    
    for i in range(3, 5):
        await service.select_side(
            debate.id, users[i].id,
            SideSelectionRequest(side="con", side_name="Con")
        )
    
    # Users vote on arguments
    for user_obj in users:
        for turn in debate.turns:
            await service.vote_on_argument(
                debate.id, user_obj.id,
                ArgumentVoteRequest(turn_id=turn.id, vote_value=1, vote_type=VoteTypeEnum.UPVOTE)
            )
    
    # Generate summary
    summary = await service.generate_debate_summary(debate.id)
    
    assert summary.debate_id == debate.id
    assert summary.winning_side == "pro"
    assert summary.is_tie is False
    assert summary.total_participants == 5
    assert summary.total_votes == 15  # 5 users * 3 turns
    assert summary.side_distribution == {"pro": 3, "con": 2}
    assert summary.summary_text is not None


@pytest.mark.asyncio
async def test_debate_summary_tie(db_session, sample_debate):
    """Test summary generation with tied sides"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Create one more user
    user2 = create_test_user("user2@example.com", "user2")
    db_session.add(user2)
    db_session.commit()
    
    # Each user picks different side (1-1 tie)
    await service.select_side(
        debate.id, user.id,
        SideSelectionRequest(side="pro", side_name="Pro")
    )
    
    await service.select_side(
        debate.id, user2.id,
        SideSelectionRequest(side="con", side_name="Con")
    )
    
    summary = await service.generate_debate_summary(debate.id)
    
    assert summary.is_tie is True


# ==================== Engagement Dashboard Tests ====================

@pytest.mark.asyncio
async def test_engagement_dashboard(db_session, sample_debate):
    """Test engagement dashboard data"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Perform some actions
    await service.select_side(
        debate.id, user.id,
        SideSelectionRequest(side="pro", side_name="Pro")
    )
    
    await service.vote_on_argument(
        debate.id, user.id,
        ArgumentVoteRequest(turn_id=debate.turns[0].id, vote_value=1, vote_type=VoteTypeEnum.UPVOTE)
    )
    
    dashboard = await service.get_engagement_dashboard(debate.id)
    
    assert dashboard.debate_id == debate.id
    assert dashboard.total_participants >= 1
    assert dashboard.participation_rate >= 0
    assert len(dashboard.side_distribution) >= 1


# ==================== Performance Tests ====================

@pytest.mark.asyncio
async def test_high_volume_voting(db_session, sample_debate):
    """Test system performance with many votes"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Create 20 users
    users = [user]
    for i in range(19):
        new_user = create_test_user(f"user{i}@example.com", f"user{i}")
        db_session.add(new_user)
        users.append(new_user)
    db_session.commit()
    
    # Each user votes on all turns
    for user_obj in users:
        for turn in debate.turns:
            await service.vote_on_argument(
                debate.id, user_obj.id,
                ArgumentVoteRequest(turn_id=turn.id, vote_value=1, vote_type=VoteTypeEnum.UPVOTE)
            )
    
    # Check aggregation
    aggregation = await service.get_vote_aggregation(debate.id, turn_id=debate.turns[0].id)
    assert aggregation.total_votes == 20


@pytest.mark.asyncio
async def test_concurrent_side_switching(db_session, sample_debate):
    """Test multiple users switching sides"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    # Create users
    users = [user]
    for i in range(9):
        new_user = create_test_user(f"user{i}@example.com", f"user{i}")
        db_session.add(new_user)
        users.append(new_user)
    db_session.commit()
    
    # All users initially select pro
    for user_obj in users:
        await service.select_side(
            debate.id, user_obj.id,
            SideSelectionRequest(side="pro", side_name="Pro")
        )
    
    # Half switch to con
    for user_obj in users[:5]:
        await service.select_side(
            debate.id, user_obj.id,
            SideSelectionRequest(side="con", side_name="Con")
        )
    
    distribution = await service.get_side_distribution(debate.id)
    
    # Should have 5 pro, 5 con
    pro_side = next(s for s in distribution if s.side == "pro")
    con_side = next(s for s in distribution if s.side == "con")
    
    assert pro_side.user_count == 5
    assert con_side.user_count == 5


# ==================== Edge Cases Tests ====================

@pytest.mark.asyncio
async def test_vote_on_nonexistent_turn(db_session, sample_debate):
    """Test voting on non-existent turn handles gracefully"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    request = ArgumentVoteRequest(
        turn_id="nonexistent_turn_id",
        vote_value=1,
        vote_type=VoteTypeEnum.UPVOTE
    )
    
    # Should not raise exception, vote will be created
    result = await service.vote_on_argument(debate.id, user.id, request)
    assert result.turn_id == "nonexistent_turn_id"


@pytest.mark.asyncio
async def test_summary_with_no_votes(db_session, sample_debate):
    """Test summary generation with no votes"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    summary = await service.generate_debate_summary(debate.id)
    
    assert summary.total_votes == 0
    assert summary.total_participants == 0


@pytest.mark.asyncio
async def test_engagement_metrics_zero_state(db_session, sample_debate):
    """Test getting metrics for user with no engagement"""
    debate, user = sample_debate
    service = VotingService(db_session)
    
    metrics = await service.get_engagement_metrics(debate.id, user.id)
    
    assert metrics is None  # No metrics created until user engages
