#!/usr/bin/env python3
"""
OmegaClaw Rich Terminal Interface
==================================

A beautiful, streaming-capable CLI for interacting with OmegaClaw agents.
Replaces basic terminal I/O with rich formatting, progress indicators, and real-time updates.

Features:
- Live streaming responses from LLM
- Formatted skill execution output
- Memory recall visualization
- Error highlighting
- Agent state display
- Conversation history

Usage:
    python3 omegaclaw_terminal_ui.py --channel "#my_channel" --agent-name "MyOmega"
"""

import sys
import time
from typing import Optional
from datetime import datetime
from dataclasses import dataclass

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.syntax import Syntax
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.markdown import Markdown
    from rich.live import Live
    from rich.text import Text
    from rich.align import Align
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("ERROR: rich library not installed. Install with: pip install rich")
    sys.exit(1)


# ============================================================================
# Configuration & Colors
# ============================================================================

COLORS = {
    "prompt": "cyan",
    "response": "green",
    "skill": "yellow",
    "error": "red",
    "memory": "magenta",
    "info": "blue",
    "success": "green bold",
    "warning": "orange_red1",
}

ICONS = {
    "agent": "🤖",
    "human": "👤",
    "memory": "💾",
    "skill": "⚙️",
    "error": "❌",
    "success": "✅",
    "thinking": "🧠",
    "search": "🔍",
}


# ============================================================================
# Console Setup
# ============================================================================

console = Console(
    record=False,
    force_terminal=True,
    width=120,
    legacy_windows=False,
)


# ============================================================================
# Rich Component Functions
# ============================================================================

def print_header(title: str, subtitle: Optional[str] = None):
    """Print formatted header."""
    console.print()
    console.print(
        Panel(
            f"[bold {COLORS['info']}]{title}[/]",
            subtitle=subtitle or "",
            style="bold blue",
            expand=False,
        )
    )
    console.print()


def print_agent_state(agent_name: str, status: str, iteration: int, loops_remaining: int):
    """Display agent state in a table."""
    table = Table(title=f"{ICONS['agent']} Agent Status", show_header=False)
    table.add_row("Agent Name", f"[{COLORS['info']}]{agent_name}[/]")
    table.add_row("Status", f"[{COLORS['success']}]{status}[/]")
    table.add_row("Iteration", f"[{COLORS['info']}]{iteration}[/]")
    table.add_row("Loops Remaining", f"[{COLORS['info']}]{loops_remaining}[/]")
    table.add_row("Timestamp", f"[{COLORS['info']}]{datetime.now().strftime('%H:%M:%S')}[/]")
    console.print(table)
    console.print()


def print_human_message(message: str, source: str = "IRC"):
    """Print incoming human message."""
    panel = Panel(
        f"[{COLORS['prompt']}]{message}[/]",
        title=f"{ICONS['human']} Human Message ({source})",
        border_style=COLORS['prompt'],
    )
    console.print(panel)


def print_llm_thinking():
    """Show LLM is thinking."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]LLM is thinking..."),
        transient=True,
    ) as progress:
        progress.add_task("thinking", total=None)
        time.sleep(2)


def print_llm_response_streaming(response_text: str):
    """Print LLM response with syntax highlighting."""
    # Try to syntax-highlight if it looks like MeTTa code
    if response_text.strip().startswith("("):
        try:
            syntax = Syntax(
                response_text,
                "scheme",  # MeTTa is Lisp-like
                theme="monokai",
                line_numbers=False,
                background_color="default",
            )
            panel = Panel(
                syntax,
                title=f"{ICONS['agent']} LLM Response",
                border_style=COLORS['response'],
            )
        except Exception:
            # Fallback to plain text
            panel = Panel(
                f"[{COLORS['response']}]{response_text}[/]",
                title=f"{ICONS['agent']} LLM Response",
                border_style=COLORS['response'],
            )
    else:
        panel = Panel(
            f"[{COLORS['response']}]{response_text}[/]",
            title=f"{ICONS['agent']} LLM Response",
            border_style=COLORS['response'],
        )

    console.print(panel)


def print_skill_execution(skill_name: str, args: str, result: Optional[str] = None):
    """Print skill being executed."""
    skill_text = f"{skill_name} {args}"

    if result is None:
        # Executing
        table = Table(show_header=False, box=None)
        table.add_row(f"[{COLORS['skill']}]Skill[/]", f"[yellow]{skill_text}[/]")
        console.print(table)
    else:
        # Completed
        result_color = COLORS['success'] if not result.startswith("ERROR") else COLORS['error']
        table = Table(show_header=False, box=None)
        table.add_row(f"[{COLORS['skill']}]Skill[/]", f"[yellow]{skill_text}[/]")
        table.add_row(f"[{COLORS['skill']}]Result[/]", f"[{result_color}]{result}[/]")
        console.print(table)


def print_memory_recall(query: str, results: list):
    """Display memory recall results."""
    if not results:
        console.print(f"[{COLORS['memory']}]{ICONS['memory']} Query '{query}': No matches[/]")
        return

    table = Table(
        title=f"{ICONS['memory']} Memory Recall - '{query}'",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("Timestamp", style=COLORS['info'])
    table.add_column("Content", style=COLORS['memory'])
    table.add_column("Confidence", style=COLORS['info'])

    for item in results:
        timestamp = item.get("timestamp", "unknown")
        content = item.get("content", "")[:60] + "..."
        confidence = item.get("confidence", 0.0)
        table.add_row(timestamp, content, f"{confidence:.2%}")

    console.print(table)
    console.print()


def print_error(error_type: str, message: str, details: Optional[str] = None):
    """Print formatted error message."""
    error_text = f"[{COLORS['error']}]{ICONS['error']} {error_type}: {message}[/]"
    if details:
        error_text += f"\n[dim]{details}[/]"

    panel = Panel(
        error_text,
        title="Error",
        border_style=COLORS['error'],
        expand=False,
    )
    console.print(panel)


def print_success(title: str, message: str):
    """Print success message."""
    panel = Panel(
        f"[{COLORS['success']}]{message}[/]",
        title=title,
        border_style=COLORS['success'],
    )
    console.print(panel)


def print_reasoning_trace(statements: list):
    """Display NAL/PLN reasoning trace."""
    if not statements:
        return

    console.print(f"\n[bold {COLORS['info']}]{ICONS['thinking']} Reasoning Trace[/]\n")

    for i, stmt in enumerate(statements, 1):
        premise = stmt.get("premise", "?")
        rule = stmt.get("rule", "?")
        conclusion = stmt.get("conclusion", "?")
        confidence = stmt.get("confidence", 0.0)

        # Format as a reasoning step
        step_text = f"""
[{COLORS['info']}]{i}. Premise:[/] {premise}
   [cyan]Rule:[/] {rule}
   [green]→ Conclusion:[/] {conclusion}
   [yellow]Confidence:[/] {confidence:.2%}
"""
        console.print(step_text)

    console.print()


def print_conversation_summary(messages: int, skills_used: int, time_elapsed: float):
    """Print session summary."""
    summary = f"""
[bold cyan]═══════════════════════════════[/]
[bold {COLORS['success']}]Session Summary[/]
[bold cyan]═══════════════════════════════[/]

Messages Processed:  [{COLORS['info']}]{messages}[/]
Skills Executed:     [{COLORS['info']}]{skills_used}[/]
Time Elapsed:        [{COLORS['info']}]{time_elapsed:.1f}s[/]

[dim]Thank you for using OmegaClaw![/]
"""
    console.print(summary)


# ============================================================================
# Interactive Dialog Components
# ============================================================================

def prompt_for_input(prompt_text: str = "You") -> str:
    """Get user input with formatting."""
    text = Text.assemble("🎯 ", (prompt_text, f"{COLORS['prompt']} bold"))
    console.print(text, end=" ")
    return input()


def select_from_list(title: str, items: list) -> Optional[str]:
    """Interactive list selection."""
    console.print(f"\n[bold {COLORS['info']}]{title}[/]\n")

    for i, item in enumerate(items, 1):
        console.print(f"  [{COLORS['info']}]{i}[/] {item}")

    console.print()
    choice = console.input(f"[{COLORS['prompt']}]Select (1-{len(items)}): [/]")

    try:
        idx = int(choice) - 1
        if 0 <= idx < len(items):
            return items[idx]
    except ValueError:
        pass

    return None


def show_live_metrics(metrics: dict):
    """Display live-updating metrics."""
    lines = []
    for key, value in metrics.items():
        lines.append(f"[{COLORS['info']}]{key}:[/] [yellow]{value}[/]")

    panel = Panel("\n".join(lines), title="Live Metrics", border_style=COLORS['info'])
    console.print(panel)


def generate_response(message: str) -> str:
    """Generate a response using local Ollama when available."""
    if REQUESTS_AVAILABLE:
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=2)
            models = resp.json().get("models", []) if resp.status_code == 200 else []
            model_name = models[0]["name"] if models else "phi3.5:latest"

            payload = {
                "model": model_name,
                "prompt": (
                    "You are OmegaClaw, a neural-symbolic AI agent. "
                    f"User says: {message}\n\nRespond briefly and helpfully:"
                ),
                "stream": False,
                "options": {"temperature": 0.7, "num_predict": 120},
            }
            r = requests.post("http://localhost:11434/api/generate", json=payload, timeout=40)
            if r.status_code == 200:
                data = r.json()
                text = data.get("response", "").strip()
                if text:
                    return text
        except Exception:
            pass

    # Friendly fallback if Ollama isn't available.
    msg_lower = message.lower()
    if any(word in msg_lower for word in ["hello", "hi", "hey"]):
        return "Hello! I'm OmegaClaw. How can I help?"
    return f"Acknowledged: {message}"


# ============================================================================
# Example Usage / Test Harness
# ============================================================================

def main():
    """Interactive terminal chat mode."""

    print_header("OmegaClaw Terminal Interface", "Interactive Chat")
    print_success(
        "Interactive Mode",
        "Type a message and press Enter. Type 'exit' or 'quit' to leave."
    )

    agent_name = "OmegaClaw-1"
    iteration = 0
    start_time = time.time()

    while True:
        print_agent_state(agent_name, "Ready", iteration, loops_remaining=999)
        user_message = prompt_for_input("You")
        if user_message.strip().lower() in {"exit", "quit", "q"}:
            break

        print_human_message(user_message, source="Terminal")
        print_llm_thinking()
        response = generate_response(user_message)
        print_llm_response_streaming(response)

        iteration += 1
        console.print()

    print_conversation_summary(
        messages=iteration,
        skills_used=iteration,
        time_elapsed=time.time() - start_time,
    )


if __name__ == "__main__":
    main()
