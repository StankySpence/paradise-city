#!/usr/bin/env python3
"""
Tests for Paradise Notifications building.
"""

import pytest
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import shutil

from notifications import (
    NotificationCenter,
    AlertSeverity,
    NotificationType,
    NotificationRule,
    RuleCondition,
    RuleEngine,
    NotificationHistory,
    UserPreferences,
    BuildingPreferences,
    PreferenceManager,
    MentionParser,
    MentionResolver,
)
from notifications.mentions import Mention
from notifications.center import Notification, ConsoleChannel


class TestNotification:
    """Test Notification dataclass."""
    
    def test_notification_creation(self):
        n = Notification(
            id="test-1",
            title="Test Alert",
            message="This is a test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        assert n.id == "test-1"
        assert n.title == "Test Alert"
        assert n.severity == AlertSeverity.INFO
    
    def test_notification_to_dict(self):
        n = Notification(
            id="test-1",
            title="Test Alert",
            message="This is a test",
            severity=AlertSeverity.WARNING,
            notification_type=NotificationType.DIRECTIVE_COMPLETE,
            building="controltower",
        )
        d = n.to_dict()
        assert d["id"] == "test-1"
        assert d["severity"] == "warning"
        assert d["building"] == "controltower"
    
    def test_notification_from_dict(self):
        d = {
            "id": "test-1",
            "title": "Test Alert",
            "message": "This is a test",
            "severity": "error",
            "notification_type": "test_failure",
            "building": "testtrack",
            "source": None,
            "timestamp": datetime.now().isoformat(),
            "metadata": {},
            "mentions": [],
        }
        n = Notification.from_dict(d)
        assert n.id == "test-1"
        assert n.severity == AlertSeverity.ERROR


class TestNotificationHistory:
    """Test NotificationHistory."""
    
    @pytest.fixture
    def temp_dir(self):
        path = tempfile.mkdtemp()
        yield Path(path)
        shutil.rmtree(path)
    
    def test_add_and_get(self, temp_dir):
        history = NotificationHistory(temp_dir / "history.jsonl")
        
        n = Notification(
            id="test-1",
            title="Test",
            message="Test message",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        entry = history.add(n)
        assert entry.notification.id == "test-1"
        
        recent = history.get_recent(limit=10)
        assert len(recent) == 1
        assert recent[0].notification.id == "test-1"
    
    def test_filter_by_severity(self, temp_dir):
        history = NotificationHistory(temp_dir / "history.jsonl")
        
        for sev in [AlertSeverity.INFO, AlertSeverity.ERROR, AlertSeverity.WARNING]:
            history.add(Notification(
                id=f"test-{sev.value}",
                title="Test",
                message="Test",
                severity=sev,
                notification_type=NotificationType.CUSTOM,
            ))
        
        errors = history.get_recent(severity=AlertSeverity.ERROR)
        assert len(errors) == 1
        assert errors[0].notification.severity == AlertSeverity.ERROR
    
    def test_search(self, temp_dir):
        history = NotificationHistory(temp_dir / "history.jsonl")
        
        history.add(Notification(
            id="test-1",
            title="Critical Error",
            message="Something went wrong",
            severity=AlertSeverity.ERROR,
            notification_type=NotificationType.CUSTOM,
        ))
        
        results = history.search("critical")
        assert len(results) == 1
        
        results = history.search("nothing")
        assert len(results) == 0


class TestNotificationRules:
    """Test notification rules."""
    
    def test_rule_matches_severity(self):
        rule = NotificationRule(
            id="test-rule",
            name="Test Rule",
            description="Test",
            conditions=[
                {"type": RuleCondition.SEVERITY_IS.value, "value": "error"},
            ],
        )
        
        error_notification = Notification(
            id="1", title="Error", message="Error",
            severity=AlertSeverity.ERROR,
            notification_type=NotificationType.CUSTOM,
        )
        
        info_notification = Notification(
            id="2", title="Info", message="Info",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        assert rule.matches(error_notification) is True
        assert rule.matches(info_notification) is False
    
    def test_rule_matches_building(self):
        rule = NotificationRule(
            id="test-rule",
            name="Test Rule",
            description="Test",
            conditions=[
                {"type": RuleCondition.BUILDING_IS.value, "value": "testtrack"},
            ],
        )
        
        test_notification = Notification(
            id="1", title="Test", message="Test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
            building="testtrack",
        )
        
        factory_notification = Notification(
            id="2", title="Factory", message="Factory",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
            building="factory",
        )
        
        assert rule.matches(test_notification) is True
        assert rule.matches(factory_notification) is False


class TestRuleEngine:
    """Test RuleEngine."""
    
    def test_default_rules_loaded(self):
        engine = RuleEngine()
        rules = engine.list_rules()
        assert len(rules) > 0
        
        # Check for expected default rules
        rule_ids = [r.id for r in rules]
        assert "directive-complete" in rule_ids
        assert "test-failure" in rule_ids
        assert "critical-alerts" in rule_ids
    
    def test_evaluate_routing(self):
        engine = RuleEngine()
        
        critical_notification = Notification(
            id="1", title="Critical", message="Critical alert",
            severity=AlertSeverity.CRITICAL,
            notification_type=NotificationType.SECURITY_ALERT,
        )
        
        result = engine.evaluate(critical_notification)
        
        # Critical alerts should be routed
        assert result["suppress"] is False
        assert "telegram" in result["channels"] or "console" in result["channels"]
    
    def test_add_and_remove_rule(self):
        engine = RuleEngine()
        
        new_rule = NotificationRule(
            id="custom-rule",
            name="Custom Rule",
            description="Custom test rule",
            conditions=[],
            channels=["console"],
        )
        
        engine.add_rule(new_rule)
        assert engine.get_rule("custom-rule") is not None
        
        engine.remove_rule("custom-rule")
        assert engine.get_rule("custom-rule") is None


class TestUserPreferences:
    """Test UserPreferences."""
    
    def test_should_notify_by_severity(self):
        prefs = UserPreferences(
            user_id="user-1",
            min_severity=AlertSeverity.WARNING,
        )
        
        assert prefs.should_notify(AlertSeverity.WARNING) is True
        assert prefs.should_notify(AlertSeverity.ERROR) is True
        assert prefs.should_notify(AlertSeverity.INFO) is False
    
    def test_should_notify_by_building(self):
        prefs = UserPreferences(
            user_id="user-1",
            subscribed_buildings=["factory", "testtrack"],
        )
        
        assert prefs.should_notify(AlertSeverity.INFO, building="factory") is True
        assert prefs.should_notify(AlertSeverity.INFO, building="testtrack") is True
        assert prefs.should_notify(AlertSeverity.INFO, building="memory") is False
    
    def test_should_notify_muted_building(self):
        prefs = UserPreferences(
            user_id="user-1",
            muted_buildings=["noisy-building"],
        )
        
        assert prefs.should_notify(AlertSeverity.INFO, building="noisy-building") is False
        assert prefs.should_notify(AlertSeverity.INFO, building="quiet-building") is True


class TestBuildingPreferences:
    """Test BuildingPreferences."""
    
    def test_default_preferences(self):
        prefs = BuildingPreferences(building_id="factory")
        
        assert prefs.enabled is True
        assert "telegram" in prefs.channels
        assert "console" in prefs.channels
        assert "critical" in prefs.allowed_severities


class TestPreferenceManager:
    """Test PreferenceManager."""
    
    @pytest.fixture
    def temp_file(self):
        path = tempfile.mktemp(suffix=".json")
        yield Path(path)
        if Path(path).exists():
            Path(path).unlink()
    
    def test_get_user_preferences_creates_default(self, temp_file):
        manager = PreferenceManager(temp_file)
        prefs = manager.get_user_preferences("new-user")
        
        assert prefs.user_id == "new-user"
        assert prefs.enabled is True
    
    def test_save_and_load(self, temp_file):
        manager = PreferenceManager(temp_file)
        
        prefs = UserPreferences(user_id="test-user", username="Test User")
        manager.update_user_preferences(prefs)
        
        # Create new manager to test loading
        manager2 = PreferenceManager(temp_file)
        loaded = manager2.get_user_preferences("test-user")
        
        assert loaded.username == "Test User"


class TestMentionParser:
    """Test MentionParser."""
    
    def test_parse_username(self):
        parser = MentionParser()
        mentions = parser.parse("Hello @alice @bob")
        
        assert len(mentions) == 2
        assert mentions[0].type == "username"
        assert mentions[0].identifier == "alice"
        assert mentions[1].identifier == "bob"
    
    def test_parse_role(self):
        parser = MentionParser()
        mentions = parser.parse("Alert @role:admin @group:ops")
        
        assert len(mentions) == 2
        assert mentions[0].type == "role"
        assert mentions[0].identifier == "admin"
    
    def test_parse_all(self):
        parser = MentionParser()
        mentions = parser.parse("Urgent: @all")
        
        assert len(mentions) == 1
        assert mentions[0].type == "all"


class TestMentionResolver:
    """Test MentionResolver."""
    
    def test_resolve_role(self):
        resolver = MentionResolver()
        
        mention = Mention(raw="@role:admin", type="role", identifier="admin")
        resolved = resolver.resolve(mention)
        
        assert resolved is not None
        assert resolved.resolved_id == "admin"
    
    def test_get_role_members(self):
        resolver = MentionResolver()
        members = resolver.get_role_members("admin")
        
        assert "admin" in members
    
    def test_get_urgent_mentions(self):
        resolver = MentionResolver()
        mentions = resolver.get_urgent_mentions()
        
        # Should include admin role
        assert "admin" in mentions


class TestNotificationCenter:
    """Test NotificationCenter."""
    
    @pytest.fixture
    def temp_dir(self):
        path = tempfile.mkdtemp()
        yield Path(path)
        shutil.rmtree(path)
    
    def test_send_alert(self, temp_dir):
        center = NotificationCenter(data_dir=temp_dir, enable_telegram=False)
        
        notification = center.send_alert(
            title="Test Alert",
            message="This is a test alert",
            severity=AlertSeverity.INFO,
        )
        
        assert notification.title == "Test Alert"
        assert notification.severity == AlertSeverity.INFO
    
    def test_history_integration(self, temp_dir):
        center = NotificationCenter(data_dir=temp_dir, enable_telegram=False)
        
        center.send_alert(title="Test 1", message="Message 1", severity=AlertSeverity.INFO)
        center.send_alert(title="Test 2", message="Message 2", severity=AlertSeverity.ERROR)
        
        recent = center.history.get_recent(limit=10)
        assert len(recent) == 2
    
    def test_status(self, temp_dir):
        center = NotificationCenter(data_dir=temp_dir, enable_telegram=False)
        status = center.status()
        
        assert "channels" in status
        assert "channel_health" in status
        assert "history_count" in status


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
