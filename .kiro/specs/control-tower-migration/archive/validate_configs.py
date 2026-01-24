#!/usr/bin/env python3
"""
Validate Control Tower configuration files.

This script validates:
1. JSON syntax is valid
2. Required fields are present
3. Data types are correct
4. Values are in reasonable ranges
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple


class ConfigValidator:
    """Validates Control Tower configuration files."""
    
    def __init__(self, config_dir: Path):
        self.config_dir = config_dir
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def validate_all(self) -> bool:
        """Validate all configuration files."""
        print("=" * 60)
        print("Control Tower Configuration Validation")
        print("=" * 60)
        print()
        
        configs = [
            ("buildings.json", self.validate_buildings),
            ("routing_rules.json", self.validate_routing_rules),
            ("escalation_policy.json", self.validate_escalation_policy),
            ("resource_limits.json", self.validate_resource_limits),
        ]
        
        all_valid = True
        for config_name, validator_func in configs:
            print(f"Validating {config_name}...")
            config_path = self.config_dir / config_name
            
            # Check file exists
            if not config_path.exists():
                self.errors.append(f"{config_name}: File not found")
                print(f"  ✗ File not found")
                all_valid = False
                continue
            
            # Load JSON
            try:
                with open(config_path, 'r') as f:
                    config_data = json.load(f)
            except json.JSONDecodeError as e:
                self.errors.append(f"{config_name}: Invalid JSON - {e}")
                print(f"  ✗ Invalid JSON: {e}")
                all_valid = False
                continue
            
            # Validate structure and content
            is_valid = validator_func(config_data, config_name)
            if is_valid:
                print(f"  ✓ Valid")
            else:
                print(f"  ✗ Validation failed")
                all_valid = False
            print()
        
        # Print summary
        print("=" * 60)
        print("Validation Summary")
        print("=" * 60)
        
        if self.errors:
            print(f"\n❌ Errors ({len(self.errors)}):")
            for error in self.errors:
                print(f"  - {error}")
        
        if self.warnings:
            print(f"\n⚠️  Warnings ({len(self.warnings)}):")
            for warning in self.warnings:
                print(f"  - {warning}")
        
        if all_valid and not self.errors:
            print("\n✅ All configurations are valid!")
            return True
        else:
            print("\n❌ Validation failed!")
            return False
    
    def validate_buildings(self, config: Dict[str, Any], filename: str) -> bool:
        """Validate buildings.json structure and content."""
        required_buildings = ["kitchen", "testtrack", "repairshop"]
        required_fields = ["capabilities", "max_concurrent_tickets", "cost_per_hour", "accepts_execution_plans"]
        
        is_valid = True
        
        # Check required buildings exist
        for building in required_buildings:
            if building not in config:
                self.errors.append(f"{filename}: Missing required building '{building}'")
                is_valid = False
        
        # Validate each building
        for building_name, building_config in config.items():
            # Check required fields
            for field in required_fields:
                if field not in building_config:
                    self.errors.append(f"{filename}: Building '{building_name}' missing field '{field}'")
                    is_valid = False
            
            # Validate field types and values
            if "capabilities" in building_config:
                if not isinstance(building_config["capabilities"], list):
                    self.errors.append(f"{filename}: Building '{building_name}' capabilities must be a list")
                    is_valid = False
                elif len(building_config["capabilities"]) == 0:
                    self.warnings.append(f"{filename}: Building '{building_name}' has no capabilities")
            
            if "max_concurrent_tickets" in building_config:
                value = building_config["max_concurrent_tickets"]
                if not isinstance(value, int) or value <= 0:
                    self.errors.append(f"{filename}: Building '{building_name}' max_concurrent_tickets must be positive integer")
                    is_valid = False
            
            if "cost_per_hour" in building_config:
                value = building_config["cost_per_hour"]
                if not isinstance(value, (int, float)) or value < 0:
                    self.errors.append(f"{filename}: Building '{building_name}' cost_per_hour must be non-negative number")
                    is_valid = False
            
            if "accepts_execution_plans" in building_config:
                if not isinstance(building_config["accepts_execution_plans"], bool):
                    self.errors.append(f"{filename}: Building '{building_name}' accepts_execution_plans must be boolean")
                    is_valid = False
            
            # Kitchen-specific validation
            if building_name == "kitchen":
                if "stations" not in building_config:
                    self.errors.append(f"{filename}: Kitchen must have 'stations' field")
                    is_valid = False
                elif not isinstance(building_config["stations"], list):
                    self.errors.append(f"{filename}: Kitchen stations must be a list")
                    is_valid = False
                elif len(building_config["stations"]) == 0:
                    self.errors.append(f"{filename}: Kitchen must have at least one station")
                    is_valid = False
        
        return is_valid
    
    def validate_routing_rules(self, config: Dict[str, Any], filename: str) -> bool:
        """Validate routing_rules.json structure and content."""
        required_fields = ["patterns", "default_building"]
        required_pattern_fields = ["pattern", "building", "confidence", "keywords"]
        
        is_valid = True
        
        # Check required top-level fields
        for field in required_fields:
            if field not in config:
                self.errors.append(f"{filename}: Missing required field '{field}'")
                is_valid = False
        
        # Validate patterns
        if "patterns" in config:
            if not isinstance(config["patterns"], list):
                self.errors.append(f"{filename}: 'patterns' must be a list")
                is_valid = False
            elif len(config["patterns"]) == 0:
                self.warnings.append(f"{filename}: No routing patterns defined")
            else:
                for i, pattern in enumerate(config["patterns"]):
                    # Check required fields
                    for field in required_pattern_fields:
                        if field not in pattern:
                            self.errors.append(f"{filename}: Pattern {i} missing field '{field}'")
                            is_valid = False
                    
                    # Validate field types
                    if "pattern" in pattern and not isinstance(pattern["pattern"], str):
                        self.errors.append(f"{filename}: Pattern {i} 'pattern' must be string")
                        is_valid = False
                    
                    if "building" in pattern and not isinstance(pattern["building"], str):
                        self.errors.append(f"{filename}: Pattern {i} 'building' must be string")
                        is_valid = False
                    
                    if "confidence" in pattern:
                        conf = pattern["confidence"]
                        if not isinstance(conf, (int, float)) or not (0.0 <= conf <= 1.0):
                            self.errors.append(f"{filename}: Pattern {i} 'confidence' must be between 0.0 and 1.0")
                            is_valid = False
                    
                    if "keywords" in pattern:
                        if not isinstance(pattern["keywords"], list):
                            self.errors.append(f"{filename}: Pattern {i} 'keywords' must be a list")
                            is_valid = False
        
        # Validate default_building
        if "default_building" in config:
            if not isinstance(config["default_building"], str):
                self.errors.append(f"{filename}: 'default_building' must be string")
                is_valid = False
        
        # Validate multi_building_keywords (optional)
        if "multi_building_keywords" in config:
            if not isinstance(config["multi_building_keywords"], list):
                self.errors.append(f"{filename}: 'multi_building_keywords' must be a list")
                is_valid = False
        
        return is_valid
    
    def validate_escalation_policy(self, config: Dict[str, Any], filename: str) -> bool:
        """Validate escalation_policy.json structure and content."""
        required_violations = ["time_exceeded", "cost_exceeded", "turns_exceeded"]
        valid_actions = ["notify", "extend", "abort", "route_repair", "escalate_user"]
        
        is_valid = True
        
        # Check required violation types
        for violation in required_violations:
            if violation not in config:
                self.errors.append(f"{filename}: Missing required violation type '{violation}'")
                is_valid = False
        
        # Validate each violation policy
        for violation_type, policy in config.items():
            if not isinstance(policy, dict):
                self.errors.append(f"{filename}: Policy for '{violation_type}' must be an object")
                is_valid = False
                continue
            
            # Check action field
            if "action" not in policy:
                self.errors.append(f"{filename}: Policy '{violation_type}' missing 'action' field")
                is_valid = False
            elif policy["action"] not in valid_actions:
                self.errors.append(f"{filename}: Policy '{violation_type}' has invalid action '{policy['action']}'")
                is_valid = False
            
            # Validate optional numeric fields
            numeric_fields = ["threshold_multiplier", "max_extensions", "max_retries", "threshold_minutes"]
            for field in numeric_fields:
                if field in policy:
                    value = policy[field]
                    if not isinstance(value, (int, float)) or value <= 0:
                        self.errors.append(f"{filename}: Policy '{violation_type}' {field} must be positive number")
                        is_valid = False
            
            # Validate optional boolean fields
            if "notify_user" in policy:
                if not isinstance(policy["notify_user"], bool):
                    self.errors.append(f"{filename}: Policy '{violation_type}' notify_user must be boolean")
                    is_valid = False
        
        return is_valid
    
    def validate_resource_limits(self, config: Dict[str, Any], filename: str) -> bool:
        """Validate resource_limits.json structure and content."""
        required_sections = ["global", "kitchen", "thresholds"]
        
        is_valid = True
        
        # Check required sections
        for section in required_sections:
            if section not in config:
                self.errors.append(f"{filename}: Missing required section '{section}'")
                is_valid = False
        
        # Validate global section
        if "global" in config:
            global_config = config["global"]
            required_global = ["max_concurrent_directives", "max_concurrent_plans", 
                             "max_plan_iterations", "plan_timeout_minutes"]
            
            for field in required_global:
                if field not in global_config:
                    self.errors.append(f"{filename}: Global section missing field '{field}'")
                    is_valid = False
                else:
                    value = global_config[field]
                    if not isinstance(value, (int, float)) or value <= 0:
                        self.errors.append(f"{filename}: Global {field} must be positive number")
                        is_valid = False
        
        # Validate building sections
        building_sections = ["kitchen", "testtrack", "repairshop"]
        for building in building_sections:
            if building in config:
                building_config = config[building]
                
                # Check max_concurrent field
                if "max_concurrent_tickets" not in building_config and \
                   "max_concurrent_tests" not in building_config and \
                   "max_concurrent_cases" not in building_config:
                    self.errors.append(f"{filename}: Building '{building}' missing max_concurrent field")
                    is_valid = False
                
                # Validate numeric fields
                for field, value in building_config.items():
                    if not isinstance(value, (int, float)) or value <= 0:
                        self.errors.append(f"{filename}: Building '{building}' {field} must be positive number")
                        is_valid = False
        
        # Validate thresholds section
        if "thresholds" in config:
            thresholds = config["thresholds"]
            required_thresholds = ["time_warning_percent", "cost_warning_percent", "turns_warning_percent"]
            
            for field in required_thresholds:
                if field not in thresholds:
                    self.errors.append(f"{filename}: Thresholds section missing field '{field}'")
                    is_valid = False
                else:
                    value = thresholds[field]
                    if not isinstance(value, (int, float)) or not (0 < value <= 100):
                        self.errors.append(f"{filename}: Threshold {field} must be between 0 and 100")
                        is_valid = False
        
        return is_valid


def main():
    """Main validation function."""
    # Determine config directory
    config_dir = Path(__file__).parent / "controltower" / "config"
    
    if not config_dir.exists():
        print(f"❌ Config directory not found: {config_dir}")
        sys.exit(1)
    
    # Run validation
    validator = ConfigValidator(config_dir)
    is_valid = validator.validate_all()
    
    # Exit with appropriate code
    sys.exit(0 if is_valid else 1)


if __name__ == "__main__":
    main()
