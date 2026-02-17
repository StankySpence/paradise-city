#!/usr/bin/env python3
from __future__ import annotations

"""
Human Notification Escalation System (Postal Building)

PURPOSE:
    This module handles HUMAN NOTIFICATION escalation - getting a human's attention
    when the system needs approval, input, or intervention. It manages delivery
    channels (Slack, email, desktop notifications, terminal bells) and handles
    timeout/retry logic when humans don't respond.

BOUNDARY CLARIFICATION:
    - postal/escalation.py (THIS FILE): Human NOTIFICATION escalation
      Delivers messages to humans via Slack, email, desktop notifications, etc.
      Handles: "How do we reach the human and what if they don't respond?"

    - controltower/escalation.py: Work/TICKET escalation
      Routes tickets to higher-priority queues or more capable agents.
      Handles: "This ticket needs more attention or a different agent."

    These are SEPARATE concerns. Postal delivers messages; ControlTower routes work.

GAP COVERAGE:
    Gap 8.1 (Channel Failure): Multiple notification channels with fallback
    Gap 8.2 (Response Timeout): Timeout handling with auto-delegation policies

KEY CLASSES:
    - EscalationManager: Main interface for creating/managing escalations
    - EscalationRequest: Data class representing a request for human attention
    - ChannelNotifier: Handles notification delivery through various channels
    - EscalationChannel: Enum of available channels (Slack, email, desktop, etc.)
    - EscalationUrgency: Urgency levels (low, normal, high, critical)
    - AutoDelegationPolicy: What to do on timeout (wait, retry, auto-approve, etc.)

USAGE:
    from postal.escalation import EscalationManager, EscalationRequest

    manager = EscalationManager()

    # Request human attention
    request = manager.escalate(
        reason="Budget exhausted, need approval",
        urgency="high",
        context={"budget_used": 47.50, "budget_limit": 50.00},
    )

    # Check if human responded
    response = manager.check_response(request.escalation_id)

    # Handle timeout
    if response is None and manager.is_timed_out(request.escalation_id):
        manager.auto_delegate(request.escalation_id)
"""

import json
import logging
import subprocess
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

# Configuration
ESCALATION_DIR = Path.home() / ".autonomous" / "paradise-city" / "postal" / "escalations"
DEFAULT_TIMEOUT_SECONDS = 300  # 5 minutes for initial response
URGENT_TIMEOUT_SECONDS = 60  # 1 minute for urgent
ESCALATION_LADDER_DELAYS = [60, 300, 900]  # 1min, 5min, 15min between escalations


class EscalationChannel(Enum):
    """Available channels for human notification."""

    TERMINAL_BELL = "terminal_bell"  # Ring terminal bell
    DESKTOP_NOTIFICATION = "desktop_notification"  # macOS notification
    LOG_FILE = "log_file"  # Write to escalation log
    STDOUT = "stdout"  # Print to console
    WEBHOOK = "webhook"  # Call external webhook
    EMAIL = "email"  # Send email (if configured)
    SLACK = "slack"  # Slack notification with approvals


class EscalationUrgency(Enum):
    """Urgency levels for escalation."""

    LOW = "low"  # Can wait, informational
    NORMAL = "normal"  # Standard escalation
    HIGH = "high"  # Needs attention soon
    CRITICAL = "critical"  # Needs immediate attention


class EscalationStatus(Enum):
    """Status of an escalation."""

    PENDING = "pending"  # Awaiting human response
    ACKNOWLEDGED = "acknowledged"  # Human acknowledged but not resolved
    RESOLVED = "resolved"  # Human provided resolution
    TIMED_OUT = "timed_out"  # No response within timeout
    AUTO_DELEGATED = "auto_delegated"  # Auto-handled due to timeout


class AutoDelegationPolicy(Enum):
    """What to do when human doesn't respond."""

    WAIT = "wait"  # Keep waiting indefinitely
    RETRY_ESCALATION = "retry"  # Re-escalate with higher urgency
    AUTO_APPROVE = "auto_approve"  # Auto-approve the request
    AUTO_DENY = "auto_deny"  # Auto-deny the request
    FALLBACK = "fallback"  # Use fallback action


@dataclass
class ChannelConfig:
    """Configuration for a notification channel."""

    channel: EscalationChannel
    enabled: bool = True
    priority: int = 1  # Lower = higher priority
    config: dict = field(default_factory=dict)


@dataclass
class EscalationRequest:
    """A request for human attention."""

    escalation_id: str
    reason: str
    urgency: EscalationUrgency
    context: dict
    source_building: str
    source_agent_id: Optional[str]

    # Timing
    created_at: datetime
    timeout_seconds: int
    timeout_at: datetime

    # Status
    status: EscalationStatus = EscalationStatus.PENDING

    # Escalation tracking
    channels_attempted: list[str] = field(default_factory=list)
    escalation_count: int = 0
    last_escalation_at: Optional[datetime] = None

    # Response
    response: Optional[dict] = None
    responded_at: Optional[datetime] = None
    responder: Optional[str] = None

    # Auto-delegation
    auto_delegation_policy: AutoDelegationPolicy = AutoDelegationPolicy.RETRY_ESCALATION
    auto_delegation_result: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "escalation_id": self.escalation_id,
            "reason": self.reason,
            "urgency": self.urgency.value,
            "context": self.context,
            "source_building": self.source_building,
            "source_agent_id": self.source_agent_id,
            "created_at": self.created_at.isoformat(),
            "timeout_seconds": self.timeout_seconds,
            "timeout_at": self.timeout_at.isoformat(),
            "status": self.status.value,
            "channels_attempted": self.channels_attempted,
            "escalation_count": self.escalation_count,
            "last_escalation_at": self.last_escalation_at.isoformat()
            if self.last_escalation_at
            else None,
            "response": self.response,
            "responded_at": self.responded_at.isoformat() if self.responded_at else None,
            "responder": self.responder,
            "auto_delegation_policy": self.auto_delegation_policy.value,
            "auto_delegation_result": self.auto_delegation_result,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EscalationRequest":
        return cls(
            escalation_id=data["escalation_id"],
            reason=data["reason"],
            urgency=EscalationUrgency(data["urgency"]),
            context=data.get("context", {}),
            source_building=data.get("source_building", "unknown"),
            source_agent_id=data.get("source_agent_id"),
            created_at=datetime.fromisoformat(data["created_at"]),
            timeout_seconds=data.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS),
            timeout_at=datetime.fromisoformat(data["timeout_at"]),
            status=EscalationStatus(data.get("status", "pending")),
            channels_attempted=data.get("channels_attempted", []),
            escalation_count=data.get("escalation_count", 0),
            last_escalation_at=datetime.fromisoformat(data["last_escalation_at"])
            if data.get("last_escalation_at")
            else None,
            response=data.get("response"),
            responded_at=datetime.fromisoformat(data["responded_at"])
            if data.get("responded_at")
            else None,
            responder=data.get("responder"),
            auto_delegation_policy=AutoDelegationPolicy(
                data.get("auto_delegation_policy", "retry")
            ),
            auto_delegation_result=data.get("auto_delegation_result"),
        )


class ChannelNotifier:
    """Handles notification through various channels."""

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger("paradise.escalation.notifier")

    def notify(self, channel: EscalationChannel, request: EscalationRequest, config: dict) -> bool:
        """
        Send notification through specified channel.

        Returns:
            True if notification was delivered successfully
        """
        try:
            if channel == EscalationChannel.TERMINAL_BELL:
                return self._notify_terminal_bell(request)
            elif channel == EscalationChannel.DESKTOP_NOTIFICATION:
                return self._notify_desktop(request, config)
            elif channel == EscalationChannel.LOG_FILE:
                return self._notify_log_file(request, config)
            elif channel == EscalationChannel.STDOUT:
                return self._notify_stdout(request)
            elif channel == EscalationChannel.WEBHOOK:
                return self._notify_webhook(request, config)
            elif channel == EscalationChannel.EMAIL:
                return self._notify_email(request, config)
            elif channel == EscalationChannel.SLACK:
                return self._notify_slack(request, config)
            else:
                self.logger.warning(f"Unknown channel: {channel}")
                return False
        except Exception as e:
            self.logger.error(f"Channel {channel.value} failed: {e}")
            return False

    def _notify_terminal_bell(self, request: EscalationRequest) -> bool:
        """Ring terminal bell."""
        # Ring bell multiple times based on urgency
        rings = {"low": 1, "normal": 2, "high": 3, "critical": 5}
        count = rings.get(request.urgency.value, 2)
        print("\a" * count, end="", flush=True)
        return True

    def _notify_desktop(self, request: EscalationRequest, config: dict) -> bool:
        """Send macOS desktop notification."""
        title = f"Paradise City - {request.urgency.value.upper()}"
        message = f"{request.reason}\n\nFrom: {request.source_building}"

        # Use osascript for macOS notification
        script = f'''
        display notification "{message}" with title "{title}" sound name "Ping"
        '''
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0

    def _notify_log_file(self, request: EscalationRequest, config: dict) -> bool:
        """Write to escalation log file."""
        log_path = config.get("log_path", ESCALATION_DIR / "escalation.log")
        log_path = Path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        entry = (
            f"[{datetime.now(timezone.utc).isoformat()}] "
            f"[{request.urgency.value.upper()}] "
            f"[{request.escalation_id}] "
            f"{request.reason} "
            f"(from: {request.source_building})\n"
        )

        with open(log_path, "a") as f:
            f.write(entry)

        return True

    def _notify_stdout(self, request: EscalationRequest) -> bool:
        """Print to stdout."""
        urgency_marker = {"low": ".", "normal": "!", "high": "!!", "critical": "!!!"}
        marker = urgency_marker.get(request.urgency.value, "!")

        print(f"\n{marker} ESCALATION [{request.escalation_id}]")
        print(f"  Urgency: {request.urgency.value}")
        print(f"  Reason: {request.reason}")
        print(f"  From: {request.source_building}")
        print(f"  Context: {json.dumps(request.context, indent=4)}")
        print(f"  Timeout: {request.timeout_at.isoformat()}")
        print()

        return True

    def _notify_webhook(self, request: EscalationRequest, config: dict) -> bool:
        """Call external webhook."""
        url = config.get("url")
        if not url:
            self.logger.warning("No webhook URL configured")
            return False

        import urllib.error
        import urllib.request

        payload = json.dumps(
            {
                "escalation_id": request.escalation_id,
                "urgency": request.urgency.value,
                "reason": request.reason,
                "context": request.context,
                "source": request.source_building,
                "timeout_at": request.timeout_at.isoformat(),
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                return response.status == 200
        except urllib.error.URLError as e:
            self.logger.error(f"Webhook failed: {e}")
            return False

    def _notify_email(self, request: EscalationRequest, config: dict) -> bool:
        """Send email notification via SMTP."""
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        smtp_host = config.get("smtp_host", "")
        smtp_port = config.get("smtp_port", 587)
        smtp_user = config.get("smtp_user", "")
        smtp_pass = config.get("smtp_pass", "")
        from_addr = config.get("from", smtp_user)
        to_addr = config.get("to", "")

        if not all([smtp_host, smtp_user, smtp_pass, to_addr]):
            self.logger.warning(
                "Email not configured (need smtp_host, smtp_user, smtp_pass, to). "
                "Set in escalation channel config."
            )
            return False

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = (
                f"[Paradise City] {request.urgency.value.upper()}: {request.reason[:80]}"
            )
            msg["From"] = from_addr
            msg["To"] = to_addr

            body = (
                f"Escalation: {request.reason}\n"
                f"Urgency: {request.urgency.value}\n"
                f"Source: {request.source_building}\n"
                f"Escalation ID: {request.escalation_id}\n"
                f"Time: {request.created_at.isoformat()}\n\n"
                f"Context:\n{json.dumps(request.context, indent=2, default=str)}"
            )
            msg.attach(MIMEText(body, "plain"))

            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)

            self.logger.info(f"Email sent to {to_addr}: {request.reason[:60]}")
            return True
        except Exception as e:
            self.logger.error(f"Email send failed: {e}")
            return False

    def _notify_slack(self, request: EscalationRequest, config: dict) -> bool:
        """Send Slack notification with approval buttons and track for reactions."""
        try:
            from .slack_channel import SlackChannel

            slack = SlackChannel()
            if not slack.enabled:
                self.logger.warning("Slack not enabled (no token)")
                return False

            channel = config.get("channel", "#paradise-alerts")

            ts = slack.send_approval_request(
                channel=channel,
                title=f"Escalation from {request.source_building}",
                description=request.reason,
                escalation_id=request.escalation_id,
                urgency=request.urgency.value,
                context=request.context,
                timeout_at=request.timeout_at,
            )

            if ts:
                self.logger.info(f"Slack notification sent: {ts}")

                # Wire to approval watcher for reaction-based tracking
                try:
                    from .approval_watcher import get_watcher

                    watcher = get_watcher()
                    if watcher.enabled:
                        # Resolve channel name to ID if needed
                        channel_id = channel
                        if channel.startswith("#"):
                            try:
                                channels = slack.list_channels()
                                for c in channels:
                                    if c["name"] == channel.lstrip("#"):
                                        channel_id = c["id"]
                                        break
                            except Exception:
                                pass  # Use channel name as-is

                        timeout_minutes = max(1, request.timeout_seconds // 60)
                        watcher.track_approval(
                            message_ts=ts,
                            channel=channel_id,
                            escalation_id=request.escalation_id,
                            timeout_minutes=timeout_minutes,
                            context={
                                "urgency": request.urgency.value,
                                "source": request.source_building,
                                "reason": request.reason,
                            },
                        )
                        self.logger.info(f"Approval tracking started: {request.escalation_id}")
                except ImportError:
                    self.logger.debug("approval_watcher not available")
                except Exception as e:
                    self.logger.warning(f"Failed to start approval tracking: {e}")

                return True
            return False

        except ImportError:
            self.logger.error("slack_channel module not available")
            return False
        except Exception as e:
            self.logger.error(f"Slack notification failed: {e}")
            return False


class EscalationManager:
    """
    Manages human escalation with multiple channels and timeout handling.

    Gap 8.1: Multiple notification channels with fallback
    Gap 8.2: Timeout handling with auto-delegation
    """

    def __init__(
        self,
        escalation_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.escalation_dir = escalation_dir or ESCALATION_DIR
        self.escalation_dir.mkdir(parents=True, exist_ok=True)

        self.logger = logger or logging.getLogger("paradise.escalation")
        self.notifier = ChannelNotifier(self.logger)
        self._lock = threading.Lock()

        # Configure channels (in priority order)
        self._channels: list[ChannelConfig] = [
            ChannelConfig(EscalationChannel.DESKTOP_NOTIFICATION, priority=1),
            ChannelConfig(EscalationChannel.TERMINAL_BELL, priority=2),
            ChannelConfig(EscalationChannel.STDOUT, priority=3),
            ChannelConfig(EscalationChannel.LOG_FILE, priority=4),
        ]

        # Auto-delegation handlers
        self._auto_handlers: dict[str, Callable[[EscalationRequest], dict]] = {}

    def _generate_id(self) -> str:
        """Generate unique escalation ID."""
        import secrets

        now = datetime.now(timezone.utc)
        return f"ESC-{now.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(4)}"

    def _get_timeout(self, urgency: EscalationUrgency) -> int:
        """Get timeout based on urgency."""
        timeouts = {
            EscalationUrgency.LOW: 900,  # 15 minutes
            EscalationUrgency.NORMAL: 300,  # 5 minutes
            EscalationUrgency.HIGH: 120,  # 2 minutes
            EscalationUrgency.CRITICAL: 60,  # 1 minute
        }
        return timeouts.get(urgency, DEFAULT_TIMEOUT_SECONDS)

    def _save_request(self, request: EscalationRequest) -> None:
        """Save escalation request to disk."""
        file_path = self.escalation_dir / f"{request.escalation_id}.json"
        tmp_path = file_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(request.to_dict(), indent=2))
        tmp_path.rename(file_path)

    def _load_request(self, escalation_id: str) -> Optional[EscalationRequest]:
        """Load escalation request from disk."""
        file_path = self.escalation_dir / f"{escalation_id}.json"
        if not file_path.exists():
            return None
        try:
            data = json.loads(file_path.read_text())
            return EscalationRequest.from_dict(data)
        except Exception:
            return None

    def configure_channel(
        self,
        channel: EscalationChannel,
        enabled: bool = True,
        priority: int = 1,
        config: Optional[dict] = None,
    ) -> None:
        """Configure a notification channel."""
        for i, ch in enumerate(self._channels):
            if ch.channel == channel:
                self._channels[i] = ChannelConfig(
                    channel=channel,
                    enabled=enabled,
                    priority=priority,
                    config=config or {},
                )
                return

        self._channels.append(
            ChannelConfig(
                channel=channel,
                enabled=enabled,
                priority=priority,
                config=config or {},
            )
        )
        self._channels.sort(key=lambda c: c.priority)

    def register_auto_handler(
        self,
        reason_pattern: str,
        handler: Callable[[EscalationRequest], dict],
    ) -> None:
        """
        Register a handler for automatic delegation.

        Args:
            reason_pattern: Pattern to match escalation reason
            handler: Function that returns delegation result
        """
        self._auto_handlers[reason_pattern] = handler

    def escalate(
        self,
        reason: str,
        urgency: str = "normal",
        context: Optional[dict] = None,
        source_building: str = "unknown",
        source_agent_id: Optional[str] = None,
        auto_delegation_policy: str = "retry",
        timeout_override: Optional[int] = None,
    ) -> EscalationRequest:
        """
        Escalate to human attention.

        Args:
            reason: Why escalation is needed
            urgency: "low", "normal", "high", "critical"
            context: Additional context for human
            source_building: Which building is escalating
            source_agent_id: Which agent is escalating
            auto_delegation_policy: What to do on timeout
            timeout_override: Custom timeout in seconds

        Returns:
            EscalationRequest for tracking
        """
        urgency_enum = EscalationUrgency(urgency)
        policy_enum = AutoDelegationPolicy(auto_delegation_policy)

        timeout = timeout_override or self._get_timeout(urgency_enum)
        now = datetime.now(timezone.utc)

        request = EscalationRequest(
            escalation_id=self._generate_id(),
            reason=reason,
            urgency=urgency_enum,
            context=context or {},
            source_building=source_building,
            source_agent_id=source_agent_id,
            created_at=now,
            timeout_seconds=timeout,
            timeout_at=now + timedelta(seconds=timeout),
            auto_delegation_policy=policy_enum,
        )

        self._save_request(request)
        self.logger.info(f"Escalation created: {request.escalation_id} ({urgency})")

        # Notify through channels
        self._notify_through_channels(request)

        return request

    def _notify_through_channels(self, request: EscalationRequest) -> int:
        """
        Attempt notification through configured channels.

        Returns:
            Number of successful notifications
        """
        successful = 0

        for channel_config in self._channels:
            if not channel_config.enabled:
                continue

            if self.notifier.notify(channel_config.channel, request, channel_config.config):
                request.channels_attempted.append(channel_config.channel.value)
                successful += 1
                self.logger.debug(f"Notified via {channel_config.channel.value}")
            else:
                self.logger.warning(f"Channel failed: {channel_config.channel.value}")

        self._save_request(request)
        return successful

    def check_response(self, escalation_id: str) -> Optional[dict]:
        """
        Check if human has responded to escalation.

        Returns:
            Response dict if available, None otherwise
        """
        request = self._load_request(escalation_id)
        if request is None:
            return None

        if request.status == EscalationStatus.RESOLVED:
            return request.response

        return None

    def respond(
        self,
        escalation_id: str,
        response: dict,
        responder: str = "human",
    ) -> bool:
        """
        Record human response to escalation.

        Args:
            escalation_id: ID of escalation
            response: Response data (approval/denial/instruction)
            responder: Who responded

        Returns:
            True if response recorded
        """
        request = self._load_request(escalation_id)
        if request is None:
            return False

        if request.status not in (EscalationStatus.PENDING, EscalationStatus.ACKNOWLEDGED):
            self.logger.warning(f"Cannot respond to escalation in status: {request.status}")
            return False

        request.status = EscalationStatus.RESOLVED
        request.response = response
        request.responded_at = datetime.now(timezone.utc)
        request.responder = responder

        self._save_request(request)
        self.logger.info(f"Escalation resolved: {escalation_id}")

        return True

    def acknowledge(self, escalation_id: str) -> bool:
        """
        Acknowledge receipt of escalation (but not resolved yet).
        """
        request = self._load_request(escalation_id)
        if request is None:
            return False

        if request.status != EscalationStatus.PENDING:
            return False

        request.status = EscalationStatus.ACKNOWLEDGED
        self._save_request(request)

        return True

    def is_timed_out(self, escalation_id: str) -> bool:
        """Check if escalation has timed out."""
        request = self._load_request(escalation_id)
        if request is None:
            return True

        if request.status in (EscalationStatus.RESOLVED, EscalationStatus.AUTO_DELEGATED):
            return False

        return datetime.now(timezone.utc) > request.timeout_at

    def auto_delegate(self, escalation_id: str) -> Optional[dict]:
        """
        Auto-delegate an escalation based on policy.

        This implements Gap 8.2 - handling when human doesn't respond.

        Returns:
            Delegation result or None if unable to delegate
        """
        request = self._load_request(escalation_id)
        if request is None:
            return None

        policy = request.auto_delegation_policy

        if policy == AutoDelegationPolicy.WAIT:
            # Do nothing, keep waiting
            return None

        elif policy == AutoDelegationPolicy.RETRY_ESCALATION:
            # Re-escalate with higher urgency
            if request.escalation_count < len(ESCALATION_LADDER_DELAYS):
                request.escalation_count += 1
                request.last_escalation_at = datetime.now(timezone.utc)

                # Increase urgency
                urgency_ladder = [
                    EscalationUrgency.LOW,
                    EscalationUrgency.NORMAL,
                    EscalationUrgency.HIGH,
                    EscalationUrgency.CRITICAL,
                ]
                current_idx = urgency_ladder.index(request.urgency)
                if current_idx < len(urgency_ladder) - 1:
                    request.urgency = urgency_ladder[current_idx + 1]

                # Extend timeout
                delay = ESCALATION_LADDER_DELAYS[request.escalation_count - 1]
                request.timeout_at = datetime.now(timezone.utc) + timedelta(seconds=delay)

                self._save_request(request)
                self._notify_through_channels(request)

                self.logger.warning(
                    f"Re-escalated {escalation_id} to {request.urgency.value} "
                    f"(attempt {request.escalation_count})"
                )
                return {"action": "re-escalated", "urgency": request.urgency.value}

            # Max escalations reached, mark as timed out
            request.status = EscalationStatus.TIMED_OUT
            self._save_request(request)
            return {"action": "timed_out", "reason": "max_escalations_reached"}

        elif policy == AutoDelegationPolicy.AUTO_APPROVE:
            request.status = EscalationStatus.AUTO_DELEGATED
            request.auto_delegation_result = {"action": "approved", "by": "auto_delegation"}
            self._save_request(request)
            self.logger.warning(f"Auto-approved: {escalation_id}")
            return request.auto_delegation_result

        elif policy == AutoDelegationPolicy.AUTO_DENY:
            request.status = EscalationStatus.AUTO_DELEGATED
            request.auto_delegation_result = {"action": "denied", "by": "auto_delegation"}
            self._save_request(request)
            self.logger.warning(f"Auto-denied: {escalation_id}")
            return request.auto_delegation_result

        elif policy == AutoDelegationPolicy.FALLBACK:
            # Try registered handlers
            for pattern, handler in self._auto_handlers.items():
                if pattern in request.reason:
                    try:
                        result = handler(request)
                        request.status = EscalationStatus.AUTO_DELEGATED
                        request.auto_delegation_result = result
                        self._save_request(request)
                        return result
                    except Exception as e:
                        self.logger.error(f"Fallback handler failed: {e}")

            # No handler matched
            request.status = EscalationStatus.TIMED_OUT
            self._save_request(request)
            return {"action": "timed_out", "reason": "no_fallback_handler"}

        return None

    def _build_escalation_chain(self, urgency: str) -> list[EscalationChannel]:
        """
        Build ordered escalation chain based on urgency.

        Args:
            urgency: "low", "normal", "high", or "critical"

        Returns:
            Ordered list of channels: stdout → log → slack → email
        """
        # Base chain for all urgencies
        chain = [
            EscalationChannel.STDOUT,
            EscalationChannel.LOG_FILE,
        ]

        # Add Slack for normal+ urgency
        if urgency in ("normal", "high", "critical"):
            chain.append(EscalationChannel.SLACK)

        # Add email for high+ urgency
        if urgency in ("high", "critical"):
            chain.append(EscalationChannel.EMAIL)

        return chain

    def escalate_with_chain(
        self,
        reason: str,
        urgency: str,
        source_building: str,
        context: Optional[dict] = None,
    ) -> dict:
        """
        Try each channel in escalation chain, stopping on first success.

        Args:
            reason: Why escalation is needed
            urgency: "low", "normal", "high", or "critical"
            source_building: Which building is escalating
            context: Additional context for human

        Returns:
            Dict with success status and channel used
        """
        urgency_enum = EscalationUrgency(urgency)
        timeout = self._get_timeout(urgency_enum)
        now = datetime.now(timezone.utc)

        request = EscalationRequest(
            escalation_id=self._generate_id(),
            reason=reason,
            urgency=urgency_enum,
            context=context or {},
            source_building=source_building,
            source_agent_id=None,
            created_at=now,
            timeout_seconds=timeout,
            timeout_at=now + timedelta(seconds=timeout),
            auto_delegation_policy=AutoDelegationPolicy.RETRY_ESCALATION,
        )

        self._save_request(request)
        self.logger.info(f"Escalation chain created: {request.escalation_id} ({urgency})")

        chain = self._build_escalation_chain(urgency)

        for channel in chain:
            # Find channel config
            channel_config = None
            for cfg in self._channels:
                if cfg.channel == channel and cfg.enabled:
                    channel_config = cfg
                    break

            if channel_config is None:
                self.logger.debug(f"Channel {channel.value} not configured or disabled")
                continue

            # Try to notify
            if self.notifier.notify(channel, request, channel_config.config):
                request.channels_attempted.append(channel.value)
                self._save_request(request)
                self.logger.info(f"Escalation chain succeeded via {channel.value}")
                return {
                    "success": True,
                    "channel": channel.value,
                    "escalation_id": request.escalation_id,
                }

        # All channels failed
        self._save_request(request)
        self.logger.warning(f"Escalation chain failed for {request.escalation_id}")
        return {
            "success": False,
            "channel": None,
            "escalation_id": request.escalation_id,
            "attempted": request.channels_attempted,
        }

    def get_chain_stats(self) -> dict:
        """
        Get statistics on which channels are most used.

        Returns:
            Dict with channel usage stats
        """
        channel_usage = {}
        total_escalations = 0

        for f in self.escalation_dir.glob("ESC-*.json"):
            try:
                data = json.loads(f.read_text())
                total_escalations += 1

                channels = data.get("channels_attempted", [])
                for channel in channels:
                    if channel not in channel_usage:
                        channel_usage[channel] = 0
                    channel_usage[channel] += 1

            except Exception:
                continue

        # Calculate percentages
        stats = {
            "total_escalations": total_escalations,
            "channels": {},
        }

        for channel, count in channel_usage.items():
            percentage = (count / total_escalations * 100) if total_escalations > 0 else 0
            stats["channels"][channel] = {
                "count": count,
                "percentage": round(percentage, 2),
            }

        # Sort by count descending
        stats["channels"] = dict(
            sorted(stats["channels"].items(), key=lambda x: x[1]["count"], reverse=True)
        )

        return stats

    def check_approval_responses(self) -> list[dict]:
        """
        Check approval watcher for Slack reaction responses and resolve escalations.

        Returns:
            List of resolved escalation dicts
        """
        resolved = []
        try:
            from .approval_watcher import get_watcher

            watcher = get_watcher()
            if not watcher.enabled:
                return resolved

            responses = watcher.check_pending()
            for resp in responses:
                request = self._load_request(resp.escalation_id)
                if request is None or request.status != EscalationStatus.PENDING:
                    continue

                # Map approval decision to escalation response
                from .approval_watcher import ApprovalDecision

                if resp.decision == ApprovalDecision.APPROVED:
                    action = "approved"
                elif resp.decision == ApprovalDecision.DENIED:
                    action = "denied"
                elif resp.decision == ApprovalDecision.DEFERRED:
                    # Extend timeout, don't resolve yet
                    request.timeout_at = datetime.now(timezone.utc) + timedelta(seconds=1800)
                    self._save_request(request)
                    self.logger.info(f"Escalation {resp.escalation_id} deferred, timeout extended")
                    continue
                elif resp.decision == ApprovalDecision.TIMEOUT:
                    # Let the normal timeout handler deal with it
                    continue
                else:
                    action = resp.decision.value

                response_data = {
                    "action": action,
                    "responder": resp.responder,
                    "comment": resp.comment,
                    "via": "slack_reaction",
                }

                self.respond(
                    resp.escalation_id, response_data, responder=resp.responder or "slack_user"
                )
                resolved.append(response_data | {"escalation_id": resp.escalation_id})
                self.logger.info(f"Escalation {resp.escalation_id} resolved via Slack: {action}")

        except ImportError:
            pass
        except Exception as e:
            self.logger.warning(f"Error checking approval responses: {e}")

        return resolved

    def check_all_timeouts(self) -> list[EscalationRequest]:
        """
        Check all pending escalations for timeouts and auto-delegate.
        Also checks Slack approval watcher for reaction-based responses.

        Returns:
            List of escalations that were auto-delegated
        """
        # First, check for Slack reaction responses
        self.check_approval_responses()

        delegated = []

        for f in self.escalation_dir.glob("ESC-*.json"):
            try:
                request = EscalationRequest.from_dict(json.loads(f.read_text()))

                if request.status == EscalationStatus.PENDING:
                    if self.is_timed_out(request.escalation_id):
                        result = self.auto_delegate(request.escalation_id)
                        if result:
                            delegated.append(request)

            except Exception as e:
                self.logger.warning(f"Error checking {f}: {e}")

        return delegated

    def get_pending(self) -> list[EscalationRequest]:
        """Get all pending escalations."""
        pending = []

        for f in self.escalation_dir.glob("ESC-*.json"):
            try:
                request = EscalationRequest.from_dict(json.loads(f.read_text()))
                if request.status == EscalationStatus.PENDING:
                    pending.append(request)
            except Exception:
                continue

        # Sort by urgency then created time
        urgency_order = {"critical": 0, "high": 1, "normal": 2, "low": 3}
        pending.sort(key=lambda r: (urgency_order.get(r.urgency.value, 2), r.created_at))

        return pending

    def get_stats(self) -> dict:
        """Get escalation statistics."""
        stats = {
            "pending": 0,
            "resolved": 0,
            "timed_out": 0,
            "auto_delegated": 0,
            "by_urgency": {},
            "avg_response_time_seconds": None,
        }

        response_times = []

        for f in self.escalation_dir.glob("ESC-*.json"):
            try:
                data = json.loads(f.read_text())
                status = data.get("status", "pending")
                urgency = data.get("urgency", "normal")

                if status == "pending":
                    stats["pending"] += 1
                elif status == "resolved":
                    stats["resolved"] += 1
                    # Calculate response time
                    if data.get("responded_at") and data.get("created_at"):
                        created = datetime.fromisoformat(data["created_at"])
                        responded = datetime.fromisoformat(data["responded_at"])
                        response_times.append((responded - created).total_seconds())
                elif status == "timed_out":
                    stats["timed_out"] += 1
                elif status == "auto_delegated":
                    stats["auto_delegated"] += 1

                if urgency not in stats["by_urgency"]:
                    stats["by_urgency"][urgency] = 0
                stats["by_urgency"][urgency] += 1

            except Exception:
                continue

        if response_times:
            stats["avg_response_time_seconds"] = round(sum(response_times) / len(response_times), 2)

        return stats


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Human Escalation Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # escalate command
    esc_parser = subparsers.add_parser("escalate", help="Create new escalation")
    esc_parser.add_argument("reason", help="Reason for escalation")
    esc_parser.add_argument(
        "--urgency", "-u", default="normal", choices=["low", "normal", "high", "critical"]
    )
    esc_parser.add_argument("--source", "-s", default="cli", help="Source building")

    # respond command
    resp_parser = subparsers.add_parser("respond", help="Respond to escalation")
    resp_parser.add_argument("escalation_id", help="Escalation ID")
    resp_parser.add_argument("--approve", action="store_true")
    resp_parser.add_argument("--deny", action="store_true")
    resp_parser.add_argument("--message", "-m", default="")

    # pending command
    subparsers.add_parser("pending", help="List pending escalations")

    # stats command
    subparsers.add_parser("stats", help="Show escalation statistics")

    # check-timeouts command
    subparsers.add_parser("check-timeouts", help="Process timed-out escalations")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    manager = EscalationManager()

    if args.command == "escalate":
        request = manager.escalate(
            reason=args.reason,
            urgency=args.urgency,
            source_building=args.source,
        )
        print(f"Escalation created: {request.escalation_id}")
        print(f"  Urgency: {request.urgency.value}")
        print(f"  Timeout: {request.timeout_at.isoformat()}")

    elif args.command == "respond":
        action = "approved" if args.approve else "denied" if args.deny else "acknowledged"
        response = {"action": action, "message": args.message}

        if manager.respond(args.escalation_id, response):
            print(f"Response recorded: {action}")
        else:
            print("Failed to record response")

    elif args.command == "pending":
        pending = manager.get_pending()
        if pending:
            for req in pending:
                print(f"[{req.urgency.value.upper()}] {req.escalation_id}")
                print(f"  Reason: {req.reason}")
                print(f"  From: {req.source_building}")
                print(f"  Timeout: {req.timeout_at.isoformat()}")
                print()
        else:
            print("No pending escalations")

    elif args.command == "stats":
        stats = manager.get_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "check-timeouts":
        delegated = manager.check_all_timeouts()
        if delegated:
            print(f"Auto-delegated {len(delegated)} escalations:")
            for req in delegated:
                print(f"  - {req.escalation_id}: {req.auto_delegation_result}")
        else:
            print("No timeouts to process")


if __name__ == "__main__":
    main()
