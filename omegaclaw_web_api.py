#!/usr/bin/env python3
"""
OmegaClaw Web API Interface
============================

A lightweight FastAPI web server for interacting with OmegaClaw agents.
Provides REST API + WebSocket for real-time agent communication.

Features:
- REST API for sending messages and querying agent state
- WebSocket for real-time streaming responses
- Agent memory/history visualization
- Agent control (start, stop, configure)
- Simple HTML dashboard

Installation:
    pip install fastapi uvicorn websockets python-multipart

Usage:
    python3 omegaclaw_web_api.py --host 0.0.0.0 --port 8000
    # Then visit http://localhost:8000
"""

import os
import sys
import json
import asyncio
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict
from pathlib import Path

try:
    from fastapi import FastAPI, WebSocket, HTTPException, UploadFile, File
    from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
    from fastapi.staticfiles import StaticFiles
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    WEB_AVAILABLE = True
except ImportError:
    WEB_AVAILABLE = False
    print("ERROR: FastAPI not installed. Install with: pip install fastapi uvicorn websockets")
    sys.exit(1)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# Application State
# ============================================================================

@dataclass
class AgentState:
    """Current agent state."""
    name: str
    status: str  # "running", "idle", "stopped", "error"
    iteration: int = 0
    messages_processed: int = 0
    skills_used: int = 0
    last_message: str = ""
    last_response: str = ""
    uptime_seconds: float = 0.0
    error_message: Optional[str] = None

    def to_dict(self):
        return asdict(self)


class OmegaClawAPI:
    """Wrapper for OmegaClaw agent communication."""

    def __init__(self, agent_name: str = "OmegaClaw"):
        self.agent_name = agent_name
        self.state = AgentState(name=agent_name, status="initializing")
        self.message_queue: List[str] = []
        self.start_time = datetime.now()

    async def send_message(self, message: str) -> str:
        """Send message to agent and get response."""
        try:
            # In production, this would communicate with the MeTTa process
            # For now, simulate response
            self.state.messages_processed += 1
            self.state.last_message = message

            # Placeholder response
            response = f"[Agent response to: {message[:50]}...]"
            self.state.last_response = response
            self.state.status = "ready"

            return response

        except Exception as e:
            logger.error(f"Error sending message: {e}")
            self.state.error_message = str(e)
            raise

    def get_state(self) -> Dict[str, Any]:
        """Get current agent state."""
        uptime = (datetime.now() - self.start_time).total_seconds()
        self.state.uptime_seconds = uptime
        return self.state.to_dict()

    def get_memory(self, query: Optional[str] = None) -> List[Dict[str, Any]]:
        """Query agent memory."""
        # Placeholder - would query ChromaDB in production
        if not query:
            return []

        return [
            {
                "timestamp": datetime.now().isoformat(),
                "content": f"Memory entry for: {query}",
                "confidence": 0.95,
                "embedding_dims": 384
            }
        ]


# ============================================================================
# FastAPI Application Setup
# ============================================================================

app = FastAPI(
    title="OmegaClaw Web API",
    description="REST + WebSocket API for OmegaClaw agents",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agent API
agent_api = OmegaClawAPI(agent_name="OmegaClaw-1")

# Active WebSocket connections
active_connections: List[WebSocket] = []


# ============================================================================
# HTML Dashboard
# ============================================================================

HTML_DASHBOARD = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OmegaClaw Web Interface</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
        }

        header {
            text-align: center;
            color: white;
            margin-bottom: 30px;
        }

        header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }

        .dashboard {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 20px;
        }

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
            padding: 10px 15px;
            border-radius: 5px;
            display: inline-block;
            font-weight: bold;
            margin-bottom: 15px;
        }

        .status.running { background: #d4edda; color: #155724; }
        .status.idle { background: #fff3cd; color: #856404; }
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
        }

        .console-line {
            margin-bottom: 5px;
            word-wrap: break-word;
        }

        .console-time { color: #888; }
        .console-agent { color: #ffff00; }
        .console-human { color: #00ff00; }
        .console-error { color: #ff6b6b; }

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
            <p>Neural-Symbolic Agent Interface</p>
        </header>

        <div class="dashboard">
            <!-- Agent Status -->
            <div class="card">
                <h2>Agent Status</h2>
                <div class="status" id="status-badge">Initializing...</div>
                <div class="stat">
                    <span class="stat-label">Status:</span>
                    <span class="stat-value" id="status">—</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Uptime:</span>
                    <span class="stat-value" id="uptime">0s</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Iteration:</span>
                    <span class="stat-value" id="iteration">0</span>
                </div>
            </div>

            <!-- Statistics -->
            <div class="card">
                <h2>Statistics</h2>
                <div class="stat">
                    <span class="stat-label">Messages Processed:</span>
                    <span class="stat-value" id="msg-count">0</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Skills Used:</span>
                    <span class="stat-value" id="skill-count">0</span>
                </div>
                <div class="stat">
                    <span class="stat-label">Last Message:</span>
                    <span class="stat-value" id="last-msg" style="font-size: 0.9em;">—</span>
                </div>
            </div>

            <!-- Message Input -->
            <div class="message-box">
                <input
                    type="text"
                    id="message-input"
                    placeholder="Send message to agent..."
                    onkeypress="if(event.key==='Enter') sendMessage()"
                />
                <button onclick="sendMessage()">Send</button>
            </div>

            <!-- Console Output -->
            <div class="console" id="console"></div>
        </div>
    </div>

    <script>
        const ws = new WebSocket('ws://localhost:8000/ws');

        ws.onopen = (event) => {
            log('✓ Connected to agent', 'agent');
        };

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);

            if (data.type === 'state') {
                updateState(data.state);
            } else if (data.type === 'message') {
                log(data.content, data.role || 'info');
            }
        };

        ws.onerror = (error) => {
            log('✗ WebSocket error: ' + error, 'error');
        };

        ws.onclose = () => {
            log('✗ Disconnected', 'error');
        };

        function updateState(state) {
            document.getElementById('status').textContent = state.status;
            document.getElementById('uptime').textContent = Math.floor(state.uptime_seconds) + 's';
            document.getElementById('iteration').textContent = state.iteration;
            document.getElementById('msg-count').textContent = state.messages_processed;
            document.getElementById('skill-count').textContent = state.skills_used;
            document.getElementById('last-msg').textContent = state.last_message.substring(0, 50);

            const badge = document.getElementById('status-badge');
            badge.className = 'status ' + state.status;
        }

        function sendMessage() {
            const input = document.getElementById('message-input');
            const message = input.value.trim();

            if (!message) return;

            log('You: ' + message, 'human');
            input.value = '';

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
                'error': 'console-error'
            };

            line.innerHTML = `<span class="console-time">[${time}]</span> <span class="${roleMap[role] || ''}">${text}</span>`;
            console_el.appendChild(line);
            console_el.scrollTop = console_el.scrollHeight;
        }

        // Poll state every 2 seconds
        setInterval(() => {
            fetch('/api/state')
                .then(r => r.json())
                .then(data => updateState(data))
                .catch(e => console.error(e));
        }, 2000);
    </script>
</body>
</html>
"""


# ============================================================================
# REST API Endpoints
# ============================================================================

@app.get("/")
async def root():
    """Serve web dashboard."""
    return HTMLResponse(HTML_DASHBOARD)


@app.get("/api/state")
async def get_state():
    """Get current agent state."""
    return JSONResponse(agent_api.get_state())


@app.get("/api/memory")
async def query_memory(q: Optional[str] = None):
    """Query agent memory."""
    try:
        memories = agent_api.get_memory(query=q)
        return JSONResponse({"query": q, "results": memories})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/message")
async def send_message(text: str):
    """Send message to agent."""
    try:
        response = await agent_api.send_message(text)
        return JSONResponse({
            "success": True,
            "message": text,
            "response": response,
            "state": agent_api.get_state()
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/control/{action}")
async def agent_control(action: str):
    """Control agent (start, stop, etc)."""
    try:
        if action == "start":
            agent_api.state.status = "running"
            return JSONResponse({"action": "start", "status": "success"})
        elif action == "stop":
            agent_api.state.status = "stopped"
            return JSONResponse({"action": "stop", "status": "success"})
        elif action == "reset":
            agent_api.state = AgentState(name=agent_api.agent_name, status="ready")
            return JSONResponse({"action": "reset", "status": "success"})
        else:
            raise HTTPException(status_code=400, detail=f"Unknown action: {action}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# WebSocket Endpoint
# ============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time communication."""
    await websocket.accept()
    active_connections.append(websocket)

    try:
        # Send initial state
        await websocket.send_json({
            "type": "state",
            "state": agent_api.get_state()
        })

        while True:
            # Receive message
            data = await websocket.receive_json()

            if data.get("type") == "message":
                # Send to agent
                message_text = data.get("content", "")
                response = await agent_api.send_message(message_text)

                # Broadcast response
                for conn in active_connections:
                    await conn.send_json({
                        "type": "message",
                        "role": "agent",
                        "content": response
                    })

                # Send updated state
                await websocket.send_json({
                    "type": "state",
                    "state": agent_api.get_state()
                })

    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        active_connections.remove(websocket)


# ============================================================================
# Application Entry Point
# ============================================================================

def main():
    """Start the web server."""
    import argparse

    parser = argparse.ArgumentParser(description="OmegaClaw Web API")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--reload", action="store_true", help="Auto-reload on code changes")

    args = parser.parse_args()

    print(f"""
╔════════════════════════════════════════╗
║     OmegaClaw Web API Starting          ║
╚════════════════════════════════════════╝

🌐 Dashboard: http://{args.host}:{args.port}
🔗 API:       http://{args.host}:{args.port}/api/state
📡 WebSocket: ws://{args.host}:{args.port}/ws

Press Ctrl+C to stop.
    """)

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()
