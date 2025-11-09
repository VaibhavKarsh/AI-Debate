"""
WebSocket Module
Real-time debate communication system.
"""

from websockets.manager import ConnectionManager, manager
from websockets.handlers import MessageHandler, handler, MessageType

__all__ = [
    "ConnectionManager",
    "manager",
    "MessageHandler",
    "handler",
    "MessageType",
]
