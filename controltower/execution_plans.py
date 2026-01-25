"""
Execution Plans Module

Generates detailed execution plans for Factory and other buildings.
Control Tower creates these plans after the planning loop completes.

Key Classes:
- FactoryExecutionPlan: Complete execution plan for Factory
- PhaseDefinition: Individual phase of work
- StationAssignment: Station allocation for work
- ThresholdConfig: Execution thresholds
- EscalationConfig: Escalation rules
"""

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime
import json


@dataclass
class PhaseDefinition:
    """
    Individual phase of work in an execution plan.
    
    Each phase represents a discrete unit of work that will be
    executed by a specific station in Factory.
    """
    name: str
    description: str
    station: str  # Which factory station handles this phase
    estimated_time_minutes: int
    estimated_cost_dollars: float
    success_criteria: list[str]
    dependencies: list[str] = field(default_factory=list)  # Other phases needed first
    
    def to_dict(self) -> dict:
        """Convert phase to dictionary format."""
        return {
            "name": self.name,
            "description": self.description,
            "station": self.station,
            "estimated_time_minutes": self.estimated_time_minutes,
            "estimated_cost_dollars": self.estimated_cost_dollars,
            "success_criteria": self.success_criteria,
            "dependencies": self.dependencies
        }
    
    def validate(self) -> bool:
        """
        Validate phase definition.
        
        Returns:
            True if valid, False otherwise
        """
        if not self.name or not self.description:
            return False
        if not self.station:
            return False
        if self.estimated_time_minutes <= 0:
            return False
        if self.estimated_cost_dollars < 0:
            return False
        if not self.success_criteria:
            return False
        return True


@dataclass
class StationAssignment:
    """
    Assignment of work to a specific Factory station.
    
    Defines which station handles which phases and what
    resources are allocated.
    """
    station_name: str
    phases: list[str]  # Phase names assigned to this station
    estimated_total_time_minutes: int
    estimated_total_cost_dollars: float
    priority: str = "normal"  # "low", "normal", "high", "urgent"
    
    def to_dict(self) -> dict:
        """Convert station assignment to dictionary format."""
        return {
            "station_name": self.station_name,
            "phases": self.phases,
            "estimated_total_time_minutes": self.estimated_total_time_minutes,
            "estimated_total_cost_dollars": self.estimated_total_cost_dollars,
            "priority": self.priority
        }
    
    def validate(self) -> bool:
        """
        Validate station assignment.
        
        Returns:
            True if valid, False otherwise
        """
        if not self.station_name:
            return False
        if not self.phases:
            return False
        if self.estimated_total_time_minutes <= 0:
            return False
        if self.estimated_total_cost_dollars < 0:
            return False
        if self.priority not in ["low", "normal", "high", "urgent"]:
            return False
        return True


@dataclass
class ThresholdConfig:
    """
    Execution thresholds for monitoring and escalation.
    
    Defines limits for time, cost, turns, and quality that
    trigger escalation if exceeded.
    """
    max_time_minutes: int
    max_cost_dollars: float
    max_turns: int
    quality_threshold: float = 0.8  # Minimum quality score (0.0-1.0)
    
    def to_dict(self) -> dict:
        """Convert threshold config to dictionary format."""
        return {
            "max_time_minutes": self.max_time_minutes,
            "max_cost_dollars": self.max_cost_dollars,
            "max_turns": self.max_turns,
            "quality_threshold": self.quality_threshold
        }
    
    def validate(self) -> bool:
        """
        Validate threshold configuration.
        
        Returns:
            True if valid, False otherwise
        """
        if self.max_time_minutes <= 0:
            return False
        if self.max_cost_dollars <= 0:
            return False
        if self.max_turns <= 0:
            return False
        if not (0.0 <= self.quality_threshold <= 1.0):
            return False
        return True


@dataclass
class EscalationConfig:
    """
    Escalation rules for handling threshold violations.
    
    Defines what actions to take when thresholds are exceeded.
    """
    time_exceeded_action: str = "notify"  # "notify", "extend", "abort"
    cost_exceeded_action: str = "abort"
    turns_exceeded_action: str = "route_repair"
    quality_failed_action: str = "route_repair"
    max_extensions: int = 2
    notify_user: bool = True
    
    def to_dict(self) -> dict:
        """Convert escalation config to dictionary format."""
        return {
            "time_exceeded_action": self.time_exceeded_action,
            "cost_exceeded_action": self.cost_exceeded_action,
            "turns_exceeded_action": self.turns_exceeded_action,
            "quality_failed_action": self.quality_failed_action,
            "max_extensions": self.max_extensions,
            "notify_user": self.notify_user
        }
    
    def validate(self) -> bool:
        """
        Validate escalation configuration.
        
        Returns:
            True if valid, False otherwise
        """
        valid_actions = ["notify", "extend", "abort", "route_repair", "escalate_user"]
        
        if self.time_exceeded_action not in valid_actions:
            return False
        if self.cost_exceeded_action not in valid_actions:
            return False
        if self.turns_exceeded_action not in valid_actions:
            return False
        if self.quality_failed_action not in valid_actions:
            return False
        if self.max_extensions < 0:
            return False
        return True


@dataclass
class FactoryExecutionPlan:
    """
    Complete execution plan for Factory.
    
    Generated by Control Tower after planning loop completes.
    Contains all information Factory needs to execute work.
    """
    plan_id: str
    directive_id: str
    goal: str
    phases: list[PhaseDefinition]
    station_assignments: list[StationAssignment]
    thresholds: ThresholdConfig
    escalation_rules: EscalationConfig
    success_criteria: list[str]
    created_at: Optional[str] = None
    approved_at: Optional[str] = None
    
    def __post_init__(self):
        """Initialize timestamps if not provided."""
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
    
    def to_dict(self) -> dict:
        """
        Convert execution plan to dictionary format.
        
        Returns:
            Dictionary representation suitable for JSON serialization
        """
        return {
            "plan_id": self.plan_id,
            "directive_id": self.directive_id,
            "goal": self.goal,
            "phases": [phase.to_dict() for phase in self.phases],
            "station_assignments": [sa.to_dict() for sa in self.station_assignments],
            "thresholds": self.thresholds.to_dict(),
            "escalation_rules": self.escalation_rules.to_dict(),
            "success_criteria": self.success_criteria,
            "created_at": self.created_at,
            "approved_at": self.approved_at
        }
    
    def to_json(self) -> str:
        """
        Convert execution plan to JSON string.
        
        Returns:
            JSON string representation
        """
        return json.dumps(self.to_dict(), indent=2)
    
    def validate(self) -> bool:
        """
        Validate the entire execution plan.
        
        Checks:
        - All required fields are present
        - All phases are valid
        - All station assignments are valid
        - Thresholds are valid
        - Escalation rules are valid
        - Phase dependencies are satisfied
        - Station assignments match phases
        
        Returns:
            True if plan is valid, False otherwise
        """
        # Check required fields
        if not self.plan_id or not self.directive_id:
            return False
        if not self.goal:
            return False
        if not self.phases:
            return False
        if not self.station_assignments:
            return False
        if not self.success_criteria:
            return False
        
        # Validate all phases
        for phase in self.phases:
            if not phase.validate():
                return False
        
        # Validate all station assignments
        for assignment in self.station_assignments:
            if not assignment.validate():
                return False
        
        # Validate thresholds
        if not self.thresholds.validate():
            return False
        
        # Validate escalation rules
        if not self.escalation_rules.validate():
            return False
        
        # Check phase dependencies
        phase_names = {phase.name for phase in self.phases}
        for phase in self.phases:
            for dep in phase.dependencies:
                if dep not in phase_names:
                    return False
        
        # Check station assignments match phases
        assigned_phases = set()
        for assignment in self.station_assignments:
            for phase_name in assignment.phases:
                if phase_name not in phase_names:
                    return False
                assigned_phases.add(phase_name)
        
        # All phases should be assigned
        if assigned_phases != phase_names:
            return False
        
        return True
    
    def get_total_estimated_time(self) -> int:
        """
        Calculate total estimated time across all phases.
        
        Returns:
            Total estimated time in minutes
        """
        return sum(phase.estimated_time_minutes for phase in self.phases)
    
    def get_total_estimated_cost(self) -> float:
        """
        Calculate total estimated cost across all phases.
        
        Returns:
            Total estimated cost in dollars
        """
        return sum(phase.estimated_cost_dollars for phase in self.phases)
    
    def get_phase_by_name(self, name: str) -> Optional[PhaseDefinition]:
        """
        Get a phase by name.
        
        Args:
            name: Phase name to find
            
        Returns:
            PhaseDefinition if found, None otherwise
        """
        for phase in self.phases:
            if phase.name == name:
                return phase
        return None
    
    def get_phases_for_station(self, station: str) -> list[PhaseDefinition]:
        """
        Get all phases assigned to a specific station.
        
        Args:
            station: Station name
            
        Returns:
            List of phases for that station
        """
        return [phase for phase in self.phases if phase.station == station]


def create_execution_plan(
    plan_id: str,
    directive_id: str,
    goal: str,
    phases: list[dict],
    thresholds: dict,
    escalation_rules: dict,
    success_criteria: list[str]
) -> FactoryExecutionPlan:
    """
    Factory function to create an execution plan from dictionaries.
    
    Args:
        plan_id: Unique plan identifier
        directive_id: Associated directive ID
        goal: Goal description
        phases: List of phase dictionaries
        thresholds: Threshold configuration dictionary
        escalation_rules: Escalation rules dictionary
        success_criteria: List of success criteria
        
    Returns:
        FactoryExecutionPlan instance
    """
    # Convert phase dictionaries to PhaseDefinition objects
    phase_objects = []
    for phase_dict in phases:
        phase = PhaseDefinition(
            name=phase_dict["name"],
            description=phase_dict["description"],
            station=phase_dict["station"],
            estimated_time_minutes=phase_dict["estimated_time_minutes"],
            estimated_cost_dollars=phase_dict["estimated_cost_dollars"],
            success_criteria=phase_dict["success_criteria"],
            dependencies=phase_dict.get("dependencies", [])
        )
        phase_objects.append(phase)
    
    # Create station assignments by grouping phases by station
    station_map = {}
    for phase in phase_objects:
        if phase.station not in station_map:
            station_map[phase.station] = {
                "phases": [],
                "time": 0,
                "cost": 0.0
            }
        station_map[phase.station]["phases"].append(phase.name)
        station_map[phase.station]["time"] += phase.estimated_time_minutes
        station_map[phase.station]["cost"] += phase.estimated_cost_dollars
    
    station_assignments = []
    for station_name, data in station_map.items():
        assignment = StationAssignment(
            station_name=station_name,
            phases=data["phases"],
            estimated_total_time_minutes=data["time"],
            estimated_total_cost_dollars=data["cost"]
        )
        station_assignments.append(assignment)
    
    # Create threshold config
    threshold_config = ThresholdConfig(
        max_time_minutes=thresholds["max_time_minutes"],
        max_cost_dollars=thresholds["max_cost_dollars"],
        max_turns=thresholds["max_turns"],
        quality_threshold=thresholds.get("quality_threshold", 0.8)
    )
    
    # Create escalation config
    escalation_config = EscalationConfig(
        time_exceeded_action=escalation_rules.get("time_exceeded_action", "notify"),
        cost_exceeded_action=escalation_rules.get("cost_exceeded_action", "abort"),
        turns_exceeded_action=escalation_rules.get("turns_exceeded_action", "route_repair"),
        quality_failed_action=escalation_rules.get("quality_failed_action", "route_repair"),
        max_extensions=escalation_rules.get("max_extensions", 2),
        notify_user=escalation_rules.get("notify_user", True)
    )
    
    # Create and return execution plan
    return FactoryExecutionPlan(
        plan_id=plan_id,
        directive_id=directive_id,
        goal=goal,
        phases=phase_objects,
        station_assignments=station_assignments,
        thresholds=threshold_config,
        escalation_rules=escalation_config,
        success_criteria=success_criteria
    )
