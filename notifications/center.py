#!/usr/bin/env python3
"""
Notification Center - Core notification management for Paradise City.

Handles routing alerts to various channels including Telegram.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional, TYPE_CHECKING

# Optional Telegram integration
try:
    from telegram import Bot, Update
    from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
    _TELEGRAM_AVAILABLE = True
except ImportError:
    _TELEGRAM_AVAILABLE = False
    Bot = None
    Update = None
    Application = None

if TYPE_CHECKING:
    from .history import NotificationHistory
    from .preferences import PreferenceManager

logger = logging.getLogger("paradise.notifications")


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    URGENT = "urgent"  # Triggers @ mentions


class NotificationType(Enum):
    """Types of notifications."""
    DIRECTIVE_COMPLETE = "directive_complete"
    DIRECTIVE_FAILED = "directive_failed"
    TEST_FAILURE = "test_failure"
    TEST_SUCCESS = "test_success"
    BUILDING_HEALTH = "building_health"
    ESCALATION_TRIGGERED = "escalation_triggered"
    SECURITY_ALERT = "security_alert"
    SYSTEM_MAINTENANCE = "system_maintenance"
    CUSTOM = "custom"


@dataclass
class Notification:
    """A notification message."""
    id: str
    title: str
    message: str
    severity: AlertSeverity
    notification_type: NotificationType
    building: Optional[str] = None
    source: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)
    mentions: list[str] = field(default_factory=list)  # User IDs to @ mention
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "severity": self.severity.value,
            "notification_type": self.notification_type.value,
            "building": self.building,
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "mentions": self.mentions,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> Notification:
        """Create from dictionary."""
        return cls(
            id=data["id"],
            title=data["title"],
            message=data["message"],
            severity=AlertSeverity(data["severity"]),
            notification_type=NotificationType(data["notification_type"]),
            building=data.get("building"),
            source=data.get("source"),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            metadata=data.get("metadata", {}),
            mentions=data.get("mentions", []),
        )


class NotificationChannel:
    """Base class for notification channels."""
    
    def __init__(self, name: str, enabled: bool = True):
        self.name = name
        self.enabled = enabled
        self.logger = logging.getLogger(f"paradise.notifications.{name}")
    
    async def send(self, notification: Notification) -> bool:
        """Send a notification. Returns True if successful."""
        raise NotImplementedError
    
    def health_check(self) -> bool:
        """Check if channel is healthy."""
        return True


class TelegramChannel(NotificationChannel):
    """Telegram bot notification channel."""
    
    def __init__(
        self,
        bot_token: Optional[str] = None,
        default_chat_id: Optional[str] = None,
        enabled: bool = True,
    ):
        super().__init__("telegram", enabled)
        self.bot_token = bot_token or os.environ.get("TELEGRAM_BOT_TOKEN")
        self.default_chat_id = default_chat_id or os.environ.get("TELEGRAM_CHAT_ID")
        self._bot: Optional[Bot] = None
        self._application: Optional[Any] = None
        self._message_handlers: list[Callable] = []
        
        if not _TELEGRAM_AVAILABLE:
            self.logger.warning("python-telegram-bot not installed, Telegram disabled")
            self.enabled = False
        elif not self.bot_token:
            self.logger.warning("TELEGRAM_BOT_TOKEN not set, Telegram disabled")
            self.enabled = False
    
    def _get_bot(self) -> Bot:
        """Get or create bot instance."""
        if self._bot is None:
            self._bot = Bot(token=self.bot_token)
        return self._bot
    
    async def send(self, notification: Notification) -> bool:
        """Send notification via Telegram."""
        if not self.enabled or not self.default_chat_id:
            return False
        
        try:
            bot = self._get_bot()
            
            # Format message with emoji based on severity
            emoji_map = {
                AlertSeverity.INFO: "ℹ️",
                AlertSeverity.WARNING: "⚠️",
                AlertSeverity.ERROR: "❌",
                AlertSeverity.CRITICAL: "🚨",
                AlertSeverity.URGENT: "🔴",
            }
            emoji = emoji_map.get(notification.severity, "📢")
            
            # Build message
            text = f"{emoji} *{notification.title}*\n\n"
            text += f"{notification.message}\n\n"
            
            if notification.building:
                text += f"🏢 Building: `{notification.building}`\n"
            if notification.source:
                text += f"📍 Source: `{notification.source}`\n"
            
            text += f"🕐 {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
            
            # Add mentions for urgent notifications
            if notification.severity == AlertSeverity.URGENT and notification.mentions:
                mention_text = " ".join([f"@{m}" for m in notification.mentions])
                text += f"\n\n👤 {mention_text}"
            
            await bot.send_message(
                chat_id=self.default_chat_id,
                text=text,
                parse_mode="Markdown",
            )
            
            self.logger.debug(f"Sent Telegram notification: {notification.id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to send Telegram notification: {e}")
            return False
    
    def start_bot(self, blocking: bool = False):
        """Start the Telegram bot for receiving commands."""
        if not self.enabled or not _TELEGRAM_AVAILABLE:
            return
        
        if blocking:
            self._run_application()
        else:
            thread = threading.Thread(target=self._run_application, daemon=True)
            thread.start()
    
    def _run_application(self):
        """Run the Telegram application."""
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            self._application = (
                Application.builder()
                .token(self.bot_token)
                .build()
            )
            
            # Add handlers
            self._application.add_handler(CommandHandler("start", self._handle_start))
            self._application.add_handler(CommandHandler("status", self._handle_status))
            self._application.add_handler(CommandHandler("alerts", self._handle_alerts))
            self._application.add_handler(
                MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_message)
            )
            
            self.logger.info("Telegram bot started")
            self._application.run_polling(drop_pending_updates=True)
            
        except Exception as e:
            self.logger.error(f"Telegram bot error: {e}")
    
    async def _handle_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        await update.message.reply_text(
            "🔔 *Paradise City Notifications*\n\n"
            "I'm your notification bot. I'll send you alerts from the city.\n\n"
            "Commands:\n"
            "/status - Get system status\n"
            "/alerts - Get recent alerts\n\n"
            "You'll receive notifications based on your preferences.",
            parse_mode="Markdown",
        )
    
    async def _handle_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command."""
        await update.message.reply_text(
            "✅ *Notification System* is online and ready.",
            parse_mode="Markdown",
        )
    
    async def _handle_alerts(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /alerts command."""
        await update.message.reply_text(
            "📋 Use the Notification Center to view recent alerts.",
            parse_mode="Markdown",
        )
    
    async def _handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle incoming messages."""
        # Pass to registered handlers
        for handler in self._message_handlers:
            try:
                handler(update.message.text)
            except Exception as e:
                self.logger.error(f"Message handler error: {e}")
    
    def on_message(self, handler: Callable[[str], None]):
        """Register a message handler."""
        self._message_handlers.append(handler)
    
    def health_check(self) -> bool:
        """Check Telegram connectivity."""
        if not self.enabled:
            return False
        try:
            bot = self._get_bot()
            loop = asyncio.new_event_loop()
            try:
                me = loop.run_until_complete(bot.get_me())
                self.logger.info(f"Telegram bot connected: @{me.username}")
                return True
            finally:
                loop.close()
        except Exception as e:
            self.logger.error(f"Telegram health check failed: {e}")
            return False


class ConsoleChannel(NotificationChannel):
    """Console output notification channel."""
    
    def __init__(self, enabled: bool = True):
        super().__init__("console", enabled)
    
    async def send(self, notification: Notification) -> bool:
        """Print notification to console."""
        if not self.enabled:
            return False
        
        emoji_map = {
            AlertSeverity.INFO: "ℹ️",
            AlertSeverity.WARNING: "⚠️",
            AlertSeverity.ERROR: "❌",
            AlertSeverity.CRITICAL: "🚨",
            AlertSeverity.URGENT: "🔴",
        }
        emoji = emoji_map.get(notification.severity, "📢")
        
        print(f"\n{emoji} [{notification.severity.value.upper()}] {notification.title}")
        print(f"   {notification.message}")
        if notification.building:
            print(f"   Building: {notification.building}")
        if notification.mentions:
            print(f"   Mentions: {', '.join(notification.mentions)}")
        print(f"   Time: {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        
        return True


class NotificationCenter:
    """
    Central notification management for Paradise City.
    
    Routes notifications to appropriate channels based on rules and preferences.
    """
    
    def __init__(
        self,
        data_dir: Optional[Path] = None,
        enable_telegram: bool = True,
        enable_console: bool = True,
    ):
        self.data_dir = data_dir or Path.home() / ".paradise-city" / "notifications"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.logger = logging.getLogger("paradise.notifications.center")
        
        # Channels
        self.channels: dict[str, NotificationChannel] = {}
        
        if enable_console:
            self.channels["console"] = ConsoleChannel()
        
        if enable_telegram:
            telegram = TelegramChannel()
            if telegram.enabled:
                self.channels["telegram"] = telegram
                # Start bot in background
                telegram.start_bot(blocking=False)
        
        # Lazy imports to avoid circular deps
        self._history: Optional[NotificationHistory] = None
        self._preferences: Optional[PreferenceManager] = None
        self._rules: Optional[Any] = None
        
        # Callbacks for notifications
        self._callbacks: list[Callable[[Notification], None]] = []
    
    @property
    def history(self) -> NotificationHistory:
        """Get notification history manager."""
        if self._history is None:
            from .history import NotificationHistory
            self._history = NotificationHistory(self.data_dir / "history.jsonl")
        return self._history
    
    @property
    def preferences(self) -> PreferenceManager:
        """Get preferences manager."""
        if self._preferences is None:
            from .preferences import PreferenceManager
            self._preferences = PreferenceManager(self.data_dir / "preferences.json")
        return self._preferences
    
    def send_alert(
        self,
        title: str,
        message: str,
        severity: AlertSeverity = AlertSeverity.INFO,
        notification_type: NotificationType = NotificationType.CUSTOM,
        building: Optional[str] = None,
        source: Optional[str] = None,
        metadata: Optional[dict] = None,
        mentions: Optional[list[str]] = None,
    ) -> Notification:
        """
        Send an alert notification.
        
        Args:
            title: Alert title
            message: Alert message
            severity: Alert severity level
            notification_type: Type of notification
            building: Building that generated the alert
            source: Source component
            metadata: Additional data
            mentions: List of user IDs to @ mention
        
        Returns:
            The created Notification
        """
        import uuid
        
        notification = Notification(
            id=str(uuid.uuid4())[:8],
            title=title,
            message=message,
            severity=severity,
            notification_type=notification_type,
            building=building,
            source=source,
            metadata=metadata or {},
            mentions=mentions or [],
        )
        
        # Log to history
        self.history.add(notification)
        
        # Route to channels
        try:
            # Try to use existing event loop
            asyncio.create_task(self._route_notification(notification))
        except RuntimeError:
            # No event loop running, run synchronously
            import threading
            def run_async():
                loop = asyncio.new_event_loop()
                try:
                    loop.run_until_complete(self._route_notification(notification))
                finally:
                    loop.close()
            thread = threading.Thread(target=run_async, daemon=True)
            thread.start()
        
        # Trigger callbacks
        for callback in self._callbacks:
            try:
                callback(notification)
            except Exception as e:
                self.logger.error(f"Callback error: {e}")
        
        return notification
    
    async def _route_notification(self, notification: Notification):
        """Route notification to appropriate channels."""
        # Check preferences for filtering
        prefs = self.preferences.get_building_preferences(notification.building)
        
        for name, channel in self.channels.items():
            # Check if channel is enabled for this severity
            if notification.severity.value not in prefs.allowed_severities:
                continue
            
            # Check building-specific channel preferences
            if name not in prefs.channels:
                continue
            
            try:
                await channel.send(notification)
            except Exception as e:
                self.logger.error(f"Failed to send to {name}: {e}")
    
    def register_callback(self, callback: Callable[[Notification], None]):
        """Register a callback for new notifications."""
        self._callbacks.append(callback)
    
    def get_channel(self, name: str) -> Optional[NotificationChannel]:
        """Get a notification channel by name."""
        return self.channels.get(name)
    
    def health_check(self) -> dict:
        """Check health of all channels."""
        return {
            name: channel.health_check()
            for name, channel in self.channels.items()
        }
    
    def status(self) -> dict:
        """Get notification center status."""
        return {
            "channels": list(self.channels.keys()),
            "channel_health": self.health_check(),
            "history_count": len(self.history.get_recent(limit=1000)),
            "preferences_loaded": self._preferences is not None,
        }
