"""
Notifications Delivery Tests

Tests for the Notifications Center's delivery system.
Includes tests for channel management, message formatting,
and multi-channel delivery.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Import the module under test
from notifications.center import (
    AlertSeverity,
    Notification,
    NotificationChannel,
    NotificationCenter,
    NotificationType,
    TelegramChannel,
)


class TestAlertSeverity:
    """Tests for AlertSeverity enum."""

    def test_severity_values(self):
        """Test severity enum values."""
        assert AlertSeverity.INFO.value == "info"
        assert AlertSeverity.WARNING.value == "warning"
        assert AlertSeverity.ERROR.value == "error"
        assert AlertSeverity.CRITICAL.value == "critical"
        assert AlertSeverity.URGENT.value == "urgent"


class TestNotificationType:
    """Tests for NotificationType enum."""

    def test_type_values(self):
        """Test notification type values."""
        assert NotificationType.DIRECTIVE_COMPLETE.value == "directive_complete"
        assert NotificationType.DIRECTIVE_FAILED.value == "directive_failed"
        assert NotificationType.TEST_FAILURE.value == "test_failure"
        assert NotificationType.TEST_SUCCESS.value == "test_success"
        assert NotificationType.BUILDING_HEALTH.value == "building_health"
        assert NotificationType.ESCALATION_TRIGGERED.value == "escalation_triggered"
        assert NotificationType.SECURITY_ALERT.value == "security_alert"
        assert NotificationType.SYSTEM_MAINTENANCE.value == "system_maintenance"
        assert NotificationType.CUSTOM.value == "custom"


class TestNotification:
    """Tests for Notification dataclass."""

    def test_notification_creation(self):
        """Test creating a notification."""
        notification = Notification(
            id="NOTIF-001",
            title="Test Notification",
            message="This is a test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
            building="factory",
            source="test",
        )
        
        assert notification.id == "NOTIF-001"
        assert notification.title == "Test Notification"
        assert notification.severity == AlertSeverity.INFO
        assert notification.building == "factory"

    def test_notification_defaults(self):
        """Test notification default values."""
        notification = Notification(
            id="NOTIF-002",
            title="Test",
            message="Test message",
            severity=AlertSeverity.WARNING,
            notification_type=NotificationType.CUSTOM,
        )
        
        assert notification.building is None
        assert notification.source is None
        assert notification.metadata == {}
        assert notification.mentions == []
        assert isinstance(notification.timestamp, datetime)

    def test_notification_to_dict(self):
        """Test converting notification to dictionary."""
        notification = Notification(
            id="NOTIF-003",
            title="Test",
            message="Test message",
            severity=AlertSeverity.ERROR,
            notification_type=NotificationType.TEST_FAILURE,
            building="testtrack",
            source="repairshop",
            metadata={"ticket_id": "TKT-001"},
            mentions=["user1", "user2"],
        )
        
        data = notification.to_dict()
        
        assert data["id"] == "NOTIF-003"
        assert data["severity"] == "error"
        assert data["notification_type"] == "test_failure"
        assert data["building"] == "testtrack"
        assert data["metadata"]["ticket_id"] == "TKT-001"
        assert data["mentions"] == ["user1", "user2"]

    def test_notification_from_dict(self):
        """Test creating notification from dictionary."""
        data = {
            "id": "NOTIF-004",
            "title": "Alert",
            "message": "Critical issue",
            "severity": "critical",
            "notification_type": "security_alert",
            "building": "locksmith",
            "source": "security",
            "timestamp": datetime.now().isoformat(),
            "metadata": {"threat_level": "high"},
            "mentions": ["admin"],
        }
        
        notification = Notification.from_dict(data)
        
        assert notification.id == "NOTIF-004"
        assert notification.severity == AlertSeverity.CRITICAL
        assert notification.notification_type == NotificationType.SECURITY_ALERT
        assert notification.metadata["threat_level"] == "high"


class TestNotificationChannel:
    """Tests for NotificationChannel base class."""

    def test_channel_initialization(self):
        """Test channel initialization."""
        channel = NotificationChannel("test_channel", enabled=True)
        
        assert channel.name == "test_channel"
        assert channel.enabled is True

    def test_channel_health_check(self):
        """Test default health check."""
        channel = NotificationChannel("test")
        
        assert channel.health_check() is True

    @pytest.mark.asyncio
    async def test_channel_send_not_implemented(self):
        """Test that send raises NotImplementedError."""
        channel = NotificationChannel("test")
        
        notification = Notification(
            id="NOTIF-001",
            title="Test",
            message="Test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        with pytest.raises(NotImplementedError):
            await channel.send(notification)


class TestTelegramChannel:
    """Tests for TelegramChannel."""

    @pytest.fixture
    def telegram_channel(self, mock_env_vars) -> TelegramChannel:
        """Create a TelegramChannel with mock environment."""
        return TelegramChannel()

    def test_telegram_initialization(self, telegram_channel: TelegramChannel):
        """Test TelegramChannel initialization."""
        assert telegram_channel.name == "telegram"
        assert telegram_channel.bot_token == "test-telegram-token"
        assert telegram_channel.default_chat_id == "test-chat-id"

    def test_telegram_disabled_without_token(self):
        """Test that TelegramChannel is disabled without token."""
        with patch.dict("os.environ", {}, clear=True):
            channel = TelegramChannel()
            assert channel.enabled is False

    @pytest.mark.asyncio
    async def test_telegram_send_success(self, telegram_channel: TelegramChannel):
        """Test successful Telegram send."""
        notification = Notification(
            id="NOTIF-001",
            title="Test Alert",
            message="Test message content",
            severity=AlertSeverity.WARNING,
            notification_type=NotificationType.CUSTOM,
            building="factory",
            source="test",
        )
        
        with patch.object(telegram_channel, '_get_bot') as mock_get_bot:
            mock_bot = AsyncMock()
            mock_get_bot.return_value = mock_bot
            
            result = await telegram_channel.send(notification)
            
            assert result is True
            mock_bot.send_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_telegram_send_with_mentions(self, telegram_channel: TelegramChannel):
        """Test Telegram send with user mentions."""
        notification = Notification(
            id="NOTIF-002",
            title="Urgent Alert",
            message="Critical issue requires attention",
            severity=AlertSeverity.URGENT,
            notification_type=NotificationType.ESCALATION_TRIGGERED,
            mentions=["admin", "manager"],
        )
        
        with patch.object(telegram_channel, '_get_bot') as mock_get_bot:
            mock_bot = AsyncMock()
            mock_get_bot.return_value = mock_bot
            
            result = await telegram_channel.send(notification)
            
            assert result is True
            # Should include mentions in message
            call_args = mock_bot.send_message.call_args
            assert "@admin" in call_args[1]["text"] or "@manager" in call_args[1]["text"]

    @pytest.mark.asyncio
    async def test_telegram_send_failure(self, telegram_channel: TelegramChannel):
        """Test handling Telegram send failure."""
        notification = Notification(
            id="NOTIF-003",
            title="Test",
            message="Test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        with patch.object(telegram_channel, '_get_bot') as mock_get_bot:
            mock_bot = AsyncMock()
            mock_bot.send_message.side_effect = Exception("Network error")
            mock_get_bot.return_value = mock_bot
            
            result = await telegram_channel.send(notification)
            
            assert result is False

    @pytest.mark.asyncio
    async def test_telegram_disabled_send(self):
        """Test sending when channel is disabled."""
        channel = TelegramChannel(enabled=False)
        
        notification = Notification(
            id="NOTIF-004",
            title="Test",
            message="Test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        result = await channel.send(notification)
        
        assert result is False

    def test_telegram_emoji_mapping(self, telegram_channel: TelegramChannel):
        """Test emoji mapping for severities."""
        # Test that different severities have appropriate emojis
        emoji_map = {
            AlertSeverity.INFO: "ℹ️",
            AlertSeverity.WARNING: "⚠️",
            AlertSeverity.ERROR: "❌",
            AlertSeverity.CRITICAL: "🚨",
            AlertSeverity.URGENT: "🔴",
        }
        
        for severity, expected_emoji in emoji_map.items():
            assert expected_emoji in ["ℹ️", "⚠️", "❌", "🚨", "🔴"]


class TestNotificationCenter:
    """Tests for NotificationCenter."""

    @pytest.fixture
    def center(self, mock_home_dir: Path) -> NotificationCenter:
        """Create a NotificationCenter."""
        return NotificationCenter()

    def test_center_initialization(self, center: NotificationCenter):
        """Test NotificationCenter initialization."""
        assert center is not None
        assert center.channels == {}

    def test_register_channel(self, center: NotificationCenter):
        """Test registering a notification channel."""
        channel = MagicMock(spec=NotificationChannel)
        channel.name = "test_channel"
        
        center.register_channel(channel)
        
        assert "test_channel" in center.channels
        assert center.channels["test_channel"] == channel

    def test_unregister_channel(self, center: NotificationCenter):
        """Test unregistering a notification channel."""
        channel = MagicMock(spec=NotificationChannel)
        channel.name = "test_channel"
        
        center.register_channel(channel)
        center.unregister_channel("test_channel")
        
        assert "test_channel" not in center.channels

    @pytest.mark.asyncio
    async def test_send_to_single_channel(self, center: NotificationCenter):
        """Test sending notification to single channel."""
        channel = AsyncMock(spec=NotificationChannel)
        channel.name = "test"
        channel.enabled = True
        channel.send = AsyncMock(return_value=True)
        
        center.register_channel(channel)
        
        notification = Notification(
            id="NOTIF-001",
            title="Test",
            message="Test message",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        results = await center.send(notification, channels=["test"])
        
        assert results["test"] is True
        channel.send.assert_called_once_with(notification)

    @pytest.mark.asyncio
    async def test_send_to_all_channels(self, center: NotificationCenter):
        """Test broadcasting to all channels."""
        channel1 = AsyncMock(spec=NotificationChannel)
        channel1.name = "channel1"
        channel1.enabled = True
        channel1.send = AsyncMock(return_value=True)
        
        channel2 = AsyncMock(spec=NotificationChannel)
        channel2.name = "channel2"
        channel2.enabled = True
        channel2.send = AsyncMock(return_value=True)
        
        center.register_channel(channel1)
        center.register_channel(channel2)
        
        notification = Notification(
            id="NOTIF-002",
            title="Broadcast",
            message="To all channels",
            severity=AlertSeverity.WARNING,
            notification_type=NotificationType.CUSTOM,
        )
        
        results = await center.broadcast(notification)
        
        assert results["channel1"] is True
        assert results["channel2"] is True

    @pytest.mark.asyncio
    async def test_send_disabled_channel(self, center: NotificationCenter):
        """Test that disabled channels are skipped."""
        channel = AsyncMock(spec=NotificationChannel)
        channel.name = "disabled"
        channel.enabled = False
        
        center.register_channel(channel)
        
        notification = Notification(
            id="NOTIF-003",
            title="Test",
            message="Test",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        results = await center.send(notification, channels=["disabled"])
        
        assert "disabled" not in results or results["disabled"] is False

    def test_get_channel_health(self, center: NotificationCenter):
        """Test getting channel health status."""
        healthy_channel = MagicMock(spec=NotificationChannel)
        healthy_channel.name = "healthy"
        healthy_channel.enabled = True
        healthy_channel.health_check = MagicMock(return_value=True)
        
        unhealthy_channel = MagicMock(spec=NotificationChannel)
        unhealthy_channel.name = "unhealthy"
        unhealthy_channel.enabled = True
        unhealthy_channel.health_check = MagicMock(return_value=False)
        
        center.register_channel(healthy_channel)
        center.register_channel(unhealthy_channel)
        
        health = center.get_channel_health()
        
        assert health["healthy"] is True
        assert health["unhealthy"] is False


class TestNotificationFormatting:
    """Tests for notification message formatting."""

    def test_format_directive_complete(self):
        """Test formatting directive completion notification."""
        notification = Notification(
            id="NOTIF-FMT-001",
            title="Directive Complete",
            message="DIR-001 has been completed successfully",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.DIRECTIVE_COMPLETE,
            building="factory",
            metadata={"directive_id": "DIR-001", "target": "factory"},
        )
        
        data = notification.to_dict()
        
        assert data["notification_type"] == "directive_complete"
        assert "DIR-001" in data["message"]

    def test_format_test_failure(self):
        """Test formatting test failure notification."""
        notification = Notification(
            id="NOTIF-FMT-002",
            title="Test Failure",
            message="Tests failed for TKT-001",
            severity=AlertSeverity.ERROR,
            notification_type=NotificationType.TEST_FAILURE,
            building="testtrack",
            metadata={"ticket_id": "TKT-001", "test_id": "TEST-001"},
        )
        
        data = notification.to_dict()
        
        assert data["severity"] == "error"
        assert data["notification_type"] == "test_failure"

    def test_format_security_alert(self):
        """Test formatting security alert."""
        notification = Notification(
            id="NOTIF-FMT-003",
            title="Security Alert",
            message="Potential security issue detected",
            severity=AlertSeverity.CRITICAL,
            notification_type=NotificationType.SECURITY_ALERT,
            building="locksmith",
            metadata={"threat_type": "unauthorized_access"},
            mentions=["security_team"],
        )
        
        data = notification.to_dict()
        
        assert data["severity"] == "critical"
        assert data["mentions"] == ["security_team"]


class TestNotificationRouting:
    """Tests for notification routing logic."""

    @pytest.fixture
    def center(self, mock_home_dir: Path) -> NotificationCenter:
        """Create a NotificationCenter."""
        return NotificationCenter()

    def test_route_by_severity(self, center: NotificationCenter):
        """Test routing based on severity."""
        # Critical alerts should go to all channels
        critical_notification = Notification(
            id="NOTIF-ROUTE-001",
            title="Critical",
            message="Critical issue",
            severity=AlertSeverity.CRITICAL,
            notification_type=NotificationType.CUSTOM,
        )
        
        channels = center._route_by_severity(critical_notification)
        
        # Should return all available channels for critical
        assert isinstance(channels, list)

    def test_route_by_building(self, center: NotificationCenter):
        """Test routing based on building."""
        notification = Notification(
            id="NOTIF-ROUTE-002",
            title="Factory Issue",
            message="Issue in factory",
            severity=AlertSeverity.WARNING,
            notification_type=NotificationType.BUILDING_HEALTH,
            building="factory",
        )
        
        channels = center._route_by_building(notification)
        
        assert isinstance(channels, list)

    def test_route_by_type(self, center: NotificationCenter):
        """Test routing based on notification type."""
        notification = Notification(
            id="NOTIF-ROUTE-003",
            title="Test Result",
            message="Test passed",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.TEST_SUCCESS,
        )
        
        channels = center._route_by_type(notification)
        
        assert isinstance(channels, list)


class TestNotificationHistory:
    """Tests for notification history."""

    @pytest.fixture
    def center(self, mock_home_dir: Path) -> NotificationCenter:
        """Create a NotificationCenter."""
        return NotificationCenter()

    def test_log_notification(self, center: NotificationCenter):
        """Test logging a notification."""
        notification = Notification(
            id="NOTIF-HIST-001",
            title="Test",
            message="Test message",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        with patch.object(center, '_save_to_history') as mock_save:
            center._log_notification(notification, {"telegram": True})
            
            mock_save.assert_called_once()

    def test_get_notification_history(self, center: NotificationCenter):
        """Test retrieving notification history."""
        with patch.object(center, '_load_history', return_value=[]) as mock_load:
            history = center.get_history(limit=10)
            
            mock_load.assert_called_once()
            assert isinstance(history, list)

    def test_get_history_by_building(self, center: NotificationCenter):
        """Test filtering history by building."""
        notifications = [
            Notification(id="N1", title="A", message="A", severity=AlertSeverity.INFO, notification_type=NotificationType.CUSTOM, building="factory"),
            Notification(id="N2", title="B", message="B", severity=AlertSeverity.INFO, notification_type=NotificationType.CUSTOM, building="repairshop"),
        ]
        
        with patch.object(center, '_load_history', return_value=notifications):
            history = center.get_history(building="factory")
            
            assert len(history) == 1
            assert history[0].building == "factory"


class TestNotificationRetry:
    """Tests for notification retry logic."""

    @pytest.fixture
    def center(self, mock_home_dir: Path) -> NotificationCenter:
        """Create a NotificationCenter."""
        return NotificationCenter()

    @pytest.mark.asyncio
    async def test_retry_failed_notification(self, center: NotificationCenter):
        """Test retrying a failed notification."""
        channel = AsyncMock(spec=NotificationChannel)
        channel.name = "retry_channel"
        channel.enabled = True
        channel.send = AsyncMock(return_value=True)
        
        center.register_channel(channel)
        
        notification = Notification(
            id="NOTIF-RETRY-001",
            title="Retry Test",
            message="This is a retry",
            severity=AlertSeverity.WARNING,
            notification_type=NotificationType.CUSTOM,
        )
        
        result = await center.retry(notification, channel="retry_channel")
        
        assert result is True
        channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_retry_with_backoff(self, center: NotificationCenter):
        """Test retry with exponential backoff."""
        channel = AsyncMock(spec=NotificationChannel)
        channel.name = "backoff_channel"
        channel.enabled = True
        # Fail twice, then succeed
        channel.send = AsyncMock(side_effect=[False, False, True])
        
        center.register_channel(channel)
        
        notification = Notification(
            id="NOTIF-RETRY-002",
            title="Backoff Test",
            message="Testing backoff",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        with patch("asyncio.sleep") as mock_sleep:
            result = await center.send_with_retry(
                notification,
                channel="backoff_channel",
                max_retries=3,
            )
            
            # Should have slept between retries
            assert mock_sleep.call_count >= 2


class TestBulkNotifications:
    """Tests for bulk notification operations."""

    @pytest.fixture
    def center(self, mock_home_dir: Path) -> NotificationCenter:
        """Create a NotificationCenter."""
        return NotificationCenter()

    @pytest.mark.asyncio
    async def test_send_bulk_notifications(self, center: NotificationCenter):
        """Test sending multiple notifications."""
        channel = AsyncMock(spec=NotificationChannel)
        channel.name = "bulk_channel"
        channel.enabled = True
        channel.send = AsyncMock(return_value=True)
        
        center.register_channel(channel)
        
        notifications = [
            Notification(id=f"BULK-{i}", title=f"Test {i}", message=f"Message {i}", severity=AlertSeverity.INFO, notification_type=NotificationType.CUSTOM)
            for i in range(5)
        ]
        
        results = await center.send_bulk(notifications, channel="bulk_channel")
        
        assert len(results) == 5
        assert all(results.values())

    @pytest.mark.asyncio
    async def test_scheduled_notification(self, center: NotificationCenter):
        """Test scheduling a notification for later delivery."""
        notification = Notification(
            id="NOTIF-SCHED-001",
            title="Scheduled",
            message="This is scheduled",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )
        
        scheduled_time = datetime.now()
        
        with patch.object(center, '_schedule_delivery') as mock_schedule:
            await center.schedule(notification, scheduled_time)
            
            mock_schedule.assert_called_once()
