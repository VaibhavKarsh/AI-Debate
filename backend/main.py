import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.config import settings
from database.db import init_db, check_db_connection
from services.ollama_service import get_ollama_service, close_ollama_service
from api.routes import router as debate_router
from api.tournament_routes import router as tournament_router
from api.websocket_routes import router as websocket_router
from api.notification_routes import router as notification_router
from api.engagement_routes import router as engagement_router

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown."""
    logger.info("Starting Debate API...")
    
    try:
        init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    
    # Check database connection
    try:
        if check_db_connection():
            logger.info("Database connection verified")
        else:
            logger.warning("Database connection check failed")
    except Exception as e:
        logger.error(f"Database connection error: {e}")
    
    # Initialize Ollama service (skip during tests/CI to avoid blocking external calls)
    if os.getenv("PYTEST_CURRENT_TEST") or os.getenv("TESTING") or os.getenv("CI"):
        logger.info("Test/CI environment detected - skipping Ollama service initialization")
    else:
        try:
            ollama_service = await get_ollama_service()
            # guard external calls with internal timeouts handled by the service
            if await ollama_service.check_health():
                logger.info("Ollama service connected")
                models = await ollama_service.list_models()
                logger.info(f"Available models: {models}")
            else:
                logger.warning("Ollama service not available")
        except Exception as e:
            logger.error(f"Ollama service error: {e}")
    
    logger.info("Startup complete")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Debate API...")
    
    try:
        await close_ollama_service()
        logger.info("Ollama service closed")
    except Exception as e:
        logger.error(f"Error closing Ollama service: {e}")
    
    logger.info("Shutdown complete")


# ============================================================================
# APPLICATION SETUP
# ============================================================================

app = FastAPI(
    title="Debate API",
    description="AI-powered debate platform API",
    version="1.0.0",
    lifespan=lifespan,
)


# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": str(exc) if settings.DEBUG else "An error occurred",
        },
    )


# ============================================================================
# ROUTES
# ============================================================================

# Include debate routes
app.include_router(debate_router)

# Include tournament routes
app.include_router(tournament_router)

# Include WebSocket routes
app.include_router(websocket_router)

# Include Notification routes
app.include_router(notification_router)

# Include Engagement routes (Phase 5)
app.include_router(engagement_router)


# Root endpoint
@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "name": "Debate API",
        "version": "1.0.0",
        "docs": "/docs",
        "openapi": "/openapi.json",
    }


@app.get("/status")
async def status():
    """API status endpoint"""
    return {
        "status": "running",
        "environment": settings.ENVIRONMENT,
        "debug": settings.DEBUG,
        "ollama_url": settings.OLLAMA_BASE_URL,
        "database_url": "configured",
    }


@app.get("/api/health")
async def api_health():
    """API health check endpoint"""
    return {
        "status": "healthy",
        "service": "debate-api",
        "version": "1.0.0",
    }


# ============================================================================
# APPLICATION ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,  # Disable reload to avoid subprocess issues with venv
        log_level="info",
        ws="none",  # Disable websocket protocol to avoid dependency issues
    )
