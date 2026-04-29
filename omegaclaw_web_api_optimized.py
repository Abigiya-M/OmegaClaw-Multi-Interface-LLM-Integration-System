#!/usr/bin/env python3
"""
OmegaClaw Web API Interface 
===================================================
"""

import os
import sys
import json
import asyncio
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict

try:
    from fastapi import FastAPI, WebSocket, HTTPException
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
except ImportError:
    print("ERROR: FastAPI not installed. Install with: pip install fastapi uvicorn websockets")
    sys.exit(1)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# PERFORMANCE CONSTANTS
# ============================================================================

RESPONSE_TIMEOUT = 120.0  # Max seconds to wait for agent response
IDLE_TIMEOUT = 300.0    # 5 minutes for idle WebSocket connection

# ============================================================================
# Data Models
# ============================================================================

@dataclass
class AgentState:
    """Current state of the agent."""
    name: str = "OmegaClaw-1"
    status: str = "idle"  # idle, processing, running, error
    messages_processed: int = 0
    skills_used: int = 0
    iteration: int = 0
    last_message: str = ""
    last_response: str = ""
    error_message: str = ""
    uptime_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class OmegaClawAPI:
    """High-level API for OmegaClaw agent."""

    def __init__(self, agent_name: str = "OmegaClaw-1"):
        self.agent_name = agent_name
        self.state = AgentState(name=agent_name)
        self.start_time = datetime.now()
        self.model_name = "phi3.5:latest"
        self.llm_available = False
        self._init_llm()
    
    def _init_llm(self):
        """Try to initialize Ollama connection."""
        try:
            import requests
            response = requests.get("http://localhost:11434/api/tags", timeout=2)
            if response.status_code == 200:
                models = response.json().get("models", [])
                if models:
                    model_names = [m["name"] for m in models]
                    self.model_name = model_names[0]
                    logger.info(f"✓ Ollama connected with models: {model_names}")
                    logger.info(f"✓ Using model: {self.model_name}")
                    self.llm_available = True
                    return
            logger.warning("⚠ Ollama not responding properly")
        except Exception as e:
            logger.warning(f"⚠ Ollama not available: {e}")
        
        self.llm_available = False

    def _refresh_llm(self) -> bool:
        """Re-check Ollama availability before each request.

        This makes the web API behave like the terminal UI, which checks the
        local Ollama server at the time of use instead of relying only on the
        startup state.
        """
        try:
            import requests
            response = requests.get("http://localhost:11434/api/tags", timeout=2)
            if response.status_code == 200:
                models = response.json().get("models", [])
                if models:
                    model_names = [m["name"] for m in models]
                    self.model_name = model_names[0]
                    if not self.llm_available:
                        logger.info(f"✓ Ollama became available with models: {model_names}")
                    self.llm_available = True
                    return True
        except Exception as e:
            logger.debug(f"Ollama refresh failed: {e}")

        self.llm_available = False
        return False

    async def send_message(self, message: str) -> str:
        """Send message to agent with LLM integration."""
        try:
            self.state.messages_processed += 1
            self.state.last_message = message
            self.state.status = "processing"
            self.state.iteration += 1
            
            # Re-check Ollama right before each request so startup order does
            # not permanently force a fallback response.
            if self._refresh_llm():
                try:
                    response = await asyncio.to_thread(
                        self._call_ollama,
                        message
                    )
                except Exception as e:
                    logger.warning(f"LLM call failed: {e}, using fallback")
                    response = self._generate_fallback_response(message)
            else:
                response = self._generate_fallback_response(message)
            
            self.state.last_response = response
            self.state.skills_used += 1
            self.state.status = "idle"
            return response

        except Exception as e:
            logger.error(f"Error sending message: {e}")
            self.state.error_message = str(e)
            self.state.status = "error"
            raise

    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama LLM for response."""
        import requests
        
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": self.model_name,
            "prompt": f"You are OmegaClaw, a neural-symbolic AI agent. User says: {prompt}\n\nRespond briefly and helpfully:",
            "stream": False,
            "options": {
                "temperature": 0.7,
                "num_predict": 100,
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=(5, RESPONSE_TIMEOUT))
            if response.status_code == 200:
                result = response.json()
                text = result.get("response", "").strip()
                if text:
                    return text
                logger.warning(f"Ollama returned empty response: {result}")
                return "[No response from LLM]"
            logger.warning(f"Ollama returned HTTP {response.status_code}: {response.text[:200]}")
        except requests.Timeout:
            logger.warning("Ollama request timeout")
            return "[LLM timeout - response took too long]"
        except Exception as e:
            logger.error(f"Ollama error: {e}")
        
        return "[Unable to reach LLM]"

    def _generate_fallback_response(self, message: str) -> str:
        """Generate response when LLM not available."""
        # Smart fallback responses based on keywords
        msg_lower = message.lower()
        
        if any(word in msg_lower for word in ["hello", "hi", "hey"]):
            return "Hello! I'm OmegaClaw, a neural-symbolic AI agent. How can I help you?"
        elif any(word in msg_lower for word in ["what", "who", "explain"]):
            return "I'm designed to combine symbolic reasoning with LLM capabilities. I can help with reasoning, memory, and task execution."
        elif any(word in msg_lower for word in ["memory", "remember"]):
            return "My memory system uses embeddings to store and recall experiences. I can learn from interactions over time."
        elif any(word in msg_lower for word in ["skill", "task", "do"]):
            return "I can help execute tasks, search for information, and reason through problems. What would you like me to do?"
        else:
            return f"Acknowledged: {message[:40]}... (Note: Ollama not connected for full LLM responses)"

    def get_state(self) -> Dict[str, Any]:
        """Get current agent state."""
        uptime = (datetime.now() - self.start_time).total_seconds()
        self.state.uptime_seconds = uptime
        return self.state.to_dict()


# ============================================================================
# FastAPI Setup
# ============================================================================

app = FastAPI(
    title="OmegaClaw Web API",
    description="Optimized REST + WebSocket API for OmegaClaw agents",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

agent_api = OmegaClawAPI(agent_name="OmegaClaw-1")
active_connections: List[WebSocket] = []


# ============================================================================
# HTML Dashboard with Response Time Tracking
# ============================================================================

HTML_DASHBOARD = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OmegaClaw - Optimized Web Interface</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }

        .container { max-width: 1200px; margin: 0 auto; }

        header { text-align: center; color: white; margin-bottom: 30px; }
        header h1 { font-size: 2.5em; margin-bottom: 10px; }
        header p { font-size: 1.1em; opacity: 0.9; }

        .dashboard { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }

        .card {
            background: white;
            border-radius: 10px;
            padding: 20px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }

        .card h2 {
            color: #667eea;
            margin-bottom: 15px;
            font-size: 1.3em;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }

        .stat {
            display: flex;
            justify-content: space-between;
            padding: 10px 0;
            border-bottom: 1px solid #eee;
        }

        .stat:last-child { border-bottom: none; }
        .stat-label { color: #666; font-weight: 500; }
        .stat-value { color: #667eea; font-weight: bold; }

        .status {
            padding: 8px 12px;
            border-radius: 5px;
            display: inline-block;
            font-weight: bold;
            font-size: 0.9em;
            margin-bottom: 15px;
        }

        .status.idle { background: #d4edda; color: #155724; }
        .status.processing { background: #cce5ff; color: #004085; }
        .status.error { background: #f8d7da; color: #721c24; }

        .message-box {
            grid-column: 1 / -1;
            display: flex;
            gap: 10px;
        }

        input[type="text"] {
            flex: 1;
            padding: 12px;
            border: 2px solid #ddd;
            border-radius: 5px;
            font-size: 1em;
        }

        input[type="text"]:focus {
            outline: none;
            border-color: #667eea;
        }

        button {
            padding: 12px 30px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 1em;
            font-weight: bold;
            transition: background 0.3s;
        }

        button:hover { background: #764ba2; }
        button:disabled { background: #ccc; cursor: not-allowed; }

        .console {
            background: #1e1e1e;
            color: #00ff00;
            padding: 15px;
            border-radius: 5px;
            font-family: 'Courier New', monospace;
            height: 300px;
            overflow-y: auto;
            grid-column: 1 / -1;
            margin-top: 20px;
            font-size: 0.9em;
        }

        .console-line { margin-bottom: 5px; word-wrap: break-word; }
        .console-time { color: #888; }
        .console-agent { color: #ffff00; }
        .console-human { color: #00ff00; }
        .console-error { color: #ff6b6b; }
        .console-status { color: #00bfff; }

        .warning { color: #dc3545 !important; }

        @media (max-width: 768px) {
            .dashboard { grid-template-columns: 1fr; }
            header h1 { font-size: 1.8em; }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🤖 OmegaClaw</h1>
            <p>Neural-Symbolic Agent Interface (120s Response Timeout)</p>
        </header>

        <div class="dashboard">
            <div class="card">
                <h2>Agent Status</h2>
                <div class="status" id="status-badge">Initializing...</div>
                <div class="stat">
                    <span class="stat-label">Status:</span>
                    <span class="stat-value" id="status">—</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Response Time:</span>
                    <span class="stat-value" id="response-time">—</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Uptime:</span>
                    <span class="stat-value" id="uptime">0s</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Connection:</span>
                    <span class="stat-value" id="connection-status" style="color: #28a745;">Connected</span>
                </div>
            </div>

            <div class="card">
                <h2>Statistics</h2>
                <div class="stat">
                    <span class="stat-label">Messages:</span>
                    <span class="stat-value" id="msg-count">0</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Iterations:</span>
                    <span class="stat-value" id="iteration">0</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Last Message:</span>
                    <span class="stat-value" id="last-msg" style="font-size: 0.9em;">—</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Skills Used:</span>
                    <span class="stat-value" id="skill-count">0</span>
                </div>
            </div>

            <div class="message-box">
                <input type="text" id="message-input" placeholder="Send message to agent..." onkeypress="if(event.key==='Enter' && !isProcessing) sendMessage()" />
                <button id="send-btn" onclick="sendMessage()">Send</button>
            </div>

            <div class="console" id="console"></div>
        </div>
    </div>

    <script>
        let isProcessing = false;
        let requestStartTime = 0;
        let ws = null;

        function connectWebSocket() {
            ws = new WebSocket('ws://localhost:8000/ws');

            ws.onopen = () => {
                log('✓ Connected to agent', 'status');
                updateConnection('Connected', '#28a745');
            };

            ws.onmessage = (event) => {
                const data = JSON.parse(event.data);

                if (data.type === 'state') {
                    updateState(data.state);
                } else if (data.type === 'status') {
                    const badge = document.getElementById('status-badge');
                    badge.className = 'status ' + data.status;
                    if (data.status === 'processing') {
                        log(' Processing...', 'status');
                    }
                } else if (data.type === 'message') {
                    const elapsed = Math.round((Date.now() - requestStartTime) / 1000);
                    log(`Agent (${elapsed}s): ${data.content}`, 'agent');
                    document.getElementById('response-time').textContent = elapsed + 's';
                    if (elapsed > 25) {
                        document.getElementById('response-time').classList.add('warning');
                    } else {
                        document.getElementById('response-time').classList.remove('warning');
                    }
                    isProcessing = false;
                    document.getElementById('send-btn').disabled = false;
                    document.getElementById('message-input').disabled = false;
                } else if (data.type === 'error') {
                    log('✗ ' + data.message, 'error');
                    isProcessing = false;
                    document.getElementById('send-btn').disabled = false;
                    document.getElementById('message-time').disabled = false;
                }
            };

            ws.onerror = () => {
                log('✗ WebSocket error', 'error');
                updateConnection('Error', '#dc3545');
            };

            ws.onclose = () => {
                log('✗ Disconnected', 'error');
                updateConnection('Disconnected', '#dc3545');
                setTimeout(connectWebSocket, 3000);
            };
        }

        function updateConnection(status, color) {
            document.getElementById('connection-status').textContent = status;
            document.getElementById('connection-status').style.color = color;
        }

        function updateState(state) {
            document.getElementById('status').textContent = state.status;
            document.getElementById('uptime').textContent = Math.floor(state.uptime_seconds) + 's';
            document.getElementById('iteration').textContent = state.iteration;
            document.getElementById('msg-count').textContent = state.messages_processed;
            document.getElementById('last-msg').textContent = state.last_message.substring(0, 40) || '—';
            document.getElementById('skill-count').textContent = state.skills_used;
        }

        function sendMessage() {
            if (isProcessing || !ws || ws.readyState !== WebSocket.OPEN) {
                log('✗ Not connected or already processing', 'error');
                return;
            }
            
            const input = document.getElementById('message-input');
            const message = input.value.trim();

            if (!message) return;

            log('You: ' + message, 'human');
            input.value = '';
            input.disabled = true;
            
            isProcessing = true;
            requestStartTime = Date.now();
            document.getElementById('send-btn').disabled = true;
            document.getElementById('response-time').textContent = '⏳ waiting...';
            document.getElementById('response-time').classList.remove('warning');

            ws.send(JSON.stringify({
                type: 'message',
                content: message
            }));
        }

        function log(text, role = 'info') {
            const console_el = document.getElementById('console');
            const time = new Date().toLocaleTimeString();
            const line = document.createElement('div');
            line.className = 'console-line';

            const roleMap = {
                'agent': 'console-agent',
                'human': 'console-human',
                'error': 'console-error',
                'status': 'console-status'
            };

            line.innerHTML = `<span class="console-time">[${time}]</span> <span class="${roleMap[role] || ''}">${text}</span>`;
            console_el.appendChild(line);
            console_el.scrollTop = console_el.scrollHeight;
        }

        connectWebSocket();

        // Timeout warning after 90 seconds
        setInterval(() => {
            if (isProcessing && requestStartTime) {
                const elapsed = Math.floor((Date.now() - requestStartTime) / 1000);
                if (elapsed > 90 && elapsed < 120) {
                    document.getElementById('response-time').classList.add('warning');
                }
            }
        }, 1000);
    </script>
</body>
</html>
"""


# ============================================================================
# REST API Endpoints
# ============================================================================

@app.get("/")
async def root():
    return HTMLResponse(HTML_DASHBOARD)


@app.get("/api/state")
async def get_state():
    return JSONResponse(agent_api.get_state())


@app.post("/api/message")
async def send_message(text: str):
    """Send message with 120-second timeout."""
    try:
        response = await asyncio.wait_for(
            agent_api.send_message(text),
            timeout=RESPONSE_TIMEOUT
        )
        return JSONResponse({
            "success": True,
            "message": text,
            "response": response,
            "state": agent_api.get_state()
        })
    except asyncio.TimeoutError:
        return JSONResponse({
            "success": False,
            "error": f"Response timeout ({RESPONSE_TIMEOUT}s)",
            "state": agent_api.get_state()
        }, status_code=504)


# ============================================================================
# WebSocket Endpoint with Timeouts
# ============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    logger.info(f"WebSocket connected. Total: {len(active_connections)}")

    try:
        await websocket.send_json({
            "type": "state",
            "state": agent_api.get_state()
        })

        while True:
            try:
                # 5-minute idle timeout
                data = await asyncio.wait_for(
                    websocket.receive_json(),
                    timeout=IDLE_TIMEOUT
                )

                if data.get("type") == "message":
                    message_text = data.get("content", "")
                    
                    await websocket.send_json({
                        "type": "status",
                        "status": "processing"
                    })
                    
                    try:
                        # 120-second response timeout
                        response = await asyncio.wait_for(
                            agent_api.send_message(message_text),
                            timeout=RESPONSE_TIMEOUT
                        )
                    except asyncio.TimeoutError:
                        response = f"[Response timeout - max wait: {int(RESPONSE_TIMEOUT)}s]"
                        logger.warning(f"Response timeout")
                    
                    await websocket.send_json({
                        "type": "message",
                        "role": "agent",
                        "content": response
                    })

                    await websocket.send_json({
                        "type": "state",
                        "state": agent_api.get_state()
                    })
                    
            except asyncio.TimeoutError:
                logger.info("WebSocket idle timeout")
                await websocket.send_json({
                    "type": "error",
                    "message": "Idle timeout (5 minutes)"
                })
                break

    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        if websocket in active_connections:
            active_connections.remove(websocket)


# ============================================================================
# Entry Point
# ============================================================================

def main():
    import argparse

    parser = argparse.ArgumentParser(description="OmegaClaw Web API (Optimized)")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")

    args = parser.parse_args()

    print(f"""
╔════════════════════════════════════════╗
║  OmegaClaw Web API (Optimized)          ║
║  Response Timeout: 120s                 ║
║  Idle Timeout: 5 minutes                ║
╚════════════════════════════════════════╝

🌐 Dashboard: http://{args.host}:{args.port}
📡 WebSocket: ws://{args.host}:{args.port}/ws

Press Ctrl+C to stop.
    """)

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level="info"
    )


if __name__ == "__main__":
    main()
