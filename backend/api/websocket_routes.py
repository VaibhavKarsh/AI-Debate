"""
WebSocket API Routes
Real-time debate communication endpoints.
"""

import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException
from typing import Optional
from services.realtime_service import RealTimeService
from api.auth_routes import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/ws", tags=["WebSockets"])


@router.websocket("/debate/{debate_id}/{user_id}")
async def websocket_debate_endpoint(
    debate_id: str,
    user_id: str,
    websocket: WebSocket,
    username: str = Query(...)
):
    """
    WebSocket endpoint for real-time debate communication.
    
    - **debate_id**: Debate ID to join
    - **user_id**: User ID
    - **username**: Username for display
    
    Example:
        ws://localhost:8000/api/v1/ws/debate/123/user456?username=johndoe
    """
    try:
        # Connect user
        connection_data = await RealTimeService.connect_user_to_debate(
            user_id, username, debate_id, websocket
        )
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "data": connection_data
        })
        
        logger.info(f"User {username} connected to debate {debate_id}")
        
        # Message listening loop
        while True:
            try:
                # Receive message
                data = await websocket.receive_json()
                
                # Process message
                response = await RealTimeService.process_incoming_message(
                    user_id, debate_id, data
                )
                
                # Send acknowledgment if needed
                if response:
                    await websocket.send_json(response)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error receiving message: {str(e)}")
                await websocket.send_json({
                    "type": "error",
                    "error_code": "MESSAGE_ERROR",
                    "error_message": str(e)
                })
                
    except WebSocketDisconnect:
        logger.info(f"User {user_id} disconnected from debate {debate_id}")
        # Notify other users
        await RealTimeService.disconnect_user_from_debate(
            user_id, username, debate_id
        )
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
        try:
            await websocket.close(code=1000, reason=str(e))
        except:
            pass


@router.get("/debates/active")
async def get_active_debates(
    current_user = Depends(get_current_user)
):
    """
    Get all currently active debates with real-time connections.
    
    Returns list of debates with active user counts.
    """
    try:
        debates = RealTimeService.get_active_debates()
        return {
            "status": "success",
            "data": debates,
            "count": len(debates)
        }
    except Exception as e:
        logger.error(f"Error getting active debates: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/debates/{debate_id}/users")
async def get_debate_active_users(
    debate_id: str,
    current_user = Depends(get_current_user)
):
    """
    Get active users in a specific debate.
    
    Returns list of users currently connected to the debate.
    """
    try:
        users = RealTimeService.get_debate_active_users(debate_id)
        return {
            "status": "success",
            "debate_id": debate_id,
            "users": users,
            "count": len(users)
        }
    except Exception as e:
        logger.error(f"Error getting debate users: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/debates/{debate_id}/history")
async def get_debate_message_history(
    debate_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user = Depends(get_current_user)
):
    """
    Get message history for a debate.
    
    - **debate_id**: Debate ID
    - **limit**: Number of messages to retrieve (1-200, default 50)
    """
    try:
        history = RealTimeService.get_debate_message_history(debate_id, limit)
        return {
            "status": "success",
            "debate_id": debate_id,
            "messages": history,
            "count": len(history)
        }
    except Exception as e:
        logger.error(f"Error getting message history: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/debates/{debate_id}/connections")
async def get_debate_connection_count(
    debate_id: str,
    current_user = Depends(get_current_user)
):
    """
    Get number of active connections in a debate.
    
    Returns the count of currently connected users.
    """
    try:
        count = RealTimeService.get_debate_connection_count(debate_id)
        return {
            "status": "success",
            "debate_id": debate_id,
            "connection_count": count
        }
    except Exception as e:
        logger.error(f"Error getting connection count: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_realtime_stats(
    current_user = Depends(get_current_user)
):
    """
    Get real-time connection statistics.
    
    Returns overall statistics about active connections and debates.
    """
    try:
        stats = RealTimeService.get_connection_stats()
        return {
            "status": "success",
            "data": stats
        }
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/debates/{debate_id}/broadcast")
async def broadcast_debate_update(
    debate_id: str,
    update_data: dict,
    current_user = Depends(get_current_user)
):
    """
    Broadcast a debate update to all connected users.
    
    Requires admin or moderator privileges.
    """
    try:
        await RealTimeService.broadcast_debate_update(debate_id, update_data)
        return {
            "status": "success",
            "debate_id": debate_id,
            "message": "Update broadcasted"
        }
    except Exception as e:
        logger.error(f"Error broadcasting update: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/debates/{debate_id}/round-change")
async def broadcast_round_change(
    debate_id: str,
    current_round: int,
    round_name: str,
    next_speaker: Optional[str] = None,
    current_user = Depends(get_current_user)
):
    """
    Broadcast a round change notification.
    
    Requires admin or moderator privileges.
    """
    try:
        await RealTimeService.broadcast_round_change(
            debate_id, current_round, round_name, next_speaker
        )
        return {
            "status": "success",
            "debate_id": debate_id,
            "current_round": current_round,
            "round_name": round_name
        }
    except Exception as e:
        logger.error(f"Error broadcasting round change: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/debates/{debate_id}/ended")
async def broadcast_debate_ended(
    debate_id: str,
    winner: Optional[str],
    final_votes_for: int,
    final_votes_against: int,
    current_user = Depends(get_current_user)
):
    """
    Broadcast debate ended notification.
    
    Requires admin or moderator privileges.
    """
    try:
        await RealTimeService.broadcast_debate_ended(
            debate_id, winner, final_votes_for, final_votes_against
        )
        return {
            "status": "success",
            "debate_id": debate_id,
            "winner": winner,
            "final_votes_for": final_votes_for,
            "final_votes_against": final_votes_against
        }
    except Exception as e:
        logger.error(f"Error broadcasting debate ended: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
