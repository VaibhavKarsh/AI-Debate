"""
User management API endpoints for Phase 2.
Handles user profiles, statistics, and social features.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List
from core.models import UserResponse, UserProfileResponse, UserStatisticsResponse
from database.db import get_db
from database.user_models import (
    User, UserProfile, UserStatistics, Bookmark, Comment, Follow, DebateTemplate
)
from services.auth_service import AuthService


# Create router
users_router = APIRouter(prefix="/api/users", tags=["Users"])


def get_current_user(db: Session = Depends(get_db)):
    """Placeholder - will be imported from auth_routes"""
    # This will be injected as a dependency in the main app
    pass


@users_router.get("/{username}", response_model=UserResponse)
async def get_user_by_username(username: str, db: Session = Depends(get_db)):
    """
    Get user information by username.
    """
    user = AuthService.get_user_by_username(db, username)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return UserResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        avatar_url=user.avatar_url,
        created_at=user.created_at
    )


@users_router.get("/{user_id}/profile", response_model=UserProfileResponse)
async def get_user_profile(user_id: str, db: Session = Depends(get_db)):
    """
    Get user's profile information.
    """
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found"
        )
    
    return UserProfileResponse(
        user_id=profile.user_id,
        bio=profile.bio,
        location=profile.location,
        website=profile.website,
        theme=profile.theme,
        language=profile.language
    )


@users_router.put("/{user_id}/profile", response_model=UserProfileResponse)
async def update_user_profile(
    user_id: str,
    profile_update: UserProfileResponse,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update user's profile information.
    Only the user can update their own profile.
    """
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own profile"
        )
    
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found"
        )
    
    # Update fields
    if profile_update.bio is not None:
        profile.bio = profile_update.bio
    if profile_update.location is not None:
        profile.location = profile_update.location
    if profile_update.website is not None:
        profile.website = profile_update.website
    if profile_update.theme is not None:
        profile.theme = profile_update.theme
    if profile_update.language is not None:
        profile.language = profile_update.language
    
    db.commit()
    db.refresh(profile)
    
    return UserProfileResponse(
        user_id=profile.user_id,
        bio=profile.bio,
        location=profile.location,
        website=profile.website,
        theme=profile.theme,
        language=profile.language
    )


@users_router.get("/{user_id}/statistics", response_model=UserStatisticsResponse)
async def get_user_statistics(user_id: str, db: Session = Depends(get_db)):
    """
    Get user's statistics and performance metrics.
    """
    stats = db.query(UserStatistics).filter(UserStatistics.user_id == user_id).first()
    
    if not stats:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User statistics not found"
        )
    
    return UserStatisticsResponse(
        debates_created=stats.debates_created,
        debates_participated=stats.debates_participated,
        total_votes_cast=stats.total_votes_cast,
        total_votes_received=stats.total_votes_received,
        average_rating=stats.average_rating,
        total_comments=stats.total_comments,
        total_bookmarks=stats.total_bookmarks,
        followers_count=stats.followers_count,
        following_count=stats.following_count
    )


@users_router.post("/{user_id}/follow")
async def follow_user(
    user_id: str,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Follow a user.
    """
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot follow yourself"
        )
    
    target_user = AuthService.get_user_by_id(db, user_id)
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if already following
    existing = db.query(Follow).filter(
        (Follow.follower_id == current_user.id) &
        (Follow.following_id == user_id)
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already following this user"
        )
    
    # Add follow relationship
    follow = Follow(follower_id=current_user.id, following_id=user_id)
    db.add(follow)
    
    # Update statistics
    target_stats = db.query(UserStatistics).filter(UserStatistics.user_id == user_id).first()
    if target_stats:
        target_stats.followers_count += 1
    
    current_stats = db.query(UserStatistics).filter(UserStatistics.user_id == current_user.id).first()
    if current_stats:
        current_stats.following_count += 1
    
    db.commit()
    
    return {"message": f"Now following {target_user.username}"}


@users_router.delete("/{user_id}/follow")
async def unfollow_user(
    user_id: str,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Unfollow a user.
    """
    follow = db.query(Follow).filter(
        (Follow.follower_id == current_user.id) &
        (Follow.following_id == user_id)
    ).first()
    
    if not follow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not following this user"
        )
    
    # Remove follow relationship
    db.delete(follow)
    
    # Update statistics
    target_stats = db.query(UserStatistics).filter(UserStatistics.user_id == user_id).first()
    if target_stats and target_stats.followers_count > 0:
        target_stats.followers_count -= 1
    
    current_stats = db.query(UserStatistics).filter(UserStatistics.user_id == current_user.id).first()
    if current_stats and current_stats.following_count > 0:
        current_stats.following_count -= 1
    
    db.commit()
    
    return {"message": "Unfollowed user"}


@users_router.get("/{user_id}/followers", response_model=List[UserResponse])
async def get_followers(user_id: str, skip: int = Query(0, ge=0), limit: int = Query(10, ge=1, le=100), db: Session = Depends(get_db)):
    """
    Get list of followers for a user.
    """
    follows = db.query(Follow).filter(
        Follow.following_id == user_id
    ).offset(skip).limit(limit).all()
    
    result = []
    for follow in follows:
        user = follow.follower
        result.append(UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            avatar_url=user.avatar_url,
            created_at=user.created_at
        ))
    
    return result


@users_router.get("/{user_id}/following", response_model=List[UserResponse])
async def get_following(user_id: str, skip: int = Query(0, ge=0), limit: int = Query(10, ge=1, le=100), db: Session = Depends(get_db)):
    """
    Get list of users that a user is following.
    """
    follows = db.query(Follow).filter(
        Follow.follower_id == user_id
    ).offset(skip).limit(limit).all()
    
    result = []
    for follow in follows:
        user = follow.following
        result.append(UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            avatar_url=user.avatar_url,
            created_at=user.created_at
        ))
    
    return result


@users_router.post("/{user_id}/bookmark/{debate_id}")
async def bookmark_debate(
    user_id: str,
    debate_id: str,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Bookmark a debate.
    """
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only bookmark for yourself"
        )
    
    # Check if already bookmarked
    existing = db.query(Bookmark).filter(
        (Bookmark.user_id == user_id) &
        (Bookmark.debate_id == debate_id)
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debate already bookmarked"
        )
    
    # Add bookmark
    bookmark = Bookmark(user_id=user_id, debate_id=debate_id)
    db.add(bookmark)
    
    # Update statistics
    stats = db.query(UserStatistics).filter(UserStatistics.user_id == user_id).first()
    if stats:
        stats.total_bookmarks += 1
    
    db.commit()
    
    return {"message": "Debate bookmarked"}


@users_router.delete("/{user_id}/bookmark/{debate_id}")
async def remove_bookmark(
    user_id: str,
    debate_id: str,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Remove a bookmark from a debate.
    """
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own bookmarks"
        )
    
    bookmark = db.query(Bookmark).filter(
        (Bookmark.user_id == user_id) &
        (Bookmark.debate_id == debate_id)
    ).first()
    
    if not bookmark:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found"
        )
    
    # Remove bookmark
    db.delete(bookmark)
    
    # Update statistics
    stats = db.query(UserStatistics).filter(UserStatistics.user_id == user_id).first()
    if stats and stats.total_bookmarks > 0:
        stats.total_bookmarks -= 1
    
    db.commit()
    
    return {"message": "Bookmark removed"}
