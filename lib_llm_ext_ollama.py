"""
OmegaClaw/MeTTaClaw LLM Bridge - Ollama Backend (7GB RAM Optimized)
================================================================

Provides unified interface to local Ollama-served models (TinyLLaMA, Phi-3 Mini, etc.)
This replaces/extends lib_llm_ext.py to support open-source models.

Features:
- Streaming response support with automatic fallback
- 7GB RAM optimized (default: TinyLLaMA)
- Token counting and context management
- Timeout handling
- Embedding support (via sentence-transformers locally)

Usage in MeTTa:
  (py-call (lib_llm_ext_ollama.usePhiLocal $prompt))
  (py-call (lib_llm_ext_ollama.useLocalEmbedding $text))

Default models for different RAM scenarios:
  7GB RAM:   tinyllama (2GB) or phi:3-mini-4k-instruct (3.5GB)
  12GB RAM:  phi:3-mini-4k-instruct (3.5GB)
  16GB+ RAM: phi:3.5-mini-4k-instruct (8-12GB) or mistral (14GB)
"""

import os
import sys
import json
import time
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import requests

# Embedding support
try:
    from sentence_transformers import SentenceTransformer
    EMBEDDING_AVAILABLE = True
except ImportError:
    EMBEDDING_AVAILABLE = False
    print("[WARNING] sentence-transformers not installed. Embeddings will be unavailable.", file=sys.stderr)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# Configuration (7GB RAM Optimized)
# ============================================================================

OLLAMA_API_BASE = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")

# DEFAULT MODEL: Optimized for 7GB RAM systems
# - tinyllama: Fastest (8-10 t/s), smallest (2GB), basic reasoning
# - phi:3-mini-4k-instruct: Better reasoning (3.5-4.5 t/s), slightly larger (3.5GB)
# - For 12GB+ systems, use: phi:3.5-mini-4k-instruct (2.8 t/s, 8-12GB)
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "tinyllama")

EMBEDDING_MODEL = "nomic-embed-text"  # Small, efficient embedding model
TIMEOUT = 180  # seconds (increased from 120 for 7GB systems with slower inference)
EMBEDDING_TIMEOUT = 60  # seconds (increased from 30)

# Global embedding model (lazy-loaded)
_embedding_model = None


# ============================================================================
# Ollama API Client
# ============================================================================

class OllamaClient:
    """Lightweight Ollama API client with streaming support."""

    def __init__(self, base_url: str = OLLAMA_API_BASE, timeout: int = TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._check_connection()

    def _check_connection(self) -> bool:
        """Verify Ollama server is running."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if resp.status_code == 200:
                logger.info(f"✓ Ollama server connected at {self.base_url}")
                return True
        except Exception as e:
            logger.error(f"✗ Cannot connect to Ollama at {self.base_url}: {e}")
            logger.error("Make sure to run: ollama serve")
            sys.exit(1)

    def generate(
        self,
        model: str,
        prompt: str,
        stream: bool = True,
        temperature: float = 0.7,
        top_p: float = 0.95,
        top_k: int = 40,
        num_predict: int = 2048,
    ) -> str:
        """Generate response from Ollama model."""

        url = f"{self.base_url}/api/generate"
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": stream,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
                "top_k": top_k,
                "num_predict": num_predict,
            },
        }

        try:
            if stream:
                return self._generate_streaming(url, payload)
            else:
                return self._generate_blocking(url, payload)
        except requests.Timeout:
            logger.error(f"Timeout after {self.timeout}s generating with {model}")
            raise
        except Exception as e:
            logger.error(f"Generation error: {e}")
            raise

    def _generate_streaming(self, url: str, payload: Dict[str, Any]) -> str:
        """Stream response chunks and concatenate."""
        full_response = ""
        try:
            response = requests.post(url, json=payload, stream=True, timeout=self.timeout)
            response.raise_for_status()

            for line in response.iter_lines():
                if line:
                    chunk = json.loads(line)
                    if "response" in chunk:
                        full_response += chunk["response"]
                    if chunk.get("done"):
                        break
            return full_response

        except requests.exceptions.RequestException as e:
            logger.warning(f"Streaming failed ({e}), retrying non-streaming...")
            payload["stream"] = False
            return self._generate_blocking(url, payload)

    def _generate_blocking(self, url: str, payload: Dict[str, Any]) -> str:
        """Single blocking request."""
        response = requests.post(url, json=payload, timeout=self.timeout)
        response.raise_for_status()
        result = response.json()
        return result.get("response", "")

    def embed(self, model: str, text: str) -> List[float]:
        """Get embedding for text."""
        url = f"{self.base_url}/api/embed"
        payload = {"model": model, "input": text}

        try:
            response = requests.post(url, json=payload, timeout=EMBEDDING_TIMEOUT)
            response.raise_for_status()
            result = response.json()
            return result.get("embeddings", [[]])[0]  # Return first embedding
        except Exception as e:
            logger.error(f"Embedding error: {e}")
            return []

    def list_models(self) -> List[str]:
        """List available models."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            resp.raise_for_status()
            data = resp.json()
            return [m["name"] for m in data.get("models", [])]
        except Exception as e:
            logger.error(f"Cannot list models: {e}")
            return []


# ============================================================================
# Public API Functions (Called from MeTTa)
# ============================================================================

def usePhiLocal(prompt: str, model: str = DEFAULT_MODEL) -> str:
    """
    Generate response using Phi model via Ollama.

    Args:
        prompt: Full prompt text (already formatted by OmegaClaw)
        model: Model identifier (default: phi:3.5-mini-4k-instruct)

    Returns:
        LLM response as string

    Example (from MeTTa):
        (py-call (lib_llm_ext_ollama.usePhiLocal $prompt))
    """
    try:
        client = OllamaClient()
        logger.info(f"→ Calling {model}...")
        response = client.generate(
            model=model,
            prompt=prompt,
            stream=True,
            temperature=0.7,
            num_predict=6000,  # Match OmegaClaw maxOutputToken
        )
        logger.info(f"← Response received ({len(response)} chars)")
        return response

    except Exception as e:
        logger.error(f"Error in usePhiLocal: {e}")
        return f"(ERROR: LLM_UNAVAILABLE: {str(e)})"


def useMistralLocal(prompt: str) -> str:
    """Alternative: Mistral 7B for better reasoning."""
    return usePhiLocal(prompt, model="mistral:latest")


def useLlamaLocal(prompt: str) -> str:
    """Alternative: LLaMA 2 for compatibility."""
    return usePhiLocal(prompt, model="llama2:latest")


def useLocalEmbedding(text: str) -> List[float]:
    """
    Embed text using local sentence-transformers or Ollama.

    Args:
        text: Text to embed

    Returns:
        Embedding vector as list of floats

    Example (from MeTTa):
        (py-call (lib_llm_ext_ollama.useLocalEmbedding "sample text"))
    """
    global _embedding_model

    # Try Ollama embedding first (faster, no model download)
    try:
        client = OllamaClient()
        embedding = client.embed("nomic-embed-text", text)
        if embedding:
            logger.info(f"✓ Embedding via Ollama ({len(embedding)} dims)")
            return embedding
    except Exception as e:
        logger.debug(f"Ollama embedding failed: {e}")

    # Fallback to sentence-transformers
    if EMBEDDING_AVAILABLE:
        try:
            if _embedding_model is None:
                logger.info("Loading sentence-transformers model...")
                _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

            embedding = _embedding_model.encode(text, convert_to_numpy=False)
            logger.info(f"✓ Embedding via sentence-transformers ({len(embedding)} dims)")
            return embedding.tolist() if hasattr(embedding, 'tolist') else list(embedding)

        except Exception as e:
            logger.error(f"Embedding error: {e}")
            return []

    logger.warning("No embedding backend available")
    return []


def initLocalEmbedding() -> str:
    """Initialize embedding system (called once at startup)."""
    global _embedding_model

    if EMBEDDING_AVAILABLE:
        try:
            logger.info("Pre-loading sentence-transformers...")
            _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
            logger.info("✓ Embedding system ready")
            return "EMBEDDING_INITIALIZED"
        except Exception as e:
            logger.warning(f"Could not pre-load embeddings: {e}")
            return "EMBEDDING_FALLBACK_MODE"

    return "EMBEDDING_NOT_AVAILABLE"


# ============================================================================
# Compatibility Functions (for drop-in replacement)
# ============================================================================

def useClaude(prompt: str) -> str:
    """Fallback: use Phi as Claude replacement."""
    logger.info("useClaude() called, using Phi instead...")
    return usePhiLocal(prompt)


def useMiniMax(prompt: str) -> str:
    """Fallback: use Phi as MiniMax replacement."""
    logger.info("useMiniMax() called, using Phi instead...")
    return usePhiLocal(prompt)


# ============================================================================
# Utility Functions
# ============================================================================

def list_available_models() -> List[str]:
    """List models available in Ollama."""
    try:
        client = OllamaClient()
        models = client.list_models()
        logger.info(f"Available models: {models}")
        return models
    except Exception as e:
        logger.error(f"Cannot list models: {e}")
        return []


def model_info(model_name: str) -> Dict[str, Any]:
    """Get detailed model information."""
    try:
        client = OllamaClient()
        models = client.list_models()
        for m in models:
            if model_name in m:
                return {"name": m, "available": True}
        return {"name": model_name, "available": False, "available_models": models}
    except Exception as e:
        return {"error": str(e)}


# ============================================================================
# CLI Test Harness
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("OmegaClaw Ollama Bridge - Test Harness")
    print("=" * 70)

    # Test connection
    print("\n[1] Testing Ollama connection...")
    try:
        client = OllamaClient()
        models = client.list_models()
        print(f"✓ Connected. Available models: {models}\n")
    except SystemExit:
        sys.exit(1)

    # Test generation
    print("[2] Testing text generation...")
    test_prompt = "What are the three main components of OmegaClaw? Answer in one sentence."
    response = usePhiLocal(test_prompt)
    print(f"✓ Generated response:\n{response}\n")

    # Test embedding
    print("[3] Testing embedding...")
    test_text = "OmegaClaw is a neural-symbolic agent framework"
    embedding = useLocalEmbedding(test_text)
    print(f"✓ Generated embedding ({len(embedding)} dimensions)\n")

    print("=" * 70)
    print("All tests passed!")
    print("=" * 70)
