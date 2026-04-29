"""
OmegaClaw Communication API - Flask-based Channel System
=========================================================

Replaces Mattermost dependency with a simple, self-contained API.
Provides:
  - Human-readable output formatting
  - REST API for agent communication
  - Task execution framework
  - Symbolic expression handling

Usage:
  from api_communication import app, TaskExecutor, OutputFormatter
  
  # Start server
  if __name__ == '__main__':
      app.run(host='0.0.0.0', port=5000, debug=False)
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import re

from flask import Flask, request, jsonify
from flask_cors import CORS

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# OUTPUT FORMATTER - MeTTa/NAL to Human-Readable
# ============================================================================

class ExpressionType(Enum):
    """Types of symbolic expressions"""
    SKILL_CALL = "skill_call"
    MEMORY_QUERY = "memory_query"
    REASONING = "reasoning"
    DECISION = "decision"
    ERROR = "error"
    UNKNOWN = "unknown"


class OutputFormatter:
    """Converts MeTTa symbolic expressions to human-readable format"""
    
    def __init__(self):
        self.skill_descriptions = self._load_skill_descriptions()
        self.memory_patterns = self._load_memory_patterns()
    
    def _load_skill_descriptions(self) -> Dict[str, str]:
        """Map skill names to human descriptions"""
        return {
            "remember": "Store in memory",
            "query": "Search memory",
            "send": "Send message",
            "shell": "Execute command",
            "metta": "Execute logic",
            "navigate": "Browse URL",
            "search": "Web search",
            "analyze": "Analyze data",
            "plan": "Create plan",
            "execute": "Run task",
        }
    
    def _load_memory_patterns(self) -> Dict[str, str]:
        """Map memory patterns to descriptions"""
        return {
            "stv": "Truth value (frequency, confidence)",
            "&state": "Internal state variable",
            "&memory": "Long-term memory",
            "&history": "Interaction history",
        }
    
    def parse_expression(self, expr: str) -> Tuple[ExpressionType, Dict[str, Any]]:
        """
        Parse MeTTa expression and classify
        
        Examples:
          (skill_name arg1 arg2) → skill_call
          (query "what is X") → memory_query
          (Belief (stv 0.8 0.9)) → reasoning
        """
        expr = expr.strip()
        parsed = {
            "raw": expr,
            "type": None,
            "skill": None,
            "args": [],
            "description": "",
        }
        
        # Remove outer parentheses
        if expr.startswith("(") and expr.endswith(")"):
            inner = expr[1:-1].strip()
        else:
            inner = expr
        
        # Split by space (simple tokenization)
        tokens = self._tokenize(inner)
        if not tokens:
            return ExpressionType.UNKNOWN, parsed
        
        first_token = tokens[0].lower()
        
        # Classify expression type
        if first_token in self.skill_descriptions:
            parsed["type"] = ExpressionType.SKILL_CALL
            parsed["skill"] = first_token
            parsed["args"] = tokens[1:]
            parsed["description"] = self.skill_descriptions[first_token]
            return ExpressionType.SKILL_CALL, parsed
        
        elif first_token == "query" or "?" in expr:
            parsed["type"] = ExpressionType.MEMORY_QUERY
            parsed["description"] = "Query memory for information"
            parsed["args"] = tokens[1:]
            return ExpressionType.MEMORY_QUERY, parsed
        
        elif first_token in ["belief", "stv", "confidence"]:
            parsed["type"] = ExpressionType.REASONING
            parsed["description"] = "Probabilistic reasoning result"
            parsed["args"] = tokens[1:]
            return ExpressionType.REASONING, parsed
        
        elif first_token in ["if", "then", "decide", "choose"]:
            parsed["type"] = ExpressionType.DECISION
            parsed["description"] = "Decision or conditional"
            parsed["args"] = tokens[1:]
            return ExpressionType.DECISION, parsed
        
        elif first_token in ["error", "exception"]:
            parsed["type"] = ExpressionType.ERROR
            parsed["description"] = "Error or exception"
            parsed["args"] = tokens[1:]
            return ExpressionType.ERROR, parsed
        
        else:
            parsed["type"] = ExpressionType.UNKNOWN
            parsed["skill"] = first_token
            parsed["args"] = tokens[1:]
            return ExpressionType.UNKNOWN, parsed
    
    def _tokenize(self, expr: str) -> List[str]:
        """Simple tokenization (split by spaces, preserve quoted strings)"""
        tokens = []
        current = ""
        in_quotes = False
        
        for char in expr:
            if char == '"':
                in_quotes = not in_quotes
                current += char
            elif char == " " and not in_quotes:
                if current:
                    tokens.append(current)
                    current = ""
            else:
                current += char
        
        if current:
            tokens.append(current)
        
        return tokens
    
    def format_skill_call(self, skill: str, args: List[str]) -> str:
        """Format skill execution as human-readable text"""
        description = self.skill_descriptions.get(skill, skill.upper())
        args_str = " ".join(args) if args else "(no args)"
        return f"{description}: {args_str}"
    
    def format_memory_query(self, args: List[str]) -> str:
        """Format memory query as human-readable text"""
        query = " ".join(args) if args else "(no query)"
        return f"Searching memory for: {query}"
    
    def format_reasoning(self, args: List[str]) -> str:
        """Format reasoning output as human-readable text"""
        # Parse truth values
        if args and len(args) >= 2:
            try:
                frequency = float(args[0])
                confidence = float(args[1])
                return f"Belief with {frequency:.1%} frequency, {confidence:.1%} confidence"
            except (ValueError, IndexError):
                pass
        return f"Reasoning result: {' '.join(args)}"
    
    def format_to_readable(self, expr: str) -> str:
        """Convert any MeTTa expression to human-readable format"""
        expr_type, parsed = self.parse_expression(expr)
        
        if expr_type == ExpressionType.SKILL_CALL:
            return self.format_skill_call(parsed["skill"], parsed["args"])
        
        elif expr_type == ExpressionType.MEMORY_QUERY:
            return self.format_memory_query(parsed["args"])
        
        elif expr_type == ExpressionType.REASONING:
            return self.format_reasoning(parsed["args"])
        
        elif expr_type == ExpressionType.DECISION:
            return f"Decision: {' '.join(parsed['args'])}"
        
        elif expr_type == ExpressionType.ERROR:
            return f"❌ Error: {' '.join(parsed['args'])}"
        
        else:
            return f"Operation: {parsed['skill']} {' '.join(parsed['args'])}"
    
    def format_response(self, expressions: List[str]) -> Dict[str, Any]:
        """
        Format multiple expressions into a structured response
        
        Returns:
          {
            "summary": "Human-readable summary",
            "actions": ["Action 1", "Action 2", ...],
            "decisions": ["Decision 1", "Decision 2", ...],
            "errors": ["Error 1", ...],
            "raw": expressions
          }
        """
        result = {
            "summary": "",
            "actions": [],
            "decisions": [],
            "errors": [],
            "raw": expressions,
        }
        
        for expr in expressions:
            readable = self.format_to_readable(expr)
            expr_type, _ = self.parse_expression(expr)
            
            if expr_type == ExpressionType.SKILL_CALL:
                result["actions"].append(readable)
            elif expr_type == ExpressionType.DECISION:
                result["decisions"].append(readable)
            elif expr_type == ExpressionType.ERROR:
                result["errors"].append(readable)
        
        # Create summary
        if result["actions"]:
            result["summary"] = f"Performing {len(result['actions'])} action(s)"
        elif result["decisions"]:
            result["summary"] = f"Making {len(result['decisions'])} decision(s)"
        elif result["errors"]:
            result["summary"] = f"Encountered {len(result['errors'])} error(s)"
        else:
            result["summary"] = "Processing..."
        
        return result


# ============================================================================
# TASK EXECUTOR - Symbolic Expression Execution
# ============================================================================

@dataclass
class Task:
    """Task with symbolic expression support"""
    id: str
    description: str
    expression: str  # MeTTa symbolic expression
    status: str = "pending"  # pending, running, completed, failed
    result: Optional[str] = None
    error: Optional[str] = None
    created_at: str = None
    completed_at: Optional[str] = None
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


class TaskExecutor:
    """Executes tasks with symbolic expression support"""
    
    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.task_counter = 0
        self.memory_store: Dict[str, Any] = {}  # Simple in-memory storage
    
    def create_task(self, description: str, expression: str) -> Task:
        """Create a new task from symbolic expression"""
        self.task_counter += 1
        task_id = f"task_{self.task_counter}"
        
        task = Task(
            id=task_id,
            description=description,
            expression=expression,
        )
        self.tasks[task_id] = task
        logger.info(f"Created task {task_id}: {description}")
        
        return task
    
    def execute_task(self, task_id: str) -> Tuple[bool, str]:
        """
        Execute a task
        
        Returns:
          (success: bool, result: str)
        """
        if task_id not in self.tasks:
            return False, f"Task {task_id} not found"
        
        task = self.tasks[task_id]
        task.status = "running"
        
        try:
            # Parse the symbolic expression
            result = self._execute_expression(task.expression)
            task.result = result
            task.status = "completed"
            task.completed_at = datetime.now().isoformat()
            logger.info(f"Task {task_id} completed: {result}")
            return True, result
        
        except Exception as e:
            task.error = str(e)
            task.status = "failed"
            task.completed_at = datetime.now().isoformat()
            logger.error(f"Task {task_id} failed: {e}")
            return False, str(e)
    
    def _execute_expression(self, expr: str) -> str:
        """
        Execute a symbolic expression
        
        Supports:
          - Memory operations (remember, query)
          - Arithmetic (+ - * /)
          - String operations
          - Logic operations
        """
        expr = expr.strip()
        
        # Memory operations
        if expr.startswith("(remember"):
            return self._execute_remember(expr)
        elif expr.startswith("(query"):
            return self._execute_query(expr)
        
        # Arithmetic
        elif expr.startswith("(+"):
            return self._execute_arithmetic(expr, "+")
        elif expr.startswith("(-"):
            return self._execute_arithmetic(expr, "-")
        elif expr.startswith("(*"):
            return self._execute_arithmetic(expr, "*")
        elif expr.startswith("(/"):
            return self._execute_arithmetic(expr, "/")
        
        # String operations
        elif expr.startswith("(concat"):
            return self._execute_concat(expr)
        
        # Logic
        elif expr.startswith("(if"):
            return self._execute_conditional(expr)
        
        else:
            return f"Executed: {expr}"
    
    def _execute_remember(self, expr: str) -> str:
        """Execute remember operation - store in memory"""
        # Format: (remember key value)
        try:
            parts = expr[1:-1].split()  # Remove parens and split
            if len(parts) >= 3:
                key = parts[1]
                value = " ".join(parts[2:])
                self.memory_store[key] = value
                return f"Remembered: {key} = {value}"
            else:
                return "Invalid remember syntax"
        except Exception as e:
            return f"Error in remember: {e}"
    
    def _execute_query(self, expr: str) -> str:
        """Execute query operation - retrieve from memory"""
        # Format: (query key)
        try:
            parts = expr[1:-1].split()
            if len(parts) >= 2:
                key = parts[1]
                if key in self.memory_store:
                    return f"Found: {key} = {self.memory_store[key]}"
                else:
                    return f"Not found: {key}"
            else:
                return "Invalid query syntax"
        except Exception as e:
            return f"Error in query: {e}"
    
    def _execute_arithmetic(self, expr: str, op: str) -> str:
        """Execute arithmetic operations"""
        try:
            parts = expr[1:-1].split()  # Remove parens and split
            numbers = [float(p) for p in parts[1:]]
            
            if op == "+":
                result = sum(numbers)
            elif op == "-":
                result = numbers[0] - sum(numbers[1:])
            elif op == "*":
                result = 1
                for n in numbers:
                    result *= n
            elif op == "/":
                result = numbers[0]
                for n in numbers[1:]:
                    result /= n
            
            return str(result)
        except Exception as e:
            return f"Error in arithmetic: {e}"
    
    def _execute_concat(self, expr: str) -> str:
        """Execute string concatenation"""
        try:
            parts = expr[1:-1].split()
            result = " ".join(parts[1:]).replace('"', '')
            return result
        except Exception as e:
            return f"Error in concat: {e}"
    
    def _execute_conditional(self, expr: str) -> str:
        """Execute conditional (if-then-else)"""
        # Simplified implementation
        return f"Conditional: {expr}"
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID"""
        return self.tasks.get(task_id)
    
    def list_tasks(self) -> List[Task]:
        """List all tasks"""
        return list(self.tasks.values())
    
    def get_memory(self, key: Optional[str] = None) -> Dict[str, Any]:
        """Get memory contents"""
        if key:
            return {key: self.memory_store.get(key)}
        return self.memory_store


# ============================================================================
# FLASK API - Communication Channel
# ============================================================================

app = Flask(__name__)
CORS(app)

# Initialize components
formatter = OutputFormatter()
executor = TaskExecutor()

# Agent state (simple in-memory)
agent_state = {
    "name": "OmegaClaw Agent",
    "status": "idle",
    "iteration": 0,
    "messages_received": 0,
    "tasks_completed": 0,
}


@app.route("/", methods=["GET"])
def index():
    """API documentation"""
    return jsonify({
        "name": "OmegaClaw Communication API",
        "version": "1.0",
        "description": "REST API for agent communication and task execution",
        "endpoints": {
            "GET /status": "Get agent status",
            "POST /message": "Send message to agent",
            "POST /format": "Format MeTTa expression to human-readable",
            "POST /task": "Create and execute task",
            "GET /task/<id>": "Get task status",
            "GET /tasks": "List all tasks",
            "GET /memory": "Get agent memory",
            "POST /memory": "Store in memory",
            "DELETE /memory/<key>": "Delete from memory",
        }
    })


@app.route("/status", methods=["GET"])
def get_status():
    """Get current agent status"""
    return jsonify({
        "agent": agent_state,
        "uptime": datetime.now().isoformat(),
        "tasks": {
            "total": len(executor.tasks),
            "completed": len([t for t in executor.tasks.values() if t.status == "completed"]),
            "failed": len([t for t in executor.tasks.values() if t.status == "failed"]),
        }
    })


@app.route("/message", methods=["POST"])
def send_message():
    """Send message to agent"""
    data = request.get_json()
    
    if not data or "message" not in data:
        return jsonify({"error": "Missing 'message' field"}), 400
    
    message = data["message"]
    agent_state["messages_received"] += 1
    agent_state["iteration"] += 1
    
    logger.info(f"Received message: {message}")
    
    return jsonify({
        "received": True,
        "message": message,
        "agent_state": agent_state,
        "timestamp": datetime.now().isoformat(),
    })


@app.route("/format", methods=["POST"])
def format_expression():
    """Format MeTTa expression to human-readable format"""
    data = request.get_json()
    
    if not data or "expression" not in data:
        return jsonify({"error": "Missing 'expression' field"}), 400
    
    expr = data["expression"]
    
    # Single expression or list
    if isinstance(expr, str):
        readable = formatter.format_to_readable(expr)
        return jsonify({
            "input": expr,
            "output": readable,
        })
    
    elif isinstance(expr, list):
        result = formatter.format_response(expr)
        return jsonify(result)
    
    else:
        return jsonify({"error": "Invalid expression format"}), 400


@app.route("/task", methods=["POST"])
def create_task():
    """Create and execute a task"""
    data = request.get_json()
    
    if not data or "expression" not in data:
        return jsonify({"error": "Missing 'expression' field"}), 400
    
    description = data.get("description", "Task")
    expression = data["expression"]
    
    task = executor.create_task(description, expression)
    success, result = executor.execute_task(task.id)
    
    return jsonify({
        "task_id": task.id,
        "description": task.description,
        "expression": task.expression,
        "status": task.status,
        "result": task.result,
        "error": task.error,
        "success": success,
    })


@app.route("/task/<task_id>", methods=["GET"])
def get_task(task_id):
    """Get task status"""
    task = executor.get_task(task_id)
    
    if not task:
        return jsonify({"error": f"Task {task_id} not found"}), 404
    
    return jsonify(asdict(task))


@app.route("/tasks", methods=["GET"])
def list_tasks():
    """List all tasks"""
    tasks = executor.list_tasks()
    return jsonify({
        "count": len(tasks),
        "tasks": [asdict(t) for t in tasks],
    })


@app.route("/memory", methods=["GET"])
def get_memory():
    """Get memory contents"""
    key = request.args.get("key")
    memory = executor.get_memory(key)
    return jsonify({"memory": memory})


@app.route("/memory", methods=["POST"])
def store_memory():
    """Store in memory"""
    data = request.get_json()
    
    if not data or "key" not in data or "value" not in data:
        return jsonify({"error": "Missing 'key' or 'value' field"}), 400
    
    key = data["key"]
    value = data["value"]
    
    executor.memory_store[key] = value
    agent_state["messages_received"] += 1
    
    return jsonify({
        "stored": True,
        "key": key,
        "value": value,
    })


@app.route("/memory/<key>", methods=["DELETE"])
def delete_memory(key):
    """Delete from memory"""
    if key in executor.memory_store:
        del executor.memory_store[key]
        return jsonify({"deleted": True, "key": key})
    else:
        return jsonify({"error": f"Key {key} not found"}), 404


@app.errorhandler(404)
def not_found(error):
    """404 handler"""
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def server_error(error):
    """500 handler"""
    logger.error(f"Server error: {error}")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    print("=" * 70)
    print("OmegaClaw Communication API Server")
    print("=" * 70)
    print("\nStarting Flask API server...")
    print("Access at: http://localhost:5000")
    print("\nDocumentation: GET http://localhost:5000")
    print("\nExample requests:")
    print("  Format:  curl -X POST http://localhost:5000/format \\")
    print('    -H "Content-Type: application/json" \\')
    print('    -d \'{"expression": "(remember key value)"}\'')
    print("\n  Task:    curl -X POST http://localhost:5000/task \\")
    print('    -H "Content-Type: application/json" \\')
    print('    -d \'{"description": "Add numbers", "expression": "(+ 2 3)"}\'')
    print("\n" + "=" * 70 + "\n")
    
    app.run(host="0.0.0.0", port=5000, debug=False)
