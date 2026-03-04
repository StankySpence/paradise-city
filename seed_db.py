#!/usr/bin/env python3
"""
Initialize Paradise City database with sample data for testing.
Run once to populate the database with real records.
"""

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from building_status import get_db, init_db


def seed_database():
    """Add sample data to make dashboard functional."""
    init_db()
    conn = get_db()
    cursor = conn.cursor()
    
    # Sample tickets (Factory)
    cursor.execute("""
        INSERT OR IGNORE INTO tickets (id, title, status, building, created_at, updated_at)
        VALUES 
            ('TICK-001', 'Process PR #28', 'completed', 'factory', datetime('now', '-2 hours'), datetime('now')),
            ('TICK-002', 'Process PR #42', 'completed', 'factory', datetime('now', '-3 hours'), datetime('now')),
            ('TICK-003', 'Process PR #5', 'completed', 'factory', datetime('now', '-1 hour'), datetime('now')),
            ('TICK-004', 'Process PR #3', 'completed', 'factory', datetime('now', '-30 minutes'), datetime('now')),
            ('TICK-005', 'Deploy to production', 'active', 'factory', datetime('now'), datetime('now'))
    """)
    
    # Sample directives (Control Tower)
    cursor.execute("""
        INSERT OR IGNORE INTO directives (id, title, status, target_building, issued_at)
        VALUES 
            ('DIR-001', 'Fix dashboard demo data', 'completed', 'factory', datetime('now', '-1 day')),
            ('DIR-002', 'Deploy Sprint 1', 'in_progress', 'all', datetime('now')),
            ('DIR-003', 'Start Sprint 2', 'issued', 'all', datetime('now'))
    """)
    
    # Sample research queries (Library)
    cursor.execute("""
        INSERT OR IGNORE INTO research_queries (id, query, status, created_at)
        VALUES 
            ('RES-001', 'Database schema design', 'completed', datetime('now', '-2 hours')),
            ('RES-002', 'Flask dashboard patterns', 'completed', datetime('now', '-1 hour')),
            ('RES-003', 'SQLite performance tuning', 'active', datetime('now'))
    """)
    
    # Sample museum maps
    cursor.execute("""
        INSERT OR IGNORE INTO museum_maps (id, name, type, diagram_count, last_updated)
        VALUES 
            ('MAP-001', 'Project Architecture', 'architecture', 3, datetime('now', '-2 days')),
            ('MAP-002', 'Data Flow', 'flowchart', 2, datetime('now', '-1 day')),
            ('MAP-003', 'API Endpoints', 'swagger', 1, datetime('now'))
    """)
    
    # Sample residents (Immigration)
    cursor.execute("""
        INSERT OR IGNORE INTO residents (id, name, building, status, created_at, last_activity)
        VALUES 
            ('RES-001', 'Agent-1', 'factory', 'active', datetime('now', '-1 day'), datetime('now')),
            ('RES-002', 'Agent-2', 'straincellar', 'active', datetime('now', '-1 day'), datetime('now')),
            ('RES-003', 'Agent-3', 'paradise-city', 'active', datetime('now', '-1 day'), datetime('now')),
            ('RES-004', 'Agent-4', 'vitruvian', 'active', datetime('now', '-1 day'), datetime('now'))
    """)
    
    # Sample notifications
    cursor.execute("""
        INSERT OR IGNORE INTO notifications (id, type, message, status, created_at)
        VALUES 
            ('NOTIF-001', 'success', 'PR #28 merged', 'sent', datetime('now', '-2 hours')),
            ('NOTIF-002', 'success', 'PR #42 merged', 'sent', datetime('now', '-1 hour')),
            ('NOTIF-003', 'info', 'Dashboard update required', 'pending', datetime('now'))
    """)
    
    conn.commit()
    conn.close()
    print("✅ Database seeded with sample data")


if __name__ == "__main__":
    seed_database()
