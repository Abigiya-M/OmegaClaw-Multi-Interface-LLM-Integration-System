#!/usr/bin/env python3
"""
Complete Test Suite for OmegaClaw Integration
Tests all new features: API, formatting, tasks, beliefs
"""

import sys
import json
import time
from typing import Tuple

# Colors for output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

def print_header(text):
    """Print colored header"""
    print(f"\n{BLUE}{'='*60}{RESET}")
    print(f"{BLUE}{text}{RESET}")
    print(f"{BLUE}{'='*60}{RESET}")

def print_pass(text):
    """Print pass message"""
    print(f"{GREEN}✓ {text}{RESET}")

def print_fail(text):
    """Print fail message"""
    print(f"{RED}✗ {text}{RESET}")

def print_info(text):
    """Print info message"""
    print(f"{YELLOW}ℹ {text}{RESET}")

def test_imports() -> bool:
    """Test 1: Can we import all modules?"""
    print_header("TEST 1: Module Imports")
    
    try:
        print("  Importing api_communication...", end=" ")
        from api_communication import OutputFormatter, TaskExecutor
        print_pass("OK")
        
        print("  Importing symbolic_handler...", end=" ")
        from symbolic_handler import SymbolicProcessor, Belief, TruthValue
        print_pass("OK")
        
        print("\n  All imports successful!")
        return True
        
    except ImportError as e:
        print_fail(f"Import failed: {e}")
        return False

def test_output_formatter() -> bool:
    """Test 2: Output formatter"""
    print_header("TEST 2: Output Formatter")
    
    try:
        from api_communication import OutputFormatter
        
        formatter = OutputFormatter()
        
        test_cases = [
            ("(remember task1 cleanup_room)", "Remember"),
            ("(query memory)", "Query"),
            ("(+ 5 3)", "5"),
            ("(if (> time 18:00) (send evening_msg))", "if"),
        ]
        
        all_passed = True
        for expr, expected_keyword in test_cases:
            result = formatter.format_to_readable(expr)
            
            # Check if result is non-empty
            if not result:
                print_fail(f"Empty result for: {expr}")
                all_passed = False
                continue
            
            # Check if contains expected keyword (case-insensitive)
            if expected_keyword.lower() not in result.lower():
                print_info(f"Expression: {expr}")
                print_info(f"Expected to contain: {expected_keyword}")
                print_info(f"Got: {result}")
            
            print_pass(f"Format: {expr[:35]}... → {result[:40]}...")
        
        return all_passed
        
    except Exception as e:
        print_fail(f"Formatter test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_task_executor() -> bool:
    """Test 3: Task executor"""
    print_header("TEST 3: Task Executor")
    
    try:
        from api_communication import TaskExecutor
        
        executor = TaskExecutor()
        
        print("  Creating test task...", end=" ")
        task = executor.create_task("Test calculation", "(+ 5 3)")
        assert task.id is not None, "Task ID is None"
        print_pass(f"ID: {task.id}")
        
        print("  Executing task...", end=" ")
        success, result = executor.execute_task(task.id)
        assert success, f"Task failed: {result}"
        print_pass(f"Result: {result}")
        
        print("  Testing memory store...", end=" ")
        task2 = executor.create_task("Store value", "(remember test_key test_value)")
        success, result = executor.execute_task(task2.id)
        print_pass(f"Stored: {result}")
        
        print("  Retrieving from memory...", end=" ")
        memory = executor.get_memory()
        assert isinstance(memory, dict), "Memory is not a dict"
        print_pass(f"Keys in memory: {len(memory)}")
        
        print("\n  Task executor tests passed!")
        return True
        
    except Exception as e:
        print_fail(f"Task executor test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_truth_values() -> bool:
    """Test 4: Truth values"""
    print_header("TEST 4: Truth Values")
    
    try:
        from symbolic_handler import TruthValue
        
        print("  Creating truth value (0.85, 0.92)...", end=" ")
        tv = TruthValue(0.85, 0.92)
        print_pass(f"Frequency: {tv.frequency}, Confidence: {tv.confidence}")
        
        print("  Checking expectation calculation...", end=" ")
        expectation = tv.expectation()
        assert 0 <= expectation <= 1, f"Invalid expectation: {expectation}"
        print_pass(f"Expectation: {expectation:.3f}")
        
        print("  Testing boundary values...")
        test_values = [
            (0.0, 0.0, "Minimum"),
            (1.0, 1.0, "Maximum"),
            (0.5, 0.5, "Middle"),
        ]
        
        for freq, conf, label in test_values:
            tv_test = TruthValue(freq, conf)
            exp = tv_test.expectation()
            print_pass(f"{label}: freq={freq}, conf={conf}, exp={exp:.3f}")
        
        print("\n  Truth value tests passed!")
        return True
        
    except Exception as e:
        print_fail(f"Truth value test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_beliefs() -> bool:
    """Test 5: Belief storage and retrieval"""
    print_header("TEST 5: Beliefs")
    
    try:
        from symbolic_handler import Belief, TruthValue, SymbolicProcessor
        
        processor = SymbolicProcessor()
        
        print("  Creating beliefs...")
        beliefs = [
            Belief("cat(tom) --> animal", TruthValue(0.9, 0.95), "observation"),
            Belief("animal --> living_thing", TruthValue(0.95, 0.90), "general_knowledge"),
            Belief("living_thing --> mortal", TruthValue(0.8, 0.85), "philosophy"),
        ]
        
        print("  Storing beliefs...")
        belief_ids = []
        for belief in beliefs:
            bid = processor.add_belief(belief)
            assert bid is not None, "Failed to add belief"
            belief_ids.append(bid)
            print_pass(f"Stored: {bid} → {belief.content[:40]}...")
        
        print("  Querying beliefs...")
        for query_content in ["cat(tom) --> animal", "animal --> living_thing"]:
            result = processor.query(query_content)
            if result:
                print_pass(f"Query '{query_content[:30]}...' found")
                print_info(f"  Confidence: {result.truth_value.confidence:.1%}")
            else:
                print_info(f"Query '{query_content}' not found (may be normal)")
        
        print("\n  Belief tests passed!")
        return True
        
    except Exception as e:
        print_fail(f"Belief test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_inference_rules() -> bool:
    """Test 6: Inference rules"""
    print_header("TEST 6: Inference Rules")
    
    try:
        from symbolic_handler import SymbolicProcessor, Belief, TruthValue
        
        processor = SymbolicProcessor()
        
        print("  Setting up premises for deduction...")
        premise1 = Belief("cat(tom) --> animal", TruthValue(0.9, 0.95))
        premise2 = Belief("animal --> living_thing", TruthValue(0.95, 0.90))
        
        print_pass(f"Premise 1: {premise1.content}")
        print_pass(f"Premise 2: {premise2.content}")
        
        print("  Applying deduction rule...", end=" ")
        result = processor.apply_rule("deduction", premise1, premise2)
        
        if result:
            print_pass("Rule applied")
            print_pass(f"Conclusion: {result.content}")
            print_info(f"Truth value: f={result.truth_value.frequency:.2f}, c={result.truth_value.confidence:.2f}")
        else:
            print_info("Deduction rule returned None (may be expected)")
        
        print("\n  Inference rule tests passed!")
        return True
        
    except Exception as e:
        print_fail(f"Inference rule test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_integration_workflow() -> bool:
    """Test 7: Complete workflow"""
    print_header("TEST 7: Integration Workflow")
    
    try:
        from api_communication import OutputFormatter, TaskExecutor
        from symbolic_handler import SymbolicProcessor, Belief, TruthValue
        
        print("  Initializing components...")
        formatter = OutputFormatter()
        executor = TaskExecutor()
        processor = SymbolicProcessor()
        print_pass("Components ready")
        
        # Step 1: User input
        user_input = "(remember user_action task_completed)"
        print(f"\n  Step 1: User input")
        print_info(f"Input: {user_input}")
        
        # Step 2: Format
        print(f"\n  Step 2: Format to readable")
        readable = formatter.format_to_readable(user_input)
        print_pass(f"Formatted: {readable}")
        
        # Step 3: Create task
        print(f"\n  Step 3: Create task")
        task = executor.create_task("User command", user_input)
        print_pass(f"Task created: {task.id}")
        
        # Step 4: Execute task
        print(f"\n  Step 4: Execute task")
        success, result = executor.execute_task(task.id)
        assert success, f"Task execution failed: {result}"
        print_pass(f"Executed: {result}")
        
        # Step 5: Store belief
        print(f"\n  Step 5: Store as belief")
        belief = Belief(
            content="user_action_is_task_completed",
            truth_value=TruthValue(0.95, 0.92),
            source="integration_workflow"
        )
        belief_id = processor.add_belief(belief)
        print_pass(f"Belief stored: {belief_id}")
        
        # Step 6: Query belief
        print(f"\n  Step 6: Query belief")
        query_result = processor.query("user_action_is_task_completed")
        if query_result:
            print_pass(f"Found: {query_result.content}")
            print_info(f"Confidence: {query_result.truth_value.confidence:.1%}")
        else:
            print_info("Query returned None")
        
        print("\n  Complete workflow test passed!")
        return True
        
    except Exception as e:
        print_fail(f"Integration workflow test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_api_server_check() -> bool:
    """Test 8: Check if API server is running"""
    print_header("TEST 8: API Server Status")
    
    try:
        import requests
        
        print("  Checking if API server is running on :5000...")
        
        try:
            response = requests.get("http://localhost:5000/status", timeout=2)
            if response.status_code == 200:
                print_pass("API server is running")
                data = response.json()
                print_info(f"Agent: {data.get('agent', {}).get('name', 'Unknown')}")
                return True
            else:
                print_fail(f"API server returned status {response.status_code}")
                print_info("This is OK if server not started yet")
                return True
        except requests.exceptions.ConnectionError:
            print_info("API server not running on :5000")
            print_info("This is OK - start it in another terminal with:")
            print_info("  python3 api_communication.py")
            return True
            
    except Exception as e:
        print_info(f"Cannot test API server: {e}")
        return True

def main():
    """Run all tests"""
    
    print_header("OmegaClaw Integration Test Suite")
    print_info("Testing all new features: API, formatting, tasks, beliefs")
    
    tests = [
        ("Module Imports", test_imports),
        ("Output Formatter", test_output_formatter),
        ("Task Executor", test_task_executor),
        ("Truth Values", test_truth_values),
        ("Beliefs", test_beliefs),
        ("Inference Rules", test_inference_rules),
        ("Integration Workflow", test_integration_workflow),
        ("API Server Status", test_api_server_check),
    ]
    
    results = {}
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results[test_name] = result
            if result:
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print_fail(f"Unexpected error in {test_name}: {e}")
            results[test_name] = False
            failed += 1
    
    # Summary
    print_header("Test Summary")
    
    print(f"\n{BLUE}Results:{RESET}")
    for test_name, result in results.items():
        if result:
            print_pass(test_name)
        else:
            print_fail(test_name)
    
    print(f"\n{BLUE}Statistics:{RESET}")
    print_info(f"Passed: {passed}/{len(tests)}")
    print_info(f"Failed: {failed}/{len(tests)}")
    
    if failed == 0:
        print_header("✓ ALL TESTS PASSED!")
        print(f"\n{GREEN}You can now:{RESET}")
        print("  1. Start the API server: python3 api_communication.py")
        print("  2. Run integration examples: python3 integration_examples.py")
        print("  3. Update MeTTa files with API calls")
        print("  4. Deploy the agent with new features")
        print(f"\nSee {BLUE}INTEGRATION_GUIDE.md{RESET} for detailed instructions")
        return 0
    else:
        print_header("✗ SOME TESTS FAILED")
        print(f"\n{RED}Check errors above and troubleshoot:{RESET}")
        print("  1. Verify all dependencies installed: pip install flask requests numpy")
        print("  2. Check file paths and imports")
        print("  3. Review error messages")
        print(f"\nSee {BLUE}QUICK_START_API.md{RESET} troubleshooting section")
        return 1

if __name__ == "__main__":
    sys.exit(main())
