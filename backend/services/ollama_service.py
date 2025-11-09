"""
Ollama service for interacting with local LLM models.
Handles model inference, streaming, and error handling.
"""

import httpx
import json
import logging
from typing import AsyncGenerator, Optional
from core.config import settings

logger = logging.getLogger(__name__)


class OllamaService:
    """
    Service for interacting with Ollama local LLM.
    Provides methods for generating responses and streaming outputs.
    """
    
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.default_model = settings.DEFAULT_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT
        self.client = None
        
    async def initialize(self):
        """Initialize HTTP client"""
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout)
        logger.info(f"Ollama service initialized at {self.base_url}")
    
    async def close(self):
        """Close HTTP client"""
        if self.client:
            await self.client.aclose()
            logger.info("Ollama service closed")
    
    async def check_health(self) -> bool:
        """
        Check if Ollama service is running.
        Returns True if accessible, False otherwise.
        """
        try:
            response = await self.client.get("/api/tags")
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False
    
    async def list_models(self) -> list[str]:
        """
        List available models on Ollama.
        Returns list of model names.
        """
        try:
            response = await self.client.get("/api/tags")
            data = response.json()
            if "models" in data:
                return [model["name"] for model in data["models"]]
            return []
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []
    
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: float = 0.8,
        top_p: float = 0.95,
    ) -> str:
        """
        Generate response from model (non-streaming).
        
        Args:
            prompt: Input prompt
            model: Model name (uses default if not specified)
            system: System message for context
            temperature: Controls randomness (0.0-1.0)
            top_p: Nucleus sampling parameter
            
        Returns:
            Generated response text
        """
        model = model or self.default_model
        
        try:
            payload = {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "temperature": temperature,
                "top_p": top_p,
            }
            
            if system:
                payload["system"] = system
            
            logger.debug(f"Generating with model {model}")
            
            response = await self.client.post("/api/generate", json=payload)
            response.raise_for_status()
            
            data = response.json()
            return data.get("response", "").strip()
            
        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling Ollama: {e}")
            raise
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            raise
    
    async def generate_stream(
        self,
        prompt: str,
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: float = 0.8,
        top_p: float = 0.95,
    ) -> AsyncGenerator[str, None]:
        """
        Generate response from model with streaming.
        Yields text chunks as they're generated.
        
        Args:
            prompt: Input prompt
            model: Model name (uses default if not specified)
            system: System message for context
            temperature: Controls randomness (0.0-1.0)
            top_p: Nucleus sampling parameter
            
        Yields:
            Text chunks from the response
        """
        model = model or self.default_model
        
        try:
            payload = {
                "model": model,
                "prompt": prompt,
                "stream": True,
                "temperature": temperature,
                "top_p": top_p,
            }
            
            if system:
                payload["system"] = system
            
            logger.debug(f"Streaming with model {model}")
            
            async with self.client.stream("POST", "/api/generate", json=payload) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line:
                        try:
                            data = json.loads(line)
                            chunk = data.get("response", "")
                            if chunk:
                                yield chunk
                        except json.JSONDecodeError:
                            logger.warning(f"Failed to decode JSON: {line}")
                            continue
                
        except httpx.HTTPError as e:
            logger.error(f"HTTP error in streaming: {e}")
            raise
        except Exception as e:
            logger.error(f"Error in streaming response: {e}")
            raise
    
    async def chat(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        temperature: float = 0.8,
        top_p: float = 0.95,
    ) -> str:
        """
        Chat interface (future enhancement).
        Requires newer Ollama versions with chat API.
        
        Args:
            messages: List of message dictionaries
            model: Model name
            temperature: Controls randomness
            top_p: Nucleus sampling parameter
            
        Returns:
            Response text
        """
        model = model or self.default_model
        
        try:
            payload = {
                "model": model,
                "messages": messages,
                "stream": False,
                "temperature": temperature,
                "top_p": top_p,
            }
            
            response = await self.client.post("/api/chat", json=payload)
            response.raise_for_status()
            
            data = response.json()
            return data.get("message", {}).get("content", "").strip()
            
        except Exception as e:
            logger.error(f"Chat error: {e}")
            raise


# Global instance
_ollama_service: Optional[OllamaService] = None


async def get_ollama_service() -> OllamaService:
    """Get or create Ollama service instance"""
    global _ollama_service
    
    if _ollama_service is None:
        _ollama_service = OllamaService()
        await _ollama_service.initialize()
    
    return _ollama_service


async def close_ollama_service():
    """Close Ollama service"""
    global _ollama_service
    
    if _ollama_service:
        await _ollama_service.close()
        _ollama_service = None


# Helper functions for easy access
async def generate_response(
    prompt: str,
    model: Optional[str] = None,
    system: Optional[str] = None,
    **kwargs
) -> str:
    """Helper to generate non-streamed response"""
    service = await get_ollama_service()
    return await service.generate(prompt, model, system, **kwargs)


async def stream_response(
    prompt: str,
    model: Optional[str] = None,
    system: Optional[str] = None,
    **kwargs
) -> AsyncGenerator[str, None]:
    """Helper to stream response"""
    service = await get_ollama_service()
    async for chunk in service.generate_stream(prompt, model, system, **kwargs):
        yield chunk
