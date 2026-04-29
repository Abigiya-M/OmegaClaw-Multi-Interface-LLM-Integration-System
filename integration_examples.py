"""
OmegaClaw Integration Examples & Usage Guide
=============================================

Shows how to use the new API channel, output formatter, and task execution.

Three main features:
  1. api_communication.py - Flask API replacing Mattermost
  2. symbolic_handler.py - NAL-like belief reasoning
  3. Output formatting - MeTTa to human-readable conversion
"""

import json
import requests
import time
from typing import Dict, Any

# ============================================================================
# EXAMPLE 1: Using the Output Formatter
# ============================================================================

def example_output_formatting():
    """Format MeTTa expressions to human-readable format"""
    print("\n" + "=" * 70)
    print("EXAMPLE 1: Output Formatting (MeTTa → Human-Readable)")
    print("=" * 70)
    
    from api_communication import OutputFormatter
    
    formatter = OutputFormatter()
    
    # Example expressions
    expressions = [
        "(remember task1 cleanup_room)",
        "(query memory where category=urgent)",
        "(+ 5 3)",
        "(if (> time 18:00) (send message evening_routine))",
        "(belief (stv 0.85 0.92))",
    ]
    
    print("\nFormatting expressions:")
    for expr in expressions:
        readable = formatter.format_to_readable(expr)
        print(f"\n  Input:  {expr}")
        print(f"  Output: {readable}")
    
    # Format multiple expressions
    print("\n\nFormatting multiple expressions (summary):")
    formatted = formatter.format_response(expressions)
    print(json.dumps(formatted, indent=2))


# ============================================================================
# EXAMPLE 2: Using the Task Executor
# ============================================================================

def example_task_execution():
    """Execute tasks with symbolic expressions"""
    print("\n" + "=" * 70)
    print("EXAMPLE 2: Task Execution (Symbolic Expressions)")
    print("=" * 70)
    
    from api_communication import TaskExecutor
    
    executor = TaskExecutor()
    
    # Example tasks
    tasks = [
        {
            "description": "Store user preference",
            "expression": "(remember user_preference theme=dark)"
        },
        {
            "description": "Calculate sum",
            "expression": "(+ 10 20 30)"
        },
        {
            "description": "Retrieve stored value",
            "expression": "(query user_preference)"
        },
        {
            "description": "Concatenate strings",
            "expression": '(concat "Hello" " " "World")'
        },
    ]
    
    print("\nExecuting tasks:")
    for task_def in tasks:
        print(f"\n  Task: {task_def['description']}")
        print(f"  Expression: {task_def['expression']}")
        
        task = executor.create_task(task_def["description"], task_def["expression"])
        success, result = executor.execute_task(task.id)
        
        print(f"  Status: {'✓ Success' if success else '✗ Failed'}")
        print(f"  Result: {result}")
    
    # Show memory contents
    print("\n\nFinal memory state:")
    memory = executor.get_memory()
    for key, value in memory.items():
        print(f"  {key}: {value}")


# ============================================================================
# EXAMPLE 3: Using the Symbolic Handler (Belief Reasoning)
# ============================================================================

def example_belief_reasoning():
    """Work with beliefs and symbolic reasoning"""
    print("\n" + "=" * 70)
    print("EXAMPLE 3: Belief Reasoning (Symbolic Handler)")
    print("=" * 70)
    
    from symbolic_handler import SymbolicProcessor, Belief, TruthValue
    
    processor = SymbolicProcessor()
    
    # Add some initial beliefs
    beliefs = [
        Belief(
            content="cat(tom) --> animal",
            truth_value=TruthValue(0.9, 0.95),
            source="observation"
        ),
        Belief(
            content="animal --> living_thing",
            truth_value=TruthValue(0.95, 0.90),
            source="general_knowledge"
        ),
        Belief(
            content="living_thing --> mortal",
            truth_value=TruthValue(0.8, 0.85),
            source="philosophy"
        ),
    ]
    
    print("\nAdding beliefs:")
    for belief in beliefs:
        belief_id = processor.add_belief(belief)
        print(f"  {belief_id}: {belief.content}")
        print(f"    Truth value: {belief.truth_value}")
    
    # Apply deduction rule
    print("\n\nApplying deduction rule:")
    print("  (cat(tom) --> animal) & (animal --> living_thing)")
    result = processor.apply_rule("deduction", beliefs[0], beliefs[1])
    if result:
        print(f"  Deduced: {result.content}")
        print(f"  Truth value: {result.truth_value}")
        print(f"  Expectation: {result.truth_value.expectation():.2f}")
    
    # Query beliefs
    print("\n\nQuerying beliefs:")
    queries = [
        "cat(tom) --> animal",
        "animal --> living_thing",
    ]
    for query in queries:
        result = processor.query(query)
        if result:
            print(f"  Query: {query}")
            print(f"  Result: {result.content}")
            print(f"  Confidence: {result.truth_value.confidence:.1%}")
    
    # Show reasoning trace
    print("\n\nReasoning trace:")
    for line in processor.get_reasoning_trace():
        print(f"  {line}")


# ============================================================================
# EXAMPLE 4: Using the Flask API (REST Interface)
# ============================================================================

def example_flask_api():
    """Use the REST API for agent communication"""
    print("\n" + "=" * 70)
    print("EXAMPLE 4: Flask API (REST Interface)")
    print("=" * 70)
    
    BASE_URL = "http://localhost:5000"
    
    try:
        # Get API status
        print("\nGetting API status...")
        response = requests.get(f"{BASE_URL}/status")
        print(f"  Status: {response.status_code}")
        status = response.json()
        print(f"  Agent: {status['agent']['name']}")
        
        # Format an expression
        print("\n\nFormatting expression via API...")
        response = requests.post(
            f"{BASE_URL}/format",
            json={"expression": "(remember task1 cleanup_bedroom)"}
        )
        if response.status_code == 200:
            result = response.json()
            print(f"  Input: {result['input']}")
            print(f"  Output: {result['output']}")
        
        # Create and execute a task
        print("\n\nExecuting task via API...")
        response = requests.post(
            f"{BASE_URL}/task",
            json={
                "description": "Simple calculation",
                "expression": "(+ 5 3)"
            }
        )
        if response.status_code == 200:
            task = response.json()
            print(f"  Task ID: {task['task_id']}")
            print(f"  Status: {task['status']}")
            print(f"  Result: {task['result']}")
        
        # Store something in memory
        print("\n\nStoring in memory via API...")
        response = requests.post(
            f"{BASE_URL}/memory",
            json={"key": "preference", "value": "dark_mode"}
        )
        if response.status_code == 200:
            print(f"  Stored: {response.json()['key']}")
        
        # Retrieve from memory
        print("\n\nRetrieving from memory via API...")
        response = requests.get(
            f"{BASE_URL}/memory",
            params={"key": "preference"}
        )
        if response.status_code == 200:
            memory = response.json()
            print(f"  Retrieved: {memory}")
        
        # Send a message
        print("\n\nSending message via API...")
        response = requests.post(
            f"{BASE_URL}/message",
            json={"message": "User action: Task completed"}
        )
        if response.status_code == 200:
            msg_resp = response.json()
            print(f"  Received: {msg_resp['received']}")
            print(f"  Message: {msg_resp['message']}")
        
    except requests.exceptions.ConnectionError:
        print("  ERROR: Cannot connect to Flask API")
        print("  Start the API first: python3 api_communication.py")
    except Exception as e:
        print(f"  ERROR: {e}")


# ============================================================================
# EXAMPLE 5: Complete Workflow - Agent Task Processing
# ============================================================================

def example_complete_workflow():
    """Complete workflow: Input → Format → Execute → Store"""
    print("\n" + "=" * 70)
    print("EXAMPLE 5: Complete Workflow")
    print("=" * 70)
    
    from api_communication import OutputFormatter, TaskExecutor
    from symbolic_handler import SymbolicProcessor, Belief, TruthValue
    
    # Initialize components
    formatter = OutputFormatter()
    executor = TaskExecutor()
    processor = SymbolicProcessor()
    
    # Scenario: User sends a command
    user_input = "(remember user_context afternoon)"
    print(f"\nUser input: {user_input}")
    
    # Step 1: Format to human-readable
    readable = formatter.format_to_readable(user_input)
    print(f"Step 1 - Format: {readable}")
    
    # Step 2: Create task
    task = executor.create_task("User command", user_input)
    print(f"Step 2 - Create task: {task.id}")
    
    # Step 3: Execute task
    success, result = executor.execute_task(task.id)
    print(f"Step 3 - Execute: {result}")
    
    # Step 4: Store belief with truth value
    belief = Belief(
        content=f"user_context_is_afternoon",
        truth_value=TruthValue(0.95, 0.90),
        source="user_input"
    )
    belief_id = processor.add_belief(belief)
    print(f"Step 4 - Store belief: {belief_id}")
    
    # Step 5: Query the stored information
    query_result = processor.query("user_context_is_afternoon")
    if query_result:
        print(f"Step 5 - Query result: {query_result.content}")
        print(f"         Confidence: {query_result.truth_value.confidence:.1%}")
    
    print("\n✓ Workflow complete!")


# ============================================================================
# EXAMPLE 6: Integration with MeTTa Loop
# ============================================================================

def example_metta_integration():
    """Show how to integrate with MeTTa loop"""
    print("\n" + "=" * 70)
    print("EXAMPLE 6: MeTTa Loop Integration")
    print("=" * 70)
    
    print("""
Integration points in src_loop_ollama.metta:

1. Instead of IRC channel:
   (set-channel! http://localhost:5000)
   
2. Format output before sending:
   (py-call (api_communication.formatter.format_to_readable $expr))
   
3. Execute tasks:
   (py-call (api_communication.executor.execute_task $task_expr))
   
4. Store beliefs with truth values:
   (py-call (symbolic_handler.processor.add_belief $belief))
   
5. Query beliefs:
   (py-call (symbolic_handler.processor.query $query))

Example MeTTa code:

  (= (agent_turn)
     (progn
       ; Receive input
       (set! $input (receive-from-api))
       
       ; Format to readable
       (set! $readable (format-to-readable $input))
       
       ; Execute if task
       (if (task? $input)
           (progn
             (set! $result (execute-task $input))
             (send-to-api $result)))
       
       ; Store belief
       (add-belief $input (stv 0.85 0.90))))
    """)


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("\n")
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║                                                                    ║")
    print("║   OmegaClaw Integration Examples                                   ║")
    print("║   New Features: API Channel, Output Formatting, Task Execution    ║")
    print("║                                                                    ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    
    # Run examples
    example_output_formatting()
    example_task_execution()
    example_belief_reasoning()
    
    # Optional: API examples if server is running
    print("\n" + "=" * 70)
    print("Optional Examples (require running Flask server)")
    print("=" * 70)
    print("\nTo run API examples:")
    print("  1. In another terminal: python3 api_communication.py")
    print("  2. Then run this script again and choose to run API examples")
    
    # Ask user
    print("\n\nRun Flask API examples? (requires server running) [y/n]: ", end="")
    choice = input().lower()
    if choice == "y":
        example_flask_api()
    
    example_complete_workflow()
    example_metta_integration()
    
    print("\n" + "=" * 70)
    print("Examples complete!")
    print("=" * 70)
    print("\nNext steps:")
    print("  1. Start API server: python3 api_communication.py")
    print("  2. Update src_loop_ollama.metta with new API calls")
    print("  3. Test with web dashboard: http://localhost:8000")
    print("=" * 70 + "\n")
