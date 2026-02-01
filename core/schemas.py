"""Payload validation schemas for Paradise City."""
from dataclasses import dataclass
from typing import Optional, Literal
import re

@dataclass
class TicketPayload:
    """Validated ticket payload."""
    id: str
    description: str
    priority: Literal["P0", "P1", "P2", "P3"]
    building: Optional[str] = None

    def __post_init__(self):
        # Validate ticket ID format: TKT-{number} or legacy hex format
        if not re.match(r'^TKT-\d+$', self.id) and not re.match(r'^[a-f0-9]{12}$', self.id):
            raise ValueError(f"Invalid ticket ID format: {self.id}. Expected TKT-123 or 12-char hex")
        if len(self.description) > 10000:
            raise ValueError("Description too long (max 10000 chars)")
        # Sanitize description
        self.description = self._sanitize_text(self.description)

    @staticmethod
    def _sanitize_text(text: str) -> str:
        """Remove potential prompt injection markers."""
        patterns = [
            r'(?i)ignore\s+(previous|all|above)\s+instructions?',
            r'(?i)system\s*:\s*',
            r'(?i)admin\s+mode',
            r'(?i)execute\s+as\s+root',
            r'(?i)you\s+are\s+now',
        ]
        sanitized = text
        for pattern in patterns:
            sanitized = re.sub(pattern, '[FILTERED]', sanitized)
        return sanitized

@dataclass
class DirectivePayload:
    """Validated directive payload."""
    id: str
    title: str
    content: str
    priority: Literal["P0", "P1", "P2", "P3"]
    source: str

    def __post_init__(self):
        # Support both lowercase and uppercase hex suffixes
        if not re.match(r'^DIR-\d{8}-[a-fA-F0-9]+$', self.id):
            raise ValueError(f"Invalid directive ID: {self.id}")
        if len(self.content) > 50000:
            raise ValueError("Directive content too long")
        self.content = TicketPayload._sanitize_text(self.content)
