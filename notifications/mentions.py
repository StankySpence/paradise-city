#!/usr/bin/env python3
"""
Mentions - Handle @ mentions and user resolution for urgent alerts.

Parses mention strings and resolves them to user IDs.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .preferences import PreferenceManager, UserPreferences

logger = logging.getLogger("paradise.notifications.mentions")


@dataclass
class Mention:
    """A parsed mention."""
    raw: str
    type: str  # "username", "role", "channel", "all"
    identifier: str
    resolved_id: Optional[str] = None
    resolved_name: Optional[str] = None


class MentionParser:
    """
    Parse @ mentions from notification text.
    
    Supports formats like:
    - @username
    - @role:admin
    - @channel:telegram
    - @all
    """
    
    MENTION_PATTERN = re.compile(r"@(\w+)(?::(\w+))?")
    
    def parse(self, text: str) -> list[Mention]:
        """Parse all mentions from text."""
        mentions = []
        
        for match in self.MENTION_PATTERN.finditer(text):
            identifier = match.group(1)
            qualifier = match.group(2)
            
            if identifier == "all":
                mention_type = "all"
            elif identifier in ("role", "group"):
                mention_type = "role"
                identifier = qualifier or "admin"
            elif identifier in ("channel", "ch"):
                mention_type = "channel"
                identifier = qualifier or "default"
            else:
                mention_type = "username"
            
            mentions.append(Mention(
                raw=match.group(0),
                type=mention_type,
                identifier=identifier,
            ))
        
        return mentions
    
    def replace_mentions(self, text: str, resolver: Optional[MentionResolver] = None) -> str:
        """
        Replace mention placeholders with resolved values.
        
        Args:
            text: Text containing mentions
            resolver: Optional resolver to use for resolution
        
        Returns:
            Text with mentions replaced
        """
        mentions = self.parse(text)
        result = text
        
        for mention in mentions:
            if resolver:
                resolved = resolver.resolve(mention)
                if resolved:
                    replacement = f"@{resolved.resolved_name or resolved.resolved_id}"
                else:
                    replacement = mention.raw
            else:
                replacement = mention.raw
            
            result = result.replace(mention.raw, replacement)
        
        return result
    
    def extract_user_ids(self, text: str, resolver: MentionResolver) -> list[str]:
        """Extract all user IDs that should be mentioned."""
        mentions = self.parse(text)
        user_ids = []
        
        for mention in mentions:
            resolved = resolver.resolve(mention)
            if resolved and resolved.resolved_id:
                user_ids.append(resolved.resolved_id)
        
        return list(set(user_ids))  # Deduplicate


class MentionResolver:
    """
    Resolve mentions to actual user IDs.
    
    Uses preferences manager to look up users.
    """
    
    def __init__(self, preferences: Optional[PreferenceManager] = None):
        self.preferences = preferences
        self.logger = logging.getLogger("paradise.notifications.mentions")
        
        # Role mappings
        self._role_members: dict[str, list[str]] = {
            "admin": ["admin"],
            "ops": ["admin", "operator"],
            "dev": ["developer"],
        }
    
    def resolve(self, mention: Mention) -> Optional[Mention]:
        """Resolve a mention to a user ID."""
        if mention.type == "username":
            return self._resolve_username(mention)
        elif mention.type == "role":
            return self._resolve_role(mention)
        elif mention.type == "channel":
            return self._resolve_channel(mention)
        elif mention.type == "all":
            return self._resolve_all(mention)
        
        return None
    
    def _resolve_username(self, mention: Mention) -> Optional[Mention]:
        """Resolve a username mention."""
        if not self.preferences:
            return None
        
        # Try exact match on user_id
        user = self.preferences.get_user_preferences(mention.identifier)
        if user and user.user_id == mention.identifier:
            mention.resolved_id = user.user_id
            mention.resolved_name = user.username or user.user_id
            return mention
        
        # Try to find by username
        for user in self.preferences.list_users():
            if user.username == mention.identifier:
                mention.resolved_id = user.user_id
                mention.resolved_name = user.username
                return mention
        
        # Try telegram_id
        for user in self.preferences.list_users():
            if user.telegram_id == mention.identifier:
                mention.resolved_id = user.user_id
                mention.resolved_name = user.username or user.user_id
                return mention
        
        return None
    
    def _resolve_role(self, mention: Mention) -> Optional[Mention]:
        """Resolve a role mention to primary user."""
        members = self._role_members.get(mention.identifier, [])
        if members:
            # Return first member as primary
            mention.resolved_id = members[0]
            mention.resolved_name = f"{mention.identifier} ({members[0]})"
        return mention
    
    def _resolve_channel(self, mention: Mention) -> Optional[Mention]:
        """Resolve a channel mention."""
        # Channels don't resolve to specific users
        mention.resolved_id = mention.identifier
        mention.resolved_name = f"#{mention.identifier}"
        return mention
    
    def _resolve_all(self, mention: Mention) -> Optional[Mention]:
        """Resolve @all mention."""
        if not self.preferences:
            return None
        
        # Get all active users
        users = self.preferences.list_users()
        if users:
            mention.resolved_id = users[0].user_id
            mention.resolved_name = f"all ({len(users)} users)"
        
        return mention
    
    def get_role_members(self, role: str) -> list[str]:
        """Get all members of a role."""
        return self._role_members.get(role, [])
    
    def add_role_member(self, role: str, user_id: str) -> None:
        """Add a member to a role."""
        if role not in self._role_members:
            self._role_members[role] = []
        if user_id not in self._role_members[role]:
            self._role_members[role].append(user_id)
    
    def resolve_all_mentions(self, text: str) -> tuple[str, list[str]]:
        """
        Resolve all mentions in text.
        
        Returns:
            Tuple of (text_with_resolved_mentions, list_of_user_ids)
        """
        parser = MentionParser()
        mentions = parser.parse(text)
        
        user_ids = []
        result = text
        
        for mention in mentions:
            resolved = self.resolve(mention)
            if resolved:
                if resolved.resolved_id:
                    user_ids.append(resolved.resolved_id)
                
                # Replace in text
                replacement = f"@{resolved.resolved_name or resolved.resolved_id}"
                result = result.replace(mention.raw, replacement)
        
        return result, list(set(user_ids))
    
    def get_urgent_mentions(self, building: Optional[str] = None) -> list[str]:
        """
        Get user IDs to mention for urgent alerts.
        
        Combines building defaults with user preferences.
        """
        user_ids = []
        
        # Get from building preferences
        if building and self.preferences:
            building_prefs = self.preferences.get_building_preferences(building)
            user_ids.extend(building_prefs.default_mentions)
        
        # Get from user preferences
        if self.preferences:
            from .center import AlertSeverity
            users = self.preferences.get_users_for_notification(
                AlertSeverity.URGENT, building
            )
            for user in users:
                if user.mention_on_urgent:
                    user_ids.append(user.user_id)
        
        # Add admin role
        user_ids.extend(self._role_members.get("admin", []))
        
        return list(set(user_ids))  # Deduplicate
