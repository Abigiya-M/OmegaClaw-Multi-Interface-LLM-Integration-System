"""
OmegaClaw Symbolic Expression Handler
======================================

Handles symbolic expressions (NAL/Nars-like format) with:
- Truth value representation (stv: strength, confidence)
- Belief storage and retrieval
- Reasoning with uncertainty
- Memory integration

Usage:
  from symbolic_handler import SymbolicProcessor, Belief, TruthValue
  
  processor = SymbolicProcessor()
  belief = Belief(
    content="cat(felis) --> animal",
    truth_value=TruthValue(0.9, 0.95),
    timestamp=time.time()
  )
  processor.add_belief(belief)
  result = processor.query("animal(felis)")
"""

import json
import time
import logging
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict, field
from enum import Enum
import re
from abc import ABC, abstractmethod


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# TRUTH VALUE REPRESENTATION (NAL-like)
# ============================================================================

@dataclass
class TruthValue:
    """
    Represents NAL truth value: (frequency, confidence)
    - frequency: How often something is true [0, 1]
    - confidence: How certain we are about frequency [0, 1]
    """
    frequency: float = 0.5
    confidence: float = 0.0
    
    def __post_init__(self):
        """Ensure values are in valid range"""
        self.frequency = max(0.0, min(1.0, self.frequency))
        self.confidence = max(0.0, min(1.0, self.confidence))
    
    def expectation(self) -> float:
        """
        Calculate expectation value
        E = frequency * confidence + 0.5 * (1 - confidence)
        """
        return self.frequency * self.confidence + 0.5 * (1 - self.confidence)
    
    def __str__(self) -> str:
        return f"(stv {self.frequency:.2f} {self.confidence:.2f})"
    
    def __repr__(self) -> str:
        return f"TruthValue({self.frequency:.2f}, {self.confidence:.2f})"


# ============================================================================
# BELIEF REPRESENTATION
# ============================================================================

class BeliefType(Enum):
    """Types of beliefs"""
    DECLARATIVE = "declarative"  # (S --> P)
    IMPLICATIVE = "implicative"  # (S ==> P)
    INTUITIVE = "intuitive"      # Intuitive belief
    UNCERTAIN = "uncertain"      # Uncertain belief


@dataclass
class Belief:
    """Represents a belief with truth value and metadata"""
    content: str                          # The belief statement
    truth_value: TruthValue = field(default_factory=TruthValue)
    belief_type: BeliefType = BeliefType.DECLARATIVE
    timestamp: float = field(default_factory=time.time)
    evidence_base: List[str] = field(default_factory=list)  # Supporting evidence
    source: str = "agent"                 # Source of belief
    confidence_level: str = "low"         # low, medium, high
    
    def is_certain(self) -> bool:
        """Is this belief sufficiently certain?"""
        return self.truth_value.confidence > 0.7
    
    def is_positive(self) -> bool:
        """Is this a positive belief?"""
        return self.truth_value.frequency > 0.5
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = {
            "content": self.content,
            "truth_value": asdict(self.truth_value),
            "type": self.belief_type.value,
            "timestamp": self.timestamp,
            "expectation": self.truth_value.expectation(),
            "is_certain": self.is_certain(),
            "is_positive": self.is_positive(),
        }
        return result
    
    def to_string(self) -> str:
        """Convert to human-readable string"""
        certainty = "certain" if self.is_certain() else "uncertain"
        polarity = "positive" if self.is_positive() else "negative"
        return (f"{self.content}\n"
                f"  Type: {self.belief_type.value}\n"
                f"  Certainty: {certainty} ({self.truth_value.confidence:.1%})\n"
                f"  Frequency: {self.truth_value.frequency:.1%}\n"
                f"  Expectation: {self.truth_value.expectation():.2f}")


# ============================================================================
# SYMBOLIC EXPRESSION PROCESSOR
# ============================================================================

class SymbolicProcessor:
    """Process and store symbolic expressions with reasoning"""
    
    def __init__(self):
        self.beliefs: Dict[str, Belief] = {}
        self.inference_rules: Dict[str, callable] = self._init_inference_rules()
        self.query_history: List[Dict[str, Any]] = []
        self.reasoning_trace: List[str] = []
    
    def _init_inference_rules(self) -> Dict[str, callable]:
        """Initialize inference rules"""
        return {
            "deduction": self._deduction,
            "induction": self._induction,
            "abduction": self._abduction,
            "analogy": self._analogy,
            "negation": self._negation,
        }
    
    def add_belief(self, belief: Belief) -> str:
        """Add belief to knowledge base"""
        belief_id = self._generate_id(belief.content)
        
        if belief_id in self.beliefs:
            # Update existing belief
            old = self.beliefs[belief_id]
            merged = self._merge_truth_values(old.truth_value, belief.truth_value)
            belief.truth_value = merged
            self.reasoning_trace.append(
                f"Updated belief: {belief.content}\n"
                f"  Old: {old.truth_value}\n"
                f"  New: {belief.truth_value}"
            )
        else:
            self.reasoning_trace.append(
                f"Added belief: {belief.content} {belief.truth_value}"
            )
        
        self.beliefs[belief_id] = belief
        logger.info(f"Belief added: {belief_id}")
        
        return belief_id
    
    def query(self, query_content: str) -> Optional[Belief]:
        """Query the knowledge base"""
        query_id = self._generate_id(query_content)
        
        # Direct match
        if query_id in self.beliefs:
            belief = self.beliefs[query_id]
            self.query_history.append({
                "query": query_content,
                "result": "direct_match",
                "belief": belief.to_dict(),
            })
            return belief
        
        # Pattern matching
        matching_beliefs = self._pattern_match(query_content)
        if matching_beliefs:
            best = max(matching_beliefs, key=lambda b: b.truth_value.expectation())
            self.query_history.append({
                "query": query_content,
                "result": "pattern_match",
                "matches": len(matching_beliefs),
                "best": best.to_dict(),
            })
            return best
        
        # No match
        self.query_history.append({
            "query": query_content,
            "result": "no_match",
        })
        return None
    
    def apply_rule(self, rule_name: str, belief1: Belief, belief2: Optional[Belief] = None) -> Optional[Belief]:
        """Apply inference rule"""
        if rule_name not in self.inference_rules:
            logger.warning(f"Unknown rule: {rule_name}")
            return None
        
        rule_func = self.inference_rules[rule_name]
        result = rule_func(belief1, belief2)
        
        if result:
            self.reasoning_trace.append(
                f"Applied {rule_name}: {belief1.content} "
                f"{'& ' + belief2.content if belief2 else ''} "
                f"→ {result.content}"
            )
        
        return result
    
    def _pattern_match(self, pattern: str) -> List[Belief]:
        """Find beliefs matching pattern"""
        matching = []
        pattern_parts = self._extract_pattern_parts(pattern)
        
        for belief in self.beliefs.values():
            if self._matches_pattern(belief.content, pattern_parts):
                matching.append(belief)
        
        return matching
    
    def _extract_pattern_parts(self, pattern: str) -> List[str]:
        """Extract parts of a query pattern"""
        # Simple tokenization: extract words and operators
        return re.findall(r'\w+|[=><]+|\?', pattern)
    
    def _matches_pattern(self, content: str, pattern_parts: List[str]) -> bool:
        """Check if content matches pattern"""
        # Simple substring matching for now
        for part in pattern_parts:
            if part != '?' and part not in content:
                return False
        return True
    
    def _merge_truth_values(self, tv1: TruthValue, tv2: TruthValue) -> TruthValue:
        """
        Merge two truth values
        Simple averaging for now (could implement NAL merging)
        """
        w1 = tv1.confidence
        w2 = tv2.confidence
        total_weight = w1 + w2
        
        if total_weight == 0:
            return TruthValue(0.5, 0.0)
        
        merged_freq = (tv1.frequency * w1 + tv2.frequency * w2) / total_weight
        merged_conf = min(1.0, total_weight / 2)
        
        return TruthValue(merged_freq, merged_conf)
    
    # Inference rules
    def _deduction(self, premise1: Belief, premise2: Optional[Belief]) -> Optional[Belief]:
        """
        Deduction: (S --> M) & (M --> P) ⇒ (S --> P)
        """
        if not premise2:
            return None
        
        # Extract middle term
        if "-->" in premise1.content and "-->" in premise2.content:
            p1_parts = premise1.content.split("-->")
            p2_parts = premise2.content.split("-->")
            
            if len(p1_parts) == 2 and len(p2_parts) == 2:
                if p1_parts[1].strip() == p2_parts[0].strip():
                    conclusion = f"{p1_parts[0].strip()} --> {p2_parts[1].strip()}"
                    
                    # Truth value calculation (simple multiplication for confidence)
                    new_freq = premise1.truth_value.frequency * premise2.truth_value.frequency
                    new_conf = premise1.truth_value.confidence * premise2.truth_value.confidence
                    
                    return Belief(
                        content=conclusion,
                        truth_value=TruthValue(new_freq, new_conf),
                        belief_type=BeliefType.IMPLICATIVE,
                        source="deduction"
                    )
        
        return None
    
    def _induction(self, premise1: Belief, premise2: Optional[Belief]) -> Optional[Belief]:
        """
        Induction: (S --> M) & (S --> P) ⇒ (P --> M)
        Reverse implication (less certain)
        """
        if not premise2:
            return None
        
        # Extract common subject
        if "-->" in premise1.content and "-->" in premise2.content:
            p1_parts = premise1.content.split("-->")
            p2_parts = premise2.content.split("-->")
            
            if len(p1_parts) == 2 and len(p2_parts) == 2:
                if p1_parts[0].strip() == p2_parts[0].strip():
                    conclusion = f"{p2_parts[1].strip()} --> {p1_parts[1].strip()}"
                    
                    # Lower confidence for induction
                    new_freq = premise1.truth_value.frequency * premise2.truth_value.frequency
                    new_conf = premise1.truth_value.confidence * premise2.truth_value.confidence * 0.5
                    
                    return Belief(
                        content=conclusion,
                        truth_value=TruthValue(new_freq, new_conf),
                        belief_type=BeliefType.IMPLICATIVE,
                        source="induction"
                    )
        
        return None
    
    def _abduction(self, premise1: Belief, premise2: Optional[Belief]) -> Optional[Belief]:
        """
        Abduction: (M --> P) & (S --> P) ⇒ (S --> M)
        """
        if not premise2:
            return None
        
        # Extract common consequent
        if "-->" in premise1.content and "-->" in premise2.content:
            p1_parts = premise1.content.split("-->")
            p2_parts = premise2.content.split("-->")
            
            if len(p1_parts) == 2 and len(p2_parts) == 2:
                if p1_parts[1].strip() == p2_parts[1].strip():
                    conclusion = f"{p2_parts[0].strip()} --> {p1_parts[0].strip()}"
                    
                    # Low confidence for abduction
                    new_freq = premise1.truth_value.frequency * premise2.truth_value.frequency
                    new_conf = premise1.truth_value.confidence * premise2.truth_value.confidence * 0.3
                    
                    return Belief(
                        content=conclusion,
                        truth_value=TruthValue(new_freq, new_conf),
                        belief_type=BeliefType.IMPLICATIVE,
                        source="abduction"
                    )
        
        return None
    
    def _analogy(self, premise1: Belief, premise2: Optional[Belief]) -> Optional[Belief]:
        """
        Analogy: (S <-> M) & (M --> P) ⇒ (S --> P)
        Weaker form of deduction
        """
        if not premise2:
            return None
        
        if "<-->" in premise1.content and "-->" in premise2.content:
            p1_parts = premise1.content.split("<-->")
            p2_parts = premise2.content.split("-->")
            
            if len(p1_parts) == 2 and len(p2_parts) == 2:
                if p1_parts[1].strip() == p2_parts[0].strip():
                    conclusion = f"{p1_parts[0].strip()} --> {p2_parts[1].strip()}"
                    
                    # Medium-low confidence for analogy
                    new_freq = premise1.truth_value.frequency * premise2.truth_value.frequency
                    new_conf = premise1.truth_value.confidence * premise2.truth_value.confidence * 0.6
                    
                    return Belief(
                        content=conclusion,
                        truth_value=TruthValue(new_freq, new_conf),
                        belief_type=BeliefType.IMPLICATIVE,
                        source="analogy"
                    )
        
        return None
    
    def _negation(self, premise1: Belief, premise2: Optional[Belief]) -> Optional[Belief]:
        """
        Negation: (S --> P) with low frequency ⇒ ¬(S --> P)
        """
        if premise1.truth_value.frequency < 0.3:
            negated = f"¬({premise1.content})"
            return Belief(
                content=negated,
                truth_value=TruthValue(1.0 - premise1.truth_value.frequency, 
                                     premise1.truth_value.confidence),
                belief_type=BeliefType.DECLARATIVE,
                source="negation"
            )
        return None
    
    def _generate_id(self, content: str) -> str:
        """Generate ID from belief content (for indexing)"""
        return content.lower().replace(" ", "_").replace("(", "").replace(")", "")
    
    def get_reasoning_trace(self) -> List[str]:
        """Get reasoning trace"""
        return self.reasoning_trace
    
    def clear_reasoning_trace(self) -> None:
        """Clear reasoning trace"""
        self.reasoning_trace = []
    
    def export_beliefs(self) -> List[Dict[str, Any]]:
        """Export all beliefs"""
        return [belief.to_dict() for belief in self.beliefs.values()]
    
    def import_beliefs(self, beliefs_data: List[Dict[str, Any]]) -> None:
        """Import beliefs"""
        for data in beliefs_data:
            belief = Belief(
                content=data.get("content", ""),
                truth_value=TruthValue(
                    data.get("frequency", 0.5),
                    data.get("confidence", 0.0)
                ),
                source=data.get("source", "imported")
            )
            self.add_belief(belief)


if __name__ == "__main__":
    # Example usage
    processor = SymbolicProcessor()
    
    print("=" * 70)
    print("Symbolic Expression Processor Demo")
    print("=" * 70)
    
    # Add beliefs
    b1 = Belief(
        content="cat(felis) --> animal",
        truth_value=TruthValue(0.9, 0.95),
    )
    b2 = Belief(
        content="animal --> living_thing",
        truth_value=TruthValue(0.95, 0.90),
    )
    
    processor.add_belief(b1)
    processor.add_belief(b2)
    
    print("\nBeliefs added:")
    print(f"  {b1.to_string()}")
    print(f"  {b2.to_string()}")
    
    # Apply deduction
    print("\n\nApplying deduction...")
    deduced = processor.apply_rule("deduction", b1, b2)
    if deduced:
        print(f"  Result: {deduced.to_string()}")
    
    # Query
    print("\n\nQuerying beliefs...")
    result = processor.query("cat(felis) --> animal")
    if result:
        print(f"  Found: {result.content}")
        print(f"  Truth value: {result.truth_value}")
    
    # Reasoning trace
    print("\n\nReasoning trace:")
    for line in processor.get_reasoning_trace():
        print(f"  {line}")
    
    print("\n" + "=" * 70)
