"""
Unit tests for execution_plans module.

Tests all dataclasses and their methods:
- PhaseDefinition
- StationAssignment
- ThresholdConfig
- EscalationConfig
- FactoryExecutionPlan
"""

import unittest
from datetime import datetime
import json

from controltower.execution_plans import (
    PhaseDefinition,
    StationAssignment,
    ThresholdConfig,
    EscalationConfig,
    FactoryExecutionPlan,
    create_execution_plan
)


class TestPhaseDefinition(unittest.TestCase):
    """Test PhaseDefinition dataclass."""
    
    def test_create_valid_phase(self):
        """Test creating a valid phase definition."""
        phase = PhaseDefinition(
            name="Setup Database",
            description="Initialize database schema",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Schema created", "Tables exist"],
            dependencies=[]
        )
        
        self.assertEqual(phase.name, "Setup Database")
        self.assertEqual(phase.station, "builder")
        self.assertEqual(phase.estimated_time_minutes, 10)
        self.assertEqual(len(phase.success_criteria), 2)
    
    def test_phase_to_dict(self):
        """Test converting phase to dictionary."""
        phase = PhaseDefinition(
            name="Test Phase",
            description="Test description",
            station="researcher",
            estimated_time_minutes=5,
            estimated_cost_dollars=0.25,
            success_criteria=["Done"],
            dependencies=["Setup"]
        )
        
        phase_dict = phase.to_dict()
        
        self.assertEqual(phase_dict["name"], "Test Phase")
        self.assertEqual(phase_dict["station"], "researcher")
        self.assertEqual(phase_dict["dependencies"], ["Setup"])
    
    def test_phase_validate_valid(self):
        """Test validation of valid phase."""
        phase = PhaseDefinition(
            name="Valid Phase",
            description="Valid description",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Success"]
        )
        
        self.assertTrue(phase.validate())
    
    def test_phase_validate_missing_name(self):
        """Test validation fails with missing name."""
        phase = PhaseDefinition(
            name="",
            description="Valid description",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Success"]
        )
        
        self.assertFalse(phase.validate())
    
    def test_phase_validate_invalid_time(self):
        """Test validation fails with invalid time."""
        phase = PhaseDefinition(
            name="Test",
            description="Valid description",
            station="builder",
            estimated_time_minutes=0,
            estimated_cost_dollars=0.50,
            success_criteria=["Success"]
        )
        
        self.assertFalse(phase.validate())
    
    def test_phase_validate_negative_cost(self):
        """Test validation fails with negative cost."""
        phase = PhaseDefinition(
            name="Test",
            description="Valid description",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=-1.0,
            success_criteria=["Success"]
        )
        
        self.assertFalse(phase.validate())
    
    def test_phase_validate_no_success_criteria(self):
        """Test validation fails without success criteria."""
        phase = PhaseDefinition(
            name="Test",
            description="Valid description",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=[]
        )
        
        self.assertFalse(phase.validate())
    
    def test_phase_validate_missing_description(self):
        """Test validation fails with missing description."""
        phase = PhaseDefinition(
            name="Test",
            description="",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Success"]
        )
        
        self.assertFalse(phase.validate())
    
    def test_phase_validate_missing_station(self):
        """Test validation fails with missing station."""
        phase = PhaseDefinition(
            name="Test",
            description="Valid description",
            station="",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Success"]
        )
        
        self.assertFalse(phase.validate())


class TestStationAssignment(unittest.TestCase):
    """Test StationAssignment dataclass."""
    
    def test_create_valid_assignment(self):
        """Test creating a valid station assignment."""
        assignment = StationAssignment(
            station_name="builder",
            phases=["Phase1", "Phase2"],
            estimated_total_time_minutes=20,
            estimated_total_cost_dollars=1.0,
            priority="high"
        )
        
        self.assertEqual(assignment.station_name, "builder")
        self.assertEqual(len(assignment.phases), 2)
        self.assertEqual(assignment.priority, "high")
    
    def test_assignment_to_dict(self):
        """Test converting assignment to dictionary."""
        assignment = StationAssignment(
            station_name="researcher",
            phases=["Phase1"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        assignment_dict = assignment.to_dict()
        
        self.assertEqual(assignment_dict["station_name"], "researcher")
        self.assertEqual(assignment_dict["priority"], "normal")
    
    def test_assignment_validate_valid(self):
        """Test validation of valid assignment."""
        assignment = StationAssignment(
            station_name="builder",
            phases=["Phase1"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        self.assertTrue(assignment.validate())
    
    def test_assignment_validate_invalid_priority(self):
        """Test validation fails with invalid priority."""
        assignment = StationAssignment(
            station_name="builder",
            phases=["Phase1"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5,
            priority="super_urgent"
        )
        
        self.assertFalse(assignment.validate())
    
    def test_assignment_validate_no_phases(self):
        """Test validation fails without phases."""
        assignment = StationAssignment(
            station_name="builder",
            phases=[],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        self.assertFalse(assignment.validate())
    
    def test_assignment_validate_missing_station_name(self):
        """Test validation fails with missing station name."""
        assignment = StationAssignment(
            station_name="",
            phases=["Phase1"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        self.assertFalse(assignment.validate())
    
    def test_assignment_validate_invalid_time(self):
        """Test validation fails with invalid time."""
        assignment = StationAssignment(
            station_name="builder",
            phases=["Phase1"],
            estimated_total_time_minutes=0,
            estimated_total_cost_dollars=0.5
        )
        
        self.assertFalse(assignment.validate())
    
    def test_assignment_validate_negative_cost(self):
        """Test validation fails with negative cost."""
        assignment = StationAssignment(
            station_name="builder",
            phases=["Phase1"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=-1.0
        )
        
        self.assertFalse(assignment.validate())


class TestThresholdConfig(unittest.TestCase):
    """Test ThresholdConfig dataclass."""
    
    def test_create_valid_thresholds(self):
        """Test creating valid threshold configuration."""
        thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=5.0,
            max_turns=100,
            quality_threshold=0.9
        )
        
        self.assertEqual(thresholds.max_time_minutes, 30)
        self.assertEqual(thresholds.quality_threshold, 0.9)
    
    def test_thresholds_to_dict(self):
        """Test converting thresholds to dictionary."""
        thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=5.0,
            max_turns=100
        )
        
        thresholds_dict = thresholds.to_dict()
        
        self.assertEqual(thresholds_dict["max_time_minutes"], 30)
        self.assertEqual(thresholds_dict["quality_threshold"], 0.8)
    
    def test_thresholds_validate_valid(self):
        """Test validation of valid thresholds."""
        thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=5.0,
            max_turns=100
        )
        
        self.assertTrue(thresholds.validate())
    
    def test_thresholds_validate_invalid_quality(self):
        """Test validation fails with invalid quality threshold."""
        thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=5.0,
            max_turns=100,
            quality_threshold=1.5
        )
        
        self.assertFalse(thresholds.validate())
    
    def test_thresholds_validate_invalid_time(self):
        """Test validation fails with invalid time."""
        thresholds = ThresholdConfig(
            max_time_minutes=0,
            max_cost_dollars=5.0,
            max_turns=100
        )
        
        self.assertFalse(thresholds.validate())
    
    def test_thresholds_validate_invalid_cost(self):
        """Test validation fails with invalid cost."""
        thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=0,
            max_turns=100
        )
        
        self.assertFalse(thresholds.validate())
    
    def test_thresholds_validate_invalid_turns(self):
        """Test validation fails with invalid turns."""
        thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=5.0,
            max_turns=0
        )
        
        self.assertFalse(thresholds.validate())


class TestEscalationConfig(unittest.TestCase):
    """Test EscalationConfig dataclass."""
    
    def test_create_valid_escalation_config(self):
        """Test creating valid escalation configuration."""
        config = EscalationConfig(
            time_exceeded_action="extend",
            cost_exceeded_action="abort",
            turns_exceeded_action="route_repair",
            quality_failed_action="route_repair",
            max_extensions=3,
            notify_user=True
        )
        
        self.assertEqual(config.time_exceeded_action, "extend")
        self.assertEqual(config.max_extensions, 3)
    
    def test_escalation_config_to_dict(self):
        """Test converting escalation config to dictionary."""
        config = EscalationConfig()
        
        config_dict = config.to_dict()
        
        self.assertEqual(config_dict["time_exceeded_action"], "notify")
        self.assertTrue(config_dict["notify_user"])
    
    def test_escalation_config_validate_valid(self):
        """Test validation of valid escalation config."""
        config = EscalationConfig()
        
        self.assertTrue(config.validate())
    
    def test_escalation_config_validate_invalid_action(self):
        """Test validation fails with invalid action."""
        config = EscalationConfig(
            time_exceeded_action="panic"
        )
        
        self.assertFalse(config.validate())
    
    def test_escalation_config_validate_invalid_cost_action(self):
        """Test validation fails with invalid cost action."""
        config = EscalationConfig(
            cost_exceeded_action="invalid"
        )
        
        self.assertFalse(config.validate())
    
    def test_escalation_config_validate_invalid_turns_action(self):
        """Test validation fails with invalid turns action."""
        config = EscalationConfig(
            turns_exceeded_action="bad_action"
        )
        
        self.assertFalse(config.validate())
    
    def test_escalation_config_validate_invalid_quality_action(self):
        """Test validation fails with invalid quality action."""
        config = EscalationConfig(
            quality_failed_action="wrong"
        )
        
        self.assertFalse(config.validate())
    
    def test_escalation_config_validate_negative_extensions(self):
        """Test validation fails with negative max_extensions."""
        config = EscalationConfig(
            max_extensions=-1
        )
        
        self.assertFalse(config.validate())


class TestFactoryExecutionPlan(unittest.TestCase):
    """Test FactoryExecutionPlan dataclass."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.phase1 = PhaseDefinition(
            name="Phase 1",
            description="First phase",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.5,
            success_criteria=["Done"]
        )
        
        self.phase2 = PhaseDefinition(
            name="Phase 2",
            description="Second phase",
            station="researcher",
            estimated_time_minutes=15,
            estimated_cost_dollars=0.75,
            success_criteria=["Complete"],
            dependencies=["Phase 1"]
        )
        
        self.assignment1 = StationAssignment(
            station_name="builder",
            phases=["Phase 1"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        self.assignment2 = StationAssignment(
            station_name="researcher",
            phases=["Phase 2"],
            estimated_total_time_minutes=15,
            estimated_total_cost_dollars=0.75
        )
        
        self.thresholds = ThresholdConfig(
            max_time_minutes=30,
            max_cost_dollars=5.0,
            max_turns=100
        )
        
        self.escalation_rules = EscalationConfig()
    
    def test_create_valid_plan(self):
        """Test creating a valid execution plan."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1, self.assignment2],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["All phases complete"]
        )
        
        self.assertEqual(plan.plan_id, "PLAN-001")
        self.assertEqual(len(plan.phases), 2)
        self.assertIsNotNone(plan.created_at)
    
    def test_plan_to_dict(self):
        """Test converting plan to dictionary."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        plan_dict = plan.to_dict()
        
        self.assertEqual(plan_dict["plan_id"], "PLAN-001")
        self.assertEqual(len(plan_dict["phases"]), 1)
        self.assertIn("thresholds", plan_dict)
    
    def test_plan_to_json(self):
        """Test converting plan to JSON."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        json_str = plan.to_json()
        
        # Should be valid JSON
        parsed = json.loads(json_str)
        self.assertEqual(parsed["plan_id"], "PLAN-001")
    
    def test_plan_validate_valid(self):
        """Test validation of valid plan."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1, self.assignment2],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertTrue(plan.validate())
    
    def test_plan_validate_missing_plan_id(self):
        """Test validation fails with missing plan_id."""
        plan = FactoryExecutionPlan(
            plan_id="",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_no_phases(self):
        """Test validation fails without phases."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[],
            station_assignments=[],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_invalid_dependency(self):
        """Test validation fails with invalid phase dependency."""
        phase_bad = PhaseDefinition(
            name="Bad Phase",
            description="Has invalid dependency",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.5,
            success_criteria=["Done"],
            dependencies=["Nonexistent Phase"]
        )
        
        assignment = StationAssignment(
            station_name="builder",
            phases=["Bad Phase"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[phase_bad],
            station_assignments=[assignment],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_unassigned_phase(self):
        """Test validation fails when phase is not assigned to station."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1],  # Only assigns phase1
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_missing_goal(self):
        """Test validation fails with missing goal."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_missing_directive_id(self):
        """Test validation fails with missing directive_id."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_no_success_criteria(self):
        """Test validation fails without success criteria."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=[]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_no_station_assignments(self):
        """Test validation fails without station assignments."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_invalid_phase_in_assignment(self):
        """Test validation fails when assignment references nonexistent phase."""
        bad_assignment = StationAssignment(
            station_name="builder",
            phases=["Nonexistent Phase"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[bad_assignment],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_invalid_phase_object(self):
        """Test validation fails when a phase object is invalid."""
        invalid_phase = PhaseDefinition(
            name="",  # Invalid: empty name
            description="Test",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.5,
            success_criteria=["Done"]
        )
        
        assignment = StationAssignment(
            station_name="builder",
            phases=[""],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.5
        )
        
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[invalid_phase],
            station_assignments=[assignment],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_invalid_station_assignment(self):
        """Test validation fails when station assignment is invalid."""
        invalid_assignment = StationAssignment(
            station_name="builder",
            phases=["Phase 1"],
            estimated_total_time_minutes=0,  # Invalid: zero time
            estimated_total_cost_dollars=0.5
        )
        
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[invalid_assignment],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_invalid_thresholds(self):
        """Test validation fails when thresholds are invalid."""
        invalid_thresholds = ThresholdConfig(
            max_time_minutes=0,  # Invalid: zero time
            max_cost_dollars=5.0,
            max_turns=100
        )
        
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=invalid_thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_plan_validate_invalid_escalation_rules(self):
        """Test validation fails when escalation rules are invalid."""
        invalid_escalation = EscalationConfig(
            time_exceeded_action="invalid_action"
        )
        
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1],
            station_assignments=[self.assignment1],
            thresholds=self.thresholds,
            escalation_rules=invalid_escalation,
            success_criteria=["Done"]
        )
        
        self.assertFalse(plan.validate())
    
    def test_get_total_estimated_time(self):
        """Test calculating total estimated time."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1, self.assignment2],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        total_time = plan.get_total_estimated_time()
        self.assertEqual(total_time, 25)  # 10 + 15
    
    def test_get_total_estimated_cost(self):
        """Test calculating total estimated cost."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1, self.assignment2],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        total_cost = plan.get_total_estimated_cost()
        self.assertAlmostEqual(total_cost, 1.25)  # 0.5 + 0.75
    
    def test_get_phase_by_name(self):
        """Test getting phase by name."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1, self.assignment2],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        phase = plan.get_phase_by_name("Phase 1")
        self.assertIsNotNone(phase)
        self.assertEqual(phase.name, "Phase 1")
        
        phase = plan.get_phase_by_name("Nonexistent")
        self.assertIsNone(phase)
    
    def test_get_phases_for_station(self):
        """Test getting phases for a specific station."""
        plan = FactoryExecutionPlan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=[self.phase1, self.phase2],
            station_assignments=[self.assignment1, self.assignment2],
            thresholds=self.thresholds,
            escalation_rules=self.escalation_rules,
            success_criteria=["Done"]
        )
        
        builder_phases = plan.get_phases_for_station("builder")
        self.assertEqual(len(builder_phases), 1)
        self.assertEqual(builder_phases[0].name, "Phase 1")

        researcher_phases = plan.get_phases_for_station("researcher")
        self.assertEqual(len(researcher_phases), 1)
        self.assertEqual(researcher_phases[0].name, "Phase 2")


class TestCreateExecutionPlan(unittest.TestCase):
    """Test create_execution_plan factory function."""
    
    def test_create_plan_from_dicts(self):
        """Test creating execution plan from dictionaries."""
        phases = [
            {
                "name": "Phase 1",
                "description": "First phase",
                "station": "builder",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.5,
                "success_criteria": ["Done"]
            },
            {
                "name": "Phase 2",
                "description": "Second phase",
                "station": "researcher",
                "estimated_time_minutes": 15,
                "estimated_cost_dollars": 0.75,
                "success_criteria": ["Complete"],
                "dependencies": ["Phase 1"]
            }
        ]
        
        thresholds = {
            "max_time_minutes": 30,
            "max_cost_dollars": 5.0,
            "max_turns": 100
        }
        
        escalation_rules = {
            "time_exceeded_action": "notify",
            "cost_exceeded_action": "abort"
        }
        
        plan = create_execution_plan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=phases,
            thresholds=thresholds,
            escalation_rules=escalation_rules,
            success_criteria=["All done"]
        )
        
        self.assertEqual(plan.plan_id, "PLAN-001")
        self.assertEqual(len(plan.phases), 2)
        self.assertEqual(len(plan.station_assignments), 2)
        self.assertTrue(plan.validate())
    
    def test_create_plan_groups_phases_by_station(self):
        """Test that factory function groups phases by station."""
        phases = [
            {
                "name": "Phase 1",
                "description": "First phase",
                "station": "builder",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.5,
                "success_criteria": ["Done"]
            },
            {
                "name": "Phase 2",
                "description": "Second phase",
                "station": "builder",
                "estimated_time_minutes": 15,
                "estimated_cost_dollars": 0.75,
                "success_criteria": ["Complete"]
            }
        ]
        
        thresholds = {
            "max_time_minutes": 30,
            "max_cost_dollars": 5.0,
            "max_turns": 100
        }
        
        escalation_rules = {}
        
        plan = create_execution_plan(
            plan_id="PLAN-001",
            directive_id="DIR-001",
            goal="Test goal",
            phases=phases,
            thresholds=thresholds,
            escalation_rules=escalation_rules,
            success_criteria=["All done"]
        )
        
        # Should have only 1 station assignment for "builder"
        self.assertEqual(len(plan.station_assignments), 1)
        self.assertEqual(plan.station_assignments[0].station_name, "builder")
        self.assertEqual(len(plan.station_assignments[0].phases), 2)
        self.assertEqual(plan.station_assignments[0].estimated_total_time_minutes, 25)


if __name__ == "__main__":
    unittest.main()
