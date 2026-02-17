#!/usr/bin/env python3
"""
Notifications Integration - Connect Notifications to Paradise City buildings.

Automatically wires up notifications to key events across the city.
"""

from __future__ import annotations

import logging
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from notifications import NotificationCenter, AlertSeverity, NotificationType

logger = logging.getLogger("paradise.notifications.integration")


class NotificationsIntegration:
    """
    Integrates notifications with Paradise City buildings.
    
    Automatically sends alerts for:
    - Directive completions/failures
    - Test failures
    - Building health issues
    - Escalations
    - Security events
    """
    
    def __init__(self, notification_center: Optional["NotificationCenter"] = None):
        self.logger = logging.getLogger("paradise.notifications.integration")
        
        # Lazy import to avoid circular deps
        if notification_center is None:
            from notifications import NotificationCenter
            self.notifications = NotificationCenter()
        else:
            self.notifications = notification_center
        
        self._registered = False
    
    def register_all(self) -> None:
        """Register all notification hooks."""
        if self._registered:
            return
        
        self.register_control_tower()
        self.register_test_track()
        self.register_street_sweeper()
        
        self._registered = True
        self.logger.info("Notifications integration registered")
    
    def register_control_tower(self) -> None:
        """Register Control Tower notifications."""
        try:
            # Import here to avoid circular deps
            from controltower import DirectiveIssuer
            
            # Store reference to original methods
            original_complete = DirectiveIssuer.complete_directive
            original_fail = getattr(DirectiveIssuer, 'fail_directive', None)
            
            def notify_complete_wrapper(issuer, directive_id, *args, **kwargs):
                """Wrap directive completion."""
                result = original_complete(issuer, directive_id, *args, **kwargs)
                
                self.notifications.send_alert(
                    title="Directive Completed",
                    message=f"Directive {directive_id} completed successfully",
                    severity="info",
                    notification_type="directive_complete",
                    building="controltower",
                    metadata={"directive_id": directive_id},
                )
                return result
            
            # Only patch if not already patched
            if not hasattr(DirectiveIssuer.complete_directive, '_notifications_wrapped'):
                DirectiveIssuer.complete_directive = notify_complete_wrapper
                DirectiveIssuer.complete_directive._notifications_wrapped = True
            
            self.logger.debug("Control Tower notifications registered")
            
        except Exception as e:
            self.logger.warning(f"Could not register Control Tower notifications: {e}")
    
    def register_test_track(self) -> None:
        """Register Test Track notifications."""
        try:
            from testtrack import TestRunner
            
            original_run = TestRunner.run_test
            
            def notify_test_wrapper(runner, test_id, *args, **kwargs):
                """Wrap test execution."""
                result = original_run(runner, test_id, *args, **kwargs)
                
                if not result.success:
                    self.notifications.send_alert(
                        title="Test Failed",
                        message=f"Test {test_id} failed: {result.error or 'Unknown error'}",
                        severity="error",
                        notification_type="test_failure",
                        building="testtrack",
                        metadata={"test_id": test_id, "result": result.to_dict() if hasattr(result, 'to_dict') else str(result)},
                    )
                else:
                    self.notifications.send_alert(
                        title="Test Passed",
                        message=f"Test {test_id} passed successfully",
                        severity="info",
                        notification_type="test_success",
                        building="testtrack",
                        metadata={"test_id": test_id},
                    )
                
                return result
            
            if not hasattr(TestRunner.run_test, '_notifications_wrapped'):
                TestRunner.run_test = notify_test_wrapper
                TestRunner.run_test._notifications_wrapped = True
            
            self.logger.debug("Test Track notifications registered")
            
        except Exception as e:
            self.logger.warning(f"Could not register Test Track notifications: {e}")
    
    def register_street_sweeper(self) -> None:
        """Register Street Sweeper notifications."""
        try:
            from streetsweeper import Sweeper, SweepReport
            
            original_sweep = Sweeper.sweep
            
            def notify_sweep_wrapper(sweeper, level="standard", *args, **kwargs):
                """Wrap sweep execution."""
                report = original_sweep(sweeper, level, *args, **kwargs)
                
                # Alert on unhealthy status
                if report.overall_health != "healthy":
                    issues = [c.name for c in report.checks if c.status.value != "passed"]
                    self.notifications.send_alert(
                        title=f"Building Health: {report.overall_health.upper()}",
                        message=f"Street Sweeper detected issues: {', '.join(issues)}",
                        severity="warning" if report.overall_health == "degraded" else "error",
                        notification_type="building_health",
                        building="streetsweeper",
                        metadata={"health": report.overall_health, "issues": issues},
                    )
                
                return report
            
            if not hasattr(Sweeper.sweep, '_notifications_wrapped'):
                Sweeper.sweep = notify_sweep_wrapper
                Sweeper.sweep._notifications_wrapped = True
            
            self.logger.debug("Street Sweeper notifications registered")
            
        except Exception as e:
            self.logger.warning(f"Could not register Street Sweeper notifications: {e}")
    
    def manual_alert(
        self,
        title: str,
        message: str,
        severity: str = "info",
        building: Optional[str] = None,
        mentions: Optional[list[str]] = None,
    ) -> None:
        """
        Send a manual alert through the notification system.
        
        Args:
            title: Alert title
            message: Alert message
            severity: Alert severity (info, warning, error, critical, urgent)
            building: Source building
            mentions: List of user IDs to @ mention
        """
        from notifications import AlertSeverity, NotificationType
        
        self.notifications.send_alert(
            title=title,
            message=message,
            severity=AlertSeverity(severity),
            notification_type=NotificationType.CUSTOM,
            building=building,
            mentions=mentions,
        )


# Global instance
_integration: Optional[NotificationsIntegration] = None


def get_integration() -> NotificationsIntegration:
    """Get the global notifications integration."""
    global _integration
    if _integration is None:
        _integration = NotificationsIntegration()
    return _integration


def register_notifications() -> None:
    """Register all notification integrations."""
    integration = get_integration()
    integration.register_all()
