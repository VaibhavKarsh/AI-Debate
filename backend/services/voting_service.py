"""
Phase 5: Voting Service
Business logic for voting, reactions, side selection, and engagement tracking.
"""

from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta, timezone
from collections import defaultdict

from database.engagement_models import (
    ArgumentVote, AgentVote, SideSelection, Reaction, ArgumentBookmark,
    EngagementMetrics, VoteAggregation, DebateSummary
)
from database.models import DebateModel, TurnModel
from core.engagement_schemas import (
    ArgumentVoteRequest, ArgumentVoteResponse, AgentVoteRequest, AgentVoteResponse,
    SideSelectionRequest, SideSelectionResponse, ReactionRequest, ReactionResponse,
    BookmarkRequest, BookmarkResponse, EngagementMetricsResponse,
    VoteAggregationResponse, DebateSummaryResponse, AgentRankingResponse,
    SideDistributionResponse, ReactionSummaryResponse, EngagementDashboardResponse
)


class VotingService:
    """Service for handling all voting operations"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ==================== Argument Voting ====================
    
    async def vote_on_argument(
        self, 
        debate_id: str, 
        user_id: str, 
        request: ArgumentVoteRequest
    ) -> ArgumentVoteResponse:
        """
        Cast or update a vote on an argument.
        Enforces one vote per user per argument (can update vote).
        """
        # Check if user already voted on this argument
        existing_vote = self.db.query(ArgumentVote).filter(
            ArgumentVote.turn_id == request.turn_id,
            ArgumentVote.user_id == user_id
        ).first()
        
        if existing_vote:
            # Update existing vote
            existing_vote.vote_value = request.vote_value
            existing_vote.vote_type = request.vote_type.value
            existing_vote.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(existing_vote)
            vote = existing_vote
        else:
            # Create new vote
            vote = ArgumentVote(
                debate_id=debate_id,
                turn_id=request.turn_id,
                user_id=user_id,
                vote_value=request.vote_value,
                vote_type=request.vote_type.value
            )
            self.db.add(vote)
            self.db.commit()
            self.db.refresh(vote)
            
            # Update engagement metrics
            await self._update_engagement_metrics(debate_id, user_id, votes_cast_delta=1)
        
        # Update vote aggregation
        await self._update_vote_aggregation(debate_id, request.turn_id)
        
        # Get aggregated data
        aggregation = await self.get_vote_aggregation(debate_id, turn_id=request.turn_id)
        
        return ArgumentVoteResponse(
            **vote.to_dict(),
            total_votes=aggregation.total_votes if aggregation else 0,
            upvotes=aggregation.upvotes if aggregation else 0,
            downvotes=aggregation.downvotes if aggregation else 0,
            average_rating=aggregation.average_rating if aggregation else 0.0
        )
    
    async def get_argument_votes(self, turn_id: str) -> List[ArgumentVoteResponse]:
        """Get all votes for a specific argument"""
        votes = self.db.query(ArgumentVote).filter(ArgumentVote.turn_id == turn_id).all()
        return [ArgumentVoteResponse(**vote.to_dict()) for vote in votes]
    
    async def delete_vote(self, debate_id: str, user_id: str, turn_id: str) -> bool:
        """Remove a user's vote on an argument"""
        vote = self.db.query(ArgumentVote).filter(
            ArgumentVote.turn_id == turn_id,
            ArgumentVote.user_id == user_id
        ).first()
        
        if vote:
            self.db.delete(vote)
            self.db.commit()
            
            # Update engagement metrics
            await self._update_engagement_metrics(debate_id, user_id, votes_cast_delta=-1)
            
            # Update aggregation
            await self._update_vote_aggregation(debate_id, turn_id)
            return True
        
        return False
    
    # ==================== Agent Voting ====================
    
    async def vote_on_agent(
        self, 
        debate_id: str, 
        user_id: str, 
        request: AgentVoteRequest
    ) -> AgentVoteResponse:
        """
        Rate an agent's performance in a debate.
        Enforces one vote per user per agent per debate.
        """
        # Get agent name from agent_id (would normally look this up)
        agent_name = request.agent_id.replace('_', ' ').title()
        
        # Check existing vote
        existing_vote = self.db.query(AgentVote).filter(
            AgentVote.debate_id == debate_id,
            AgentVote.user_id == user_id,
            AgentVote.agent_id == request.agent_id
        ).first()
        
        if existing_vote:
            # Update existing vote
            existing_vote.rating = request.rating
            existing_vote.comment = request.comment
            existing_vote.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(existing_vote)
            vote = existing_vote
        else:
            # Create new vote
            vote = AgentVote(
                debate_id=debate_id,
                user_id=user_id,
                agent_id=request.agent_id,
                agent_name=agent_name,
                rating=request.rating,
                comment=request.comment
            )
            self.db.add(vote)
            self.db.commit()
            self.db.refresh(vote)
        
        # Update agent aggregation
        await self._update_vote_aggregation(debate_id, agent_id=request.agent_id)
        
        return AgentVoteResponse(**vote.to_dict())
    
    async def get_agent_rankings(self, debate_id: str) -> List[AgentRankingResponse]:
        """Get ranked list of agents by vote performance"""
        # Aggregate agent votes
        agent_stats = self.db.query(
            AgentVote.agent_id,
            AgentVote.agent_name,
            func.count(AgentVote.id).label('total_votes'),
            func.avg(AgentVote.rating).label('average_rating')
        ).filter(
            AgentVote.debate_id == debate_id
        ).group_by(
            AgentVote.agent_id,
            AgentVote.agent_name
        ).order_by(
            desc('average_rating'),
            desc('total_votes')
        ).all()
        
        # Build rankings
        rankings = []
        for rank, stats in enumerate(agent_stats, start=1):
            rankings.append(AgentRankingResponse(
                agent_id=stats.agent_id,
                agent_name=stats.agent_name,
                total_votes=stats.total_votes,
                average_rating=float(stats.average_rating or 0.0),
                rank=rank
            ))
        
        return rankings
    
    # ==================== Side Selection ====================
    
    async def select_side(
        self, 
        debate_id: str, 
        user_id: str, 
        request: SideSelectionRequest
    ) -> SideSelectionResponse:
        """
        Select or switch to a side in the debate.
        Tracks side switching frequency.
        """
        existing_selection = self.db.query(SideSelection).filter(
            SideSelection.debate_id == debate_id,
            SideSelection.user_id == user_id
        ).first()
        
        if existing_selection:
            # User is switching sides
            if existing_selection.side != request.side:
                existing_selection.side = request.side
                existing_selection.side_name = request.side_name
                existing_selection.confidence_level = request.confidence_level
                existing_selection.selection_count += 1
                existing_selection.last_switched_at = datetime.now(timezone.utc)
                existing_selection.updated_at = datetime.now(timezone.utc)
                self.db.commit()
                self.db.refresh(existing_selection)
                
                # Update engagement metrics
                await self._update_engagement_metrics(debate_id, user_id, side_switches_delta=1)
            else:
                # Just updating confidence level
                existing_selection.confidence_level = request.confidence_level
                existing_selection.updated_at = datetime.now(timezone.utc)
                self.db.commit()
                self.db.refresh(existing_selection)
            
            selection = existing_selection
        else:
            # New side selection
            selection = SideSelection(
                debate_id=debate_id,
                user_id=user_id,
                side=request.side,
                side_name=request.side_name,
                confidence_level=request.confidence_level,
                selection_count=1
            )
            self.db.add(selection)
            self.db.commit()
            self.db.refresh(selection)
        
        return SideSelectionResponse(**selection.to_dict())
    
    async def get_side_distribution(self, debate_id: str) -> List[SideDistributionResponse]:
        """Get distribution of users across debate sides"""
        side_counts = self.db.query(
            SideSelection.side,
            SideSelection.side_name,
            func.count(SideSelection.id).label('user_count')
        ).filter(
            SideSelection.debate_id == debate_id
        ).group_by(
            SideSelection.side,
            SideSelection.side_name
        ).all()
        
        total_users = sum(count.user_count for count in side_counts)
        
        distribution = []
        for side_data in side_counts:
            percentage = (side_data.user_count / total_users * 100) if total_users > 0 else 0
            distribution.append(SideDistributionResponse(
                side=side_data.side,
                side_name=side_data.side_name,
                user_count=side_data.user_count,
                percentage=round(percentage, 2)
            ))
        
        return distribution
    
    # ==================== Reactions ====================
    
    async def add_reaction(
        self, 
        debate_id: str, 
        user_id: str, 
        request: ReactionRequest
    ) -> ReactionResponse:
        """Add emoji reaction to an argument"""
        # Map reaction type to emoji
        emoji_map = {
            "fire": "🔥",
            "hundred": "💯",
            "thinking": "🤔",
            "clap": "👏",
            "brain": "🧠",
            "heart": "❤️",
            "laugh": "😂",
            "surprised": "😮"
        }
        
        emoji = emoji_map.get(request.reaction_type.value, "👍")
        
        # Check if user already reacted with this type on this argument
        existing = self.db.query(Reaction).filter(
            Reaction.turn_id == request.turn_id,
            Reaction.user_id == user_id,
            Reaction.reaction_type == request.reaction_type.value
        ).first()
        
        if existing:
            # Already reacted, return existing
            return ReactionResponse(**existing.to_dict())
        
        # Create new reaction
        reaction = Reaction(
            debate_id=debate_id,
            turn_id=request.turn_id,
            user_id=user_id,
            reaction_type=request.reaction_type.value,
            emoji=emoji
        )
        self.db.add(reaction)
        self.db.commit()
        self.db.refresh(reaction)
        
        # Update engagement metrics
        await self._update_engagement_metrics(debate_id, user_id, reactions_added_delta=1)
        
        return ReactionResponse(**reaction.to_dict())
    
    async def remove_reaction(self, user_id: str, turn_id: str, reaction_type: str) -> bool:
        """Remove a user's reaction from an argument"""
        reaction = self.db.query(Reaction).filter(
            Reaction.turn_id == turn_id,
            Reaction.user_id == user_id,
            Reaction.reaction_type == reaction_type
        ).first()
        
        if reaction:
            debate_id = reaction.debate_id
            self.db.delete(reaction)
            self.db.commit()
            
            # Update engagement metrics
            await self._update_engagement_metrics(debate_id, user_id, reactions_added_delta=-1)
            return True
        
        return False
    
    async def get_reaction_summary(self, turn_id: str) -> ReactionSummaryResponse:
        """Get summary of all reactions on an argument"""
        reactions = self.db.query(
            Reaction.reaction_type,
            func.count(Reaction.id).label('count')
        ).filter(
            Reaction.turn_id == turn_id
        ).group_by(
            Reaction.reaction_type
        ).all()
        
        reaction_counts = {r.reaction_type: r.count for r in reactions}
        total_reactions = sum(reaction_counts.values())
        
        return ReactionSummaryResponse(
            turn_id=turn_id,
            reactions=reaction_counts,
            total_reactions=total_reactions
        )
    
    # ==================== Bookmarks ====================
    
    async def add_bookmark(
        self, 
        debate_id: str, 
        user_id: str, 
        request: BookmarkRequest
    ) -> BookmarkResponse:
        """Bookmark/highlight an argument"""
        # Check if already bookmarked
        existing = self.db.query(ArgumentBookmark).filter(
            ArgumentBookmark.turn_id == request.turn_id,
            ArgumentBookmark.user_id == user_id
        ).first()
        
        if existing:
            # Update existing bookmark
            existing.note = request.note
            existing.is_public = request.is_public
            self.db.commit()
            self.db.refresh(existing)
            return BookmarkResponse(**existing.to_dict())
        
        # Create new bookmark
        bookmark = ArgumentBookmark(
            debate_id=debate_id,
            turn_id=request.turn_id,
            user_id=user_id,
            note=request.note,
            is_public=request.is_public
        )
        self.db.add(bookmark)
        self.db.commit()
        self.db.refresh(bookmark)
        
        # Update engagement metrics
        await self._update_engagement_metrics(debate_id, user_id, bookmarks_created_delta=1)
        
        return BookmarkResponse(**bookmark.to_dict())
    
    async def remove_bookmark(self, user_id: str, turn_id: str) -> bool:
        """Remove a bookmark"""
        bookmark = self.db.query(ArgumentBookmark).filter(
            ArgumentBookmark.turn_id == turn_id,
            ArgumentBookmark.user_id == user_id
        ).first()
        
        if bookmark:
            debate_id = bookmark.debate_id
            self.db.delete(bookmark)
            self.db.commit()
            
            # Update engagement metrics
            await self._update_engagement_metrics(debate_id, user_id, bookmarks_created_delta=-1)
            return True
        
        return False
    
    async def get_user_bookmarks(self, user_id: str, debate_id: Optional[str] = None) -> List[BookmarkResponse]:
        """Get user's bookmarks, optionally filtered by debate"""
        query = self.db.query(ArgumentBookmark).filter(ArgumentBookmark.user_id == user_id)
        
        if debate_id:
            query = query.filter(ArgumentBookmark.debate_id == debate_id)
        
        bookmarks = query.all()
        return [BookmarkResponse(**b.to_dict()) for b in bookmarks]
    
    # ==================== Engagement Metrics ====================
    
    async def _update_engagement_metrics(
        self,
        debate_id: str,
        user_id: str,
        votes_cast_delta: int = 0,
        reactions_added_delta: int = 0,
        bookmarks_created_delta: int = 0,
        side_switches_delta: int = 0,
        time_spent_delta: int = 0
    ):
        """Update user's engagement metrics for a debate"""
        metrics = self.db.query(EngagementMetrics).filter(
            EngagementMetrics.debate_id == debate_id,
            EngagementMetrics.user_id == user_id
        ).first()
        
        now = datetime.now(timezone.utc)
        
        if not metrics:
            # Create new metrics record
            metrics = EngagementMetrics(
                debate_id=debate_id,
                user_id=user_id,
                votes_cast=max(0, votes_cast_delta),
                reactions_added=max(0, reactions_added_delta),
                bookmarks_created=max(0, bookmarks_created_delta),
                side_switches=max(0, side_switches_delta),
                time_spent_seconds=max(0, time_spent_delta),
                first_interaction_at=now,
                last_interaction_at=now
            )
            self.db.add(metrics)
        else:
            # Update existing metrics
            metrics.votes_cast = max(0, metrics.votes_cast + votes_cast_delta)
            metrics.reactions_added = max(0, metrics.reactions_added + reactions_added_delta)
            metrics.bookmarks_created = max(0, metrics.bookmarks_created + bookmarks_created_delta)
            metrics.side_switches = max(0, metrics.side_switches + side_switches_delta)
            metrics.time_spent_seconds = max(0, metrics.time_spent_seconds + time_spent_delta)
            metrics.last_interaction_at = now
            metrics.updated_at = now
        
        # Calculate engagement score
        metrics.engagement_score = self._calculate_engagement_score(metrics)
        
        self.db.commit()
    
    def _calculate_engagement_score(self, metrics: EngagementMetrics) -> float:
        """Calculate overall engagement score (0-100)"""
        score = 0.0
        
        # Weight different actions
        score += metrics.votes_cast * 2  # Votes are important
        score += metrics.reactions_added * 1  # Reactions show engagement
        score += metrics.bookmarks_created * 3  # Bookmarks show deep interest
        score += metrics.side_switches * 1.5  # Side switching shows deliberation
        score += (metrics.time_spent_seconds / 60) * 0.5  # Time spent (per minute)
        
        # Cap at 100
        return min(100.0, score)
    
    async def get_engagement_metrics(self, debate_id: str, user_id: str) -> Optional[EngagementMetricsResponse]:
        """Get user's engagement metrics for a debate"""
        metrics = self.db.query(EngagementMetrics).filter(
            EngagementMetrics.debate_id == debate_id,
            EngagementMetrics.user_id == user_id
        ).first()
        
        if metrics:
            return EngagementMetricsResponse(**metrics.to_dict())
        return None
    
    # ==================== Vote Aggregation ====================
    
    async def _update_vote_aggregation(
        self,
        debate_id: str,
        turn_id: Optional[str] = None,
        agent_id: Optional[str] = None
    ):
        """Update cached vote aggregation"""
        # Find or create aggregation record
        aggregation = self.db.query(VoteAggregation).filter(
            VoteAggregation.debate_id == debate_id,
            VoteAggregation.turn_id == turn_id,
            VoteAggregation.agent_id == agent_id
        ).first()
        
        if turn_id:
            # Aggregate argument votes
            votes = self.db.query(ArgumentVote).filter(
                ArgumentVote.debate_id == debate_id,
                ArgumentVote.turn_id == turn_id
            ).all()
            
            total_votes = len(votes)
            upvotes = sum(1 for v in votes if v.vote_value == 1 and v.vote_type == "upvote")
            downvotes = sum(1 for v in votes if v.vote_value == -1 and v.vote_type == "downvote")
            
            # Calculate average rating (for star ratings)
            star_votes = [v.vote_value for v in votes if v.vote_type == "star_rating"]
            average_rating = sum(star_votes) / len(star_votes) if star_votes else 0.0
            
        elif agent_id:
            # Aggregate agent votes
            votes = self.db.query(AgentVote).filter(
                AgentVote.debate_id == debate_id,
                AgentVote.agent_id == agent_id
            ).all()
            
            total_votes = len(votes)
            upvotes = 0
            downvotes = 0
            average_rating = sum(v.rating for v in votes) / len(votes) if votes else 0.0
        else:
            # Debate-level aggregation
            total_votes = self.db.query(func.count(ArgumentVote.id)).filter(
                ArgumentVote.debate_id == debate_id
            ).scalar() or 0
            upvotes = 0
            downvotes = 0
            average_rating = 0.0
        
        if not aggregation:
            aggregation = VoteAggregation(
                debate_id=debate_id,
                turn_id=turn_id,
                agent_id=agent_id,
                total_votes=total_votes,
                upvotes=upvotes,
                downvotes=downvotes,
                average_rating=average_rating
            )
            self.db.add(aggregation)
        else:
            aggregation.total_votes = total_votes
            aggregation.upvotes = upvotes
            aggregation.downvotes = downvotes
            aggregation.average_rating = average_rating
            aggregation.last_updated = datetime.now(timezone.utc)
        
        self.db.commit()
    
    async def get_vote_aggregation(
        self,
        debate_id: str,
        turn_id: Optional[str] = None,
        agent_id: Optional[str] = None
    ) -> Optional[VoteAggregationResponse]:
        """Get cached vote aggregation"""
        aggregation = self.db.query(VoteAggregation).filter(
            VoteAggregation.debate_id == debate_id,
            VoteAggregation.turn_id == turn_id,
            VoteAggregation.agent_id == agent_id
        ).first()
        
        if aggregation:
            return VoteAggregationResponse(**aggregation.to_dict())
        return None
    
    # ==================== Debate Summary ====================
    
    async def generate_debate_summary(self, debate_id: str) -> DebateSummaryResponse:
        """
        Generate comprehensive debate summary with winner declaration.
        Called after debate completion.
        """
        # Get side distribution
        side_dist = await self.get_side_distribution(debate_id)
        side_distribution_dict = {s.side: s.user_count for s in side_dist}
        
        # Determine winning side
        winning_side = None
        is_tie = False
        if side_dist:
            max_count = max(s.user_count for s in side_dist)
            winners = [s for s in side_dist if s.user_count == max_count]
            if len(winners) == 1:
                winning_side = winners[0].side
            else:
                is_tie = True
        
        # Get agent rankings
        agent_rankings = await self.get_agent_rankings(debate_id)
        winning_agent = agent_rankings[0] if agent_rankings else None
        
        # Find best argument (highest voted)
        best_argument = self.db.query(
            VoteAggregation.turn_id,
            VoteAggregation.total_votes,
            VoteAggregation.average_rating
        ).filter(
            VoteAggregation.debate_id == debate_id,
            VoteAggregation.turn_id.isnot(None)
        ).order_by(
            desc(VoteAggregation.average_rating),
            desc(VoteAggregation.total_votes)
        ).first()
        
        # Get participation statistics
        total_participants = self.db.query(func.count(func.distinct(EngagementMetrics.user_id))).filter(
            EngagementMetrics.debate_id == debate_id
        ).scalar() or 0
        
        total_votes = self.db.query(func.count(ArgumentVote.id)).filter(
            ArgumentVote.debate_id == debate_id
        ).scalar() or 0
        
        total_reactions = self.db.query(func.count(Reaction.id)).filter(
            Reaction.debate_id == debate_id
        ).scalar() or 0
        
        avg_engagement = self.db.query(func.avg(EngagementMetrics.engagement_score)).filter(
            EngagementMetrics.debate_id == debate_id
        ).scalar() or 0.0
        
        # Generate summary text
        summary_text = self._generate_summary_text(
            winning_side, is_tie, winning_agent, side_dist, total_participants, total_votes
        )
        
        justification = self._generate_justification(
            winning_side, is_tie, winning_agent, side_dist
        )
        
        # Create or update summary
        summary = self.db.query(DebateSummary).filter(
            DebateSummary.debate_id == debate_id
        ).first()
        
        summary_data = {
            "debate_id": debate_id,
            "winning_side": winning_side,
            "winning_agent_id": winning_agent.agent_id if winning_agent else None,
            "winning_agent_name": winning_agent.agent_name if winning_agent else None,
            "is_tie": is_tie,
            "best_argument_turn_id": best_argument.turn_id if best_argument else None,
            "best_argument_score": float(best_argument.average_rating) if best_argument else None,
            "total_participants": total_participants,
            "total_votes": total_votes,
            "total_reactions": total_reactions,
            "average_engagement_score": float(avg_engagement),
            "side_distribution": side_distribution_dict,
            "summary_text": summary_text,
            "justification": justification
        }
        
        if not summary:
            summary = DebateSummary(**summary_data)
            self.db.add(summary)
        else:
            for key, value in summary_data.items():
                if key != "debate_id":
                    setattr(summary, key, value)
            summary.generated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(summary)
        
        return DebateSummaryResponse(**summary.to_dict())
    
    def _generate_summary_text(
        self, 
        winning_side: Optional[str], 
        is_tie: bool,
        winning_agent: Optional[AgentRankingResponse],
        side_dist: List[SideDistributionResponse],
        total_participants: int,
        total_votes: int
    ) -> str:
        """Generate human-readable summary text"""
        if is_tie:
            summary = f"This debate ended in a tie with no clear winning side. "
        elif winning_side:
            winning_dist = next((s for s in side_dist if s.side == winning_side), None)
            if winning_dist:
                summary = f"The {winning_dist.side_name} position won with {winning_dist.percentage}% user support. "
        else:
            summary = "This debate had no side selections. "
        
        if winning_agent:
            summary += f"{winning_agent.agent_name} was voted the most persuasive agent with an average rating of {winning_agent.average_rating:.2f} stars. "
        
        summary += f"{total_participants} participants cast {total_votes} votes in total."
        
        return summary
    
    def _generate_justification(
        self,
        winning_side: Optional[str],
        is_tie: bool,
        winning_agent: Optional[AgentRankingResponse],
        side_dist: List[SideDistributionResponse]
    ) -> str:
        """Generate justification for the outcome"""
        if is_tie:
            return "Multiple sides received equal support from participants, resulting in no clear winner."
        
        if winning_side:
            winning_dist = next((s for s in side_dist if s.side == winning_side), None)
            if winning_dist:
                return f"The {winning_dist.side_name} position received the highest level of user support, with {winning_dist.user_count} participants selecting this side."
        
        return "Winner determined by user votes and engagement metrics."
    
    async def get_debate_summary(self, debate_id: str) -> Optional[DebateSummaryResponse]:
        """Get existing debate summary"""
        summary = self.db.query(DebateSummary).filter(
            DebateSummary.debate_id == debate_id
        ).first()
        
        if summary:
            return DebateSummaryResponse(**summary.to_dict())
        return None
    
    # ==================== Engagement Dashboard ====================
    
    async def get_engagement_dashboard(self, debate_id: str) -> EngagementDashboardResponse:
        """Get live engagement dashboard data"""
        # Count active viewers (interacted in last 5 minutes)
        five_minutes_ago = datetime.now(timezone.utc) - timedelta(minutes=5)
        active_viewers = self.db.query(func.count(func.distinct(EngagementMetrics.user_id))).filter(
            EngagementMetrics.debate_id == debate_id,
            EngagementMetrics.last_interaction_at >= five_minutes_ago
        ).scalar() or 0
        
        # Total participants
        total_participants = self.db.query(func.count(func.distinct(EngagementMetrics.user_id))).filter(
            EngagementMetrics.debate_id == debate_id
        ).scalar() or 0
        
        # Participation rate (percentage who voted)
        voters_count = self.db.query(func.count(func.distinct(ArgumentVote.user_id))).filter(
            ArgumentVote.debate_id == debate_id
        ).scalar() or 0
        
        participation_rate = (voters_count / total_participants * 100) if total_participants > 0 else 0
        
        # Side distribution
        side_distribution = await self.get_side_distribution(debate_id)
        
        # Agent rankings
        agent_rankings = await self.get_agent_rankings(debate_id)
        
        # Most voted argument
        most_voted = self.db.query(VoteAggregation.turn_id).filter(
            VoteAggregation.debate_id == debate_id,
            VoteAggregation.turn_id.isnot(None)
        ).order_by(desc(VoteAggregation.total_votes)).first()
        
        # Most reacted argument
        most_reacted = self.db.query(
            Reaction.turn_id,
            func.count(Reaction.id).label('count')
        ).filter(
            Reaction.debate_id == debate_id
        ).group_by(Reaction.turn_id).order_by(desc('count')).first()
        
        return EngagementDashboardResponse(
            debate_id=debate_id,
            active_viewers=active_viewers,
            total_participants=total_participants,
            participation_rate=round(participation_rate, 2),
            side_distribution=side_distribution,
            agent_rankings=agent_rankings,
            most_voted_argument_id=most_voted.turn_id if most_voted else None,
            most_reacted_argument_id=most_reacted.turn_id if most_reacted else None,
            engagement_timeline=[]  # TODO: Implement timeline tracking
        )
