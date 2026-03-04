-- Paradise City Production Database Schema
-- Real data sources for dashboard

-- Tickets table (Factory)
CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'active', 'completed', 'failed')),
    building TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    metadata TEXT  -- JSON
);

-- Directives table (Control Tower)
CREATE TABLE IF NOT EXISTS directives (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL CHECK (status IN ('issued', 'accepted', 'in_progress', 'completed')),
    target_building TEXT,
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- Research queries table (Library)
CREATE TABLE IF NOT EXISTS research_queries (
    id TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    status TEXT NOT NULL,
    result_summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- Museum maps table
CREATE TABLE IF NOT EXISTS museum_maps (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    diagram_count INTEGER DEFAULT 0
);

-- Residents table (Immigration)
CREATE TABLE IF NOT EXISTS residents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    building TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'idle', 'error')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_activity TIMESTAMP
);

-- Notifications table
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'sent', 'failed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMP
);

-- Building health log
CREATE TABLE IF NOT EXISTS building_health (
    building TEXT PRIMARY KEY,
    health_score INTEGER CHECK (health_score BETWEEN 0 AND 100),
    status TEXT NOT NULL CHECK (status IN ('online', 'degraded', 'offline')),
    last_check TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    error_count INTEGER DEFAULT 0
);

-- ============================================================================
-- NEW: Security Building Schema
-- ============================================================================

-- Security events (auth attempts, failures, etc)
CREATE TABLE IF NOT EXISTS security_events (
    id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL CHECK (event_type IN ('auth_attempt', 'auth_failure', 'auth_success', 'privilege_escalation', 'anomaly_detected')),
    agent_id TEXT,
    building TEXT,
    ip_address TEXT,
    details TEXT,  -- JSON
    severity TEXT CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Auth attempts log
CREATE TABLE IF NOT EXISTS auth_attempts (
    id TEXT PRIMARY KEY,
    agent_id TEXT,
    building TEXT NOT NULL,
    action TEXT NOT NULL,  -- what was attempted
    status TEXT NOT NULL CHECK (status IN ('success', 'failure', 'blocked')),
    reason TEXT,  -- failure reason if applicable
    metadata TEXT,  -- JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Blocked/Blacklisted items
CREATE TABLE IF NOT EXISTS security_blocks (
    id TEXT PRIMARY KEY,
    block_type TEXT NOT NULL CHECK (block_type IN ('agent', 'ip', 'building')),
    block_target TEXT NOT NULL,  -- the actual ID/IP blocked
    reason TEXT,
    blocked_by TEXT,  -- agent/admin who issued block
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- NEW: Analytics Building Schema
-- ============================================================================

-- Time-series metrics storage
CREATE TABLE IF NOT EXISTS analytics_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    labels TEXT,  -- JSON for tags like building, type, etc
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Query performance log
CREATE TABLE IF NOT EXISTS query_performance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query_type TEXT NOT NULL,  -- 'db', 'api', 'search', etc
    source_building TEXT,
    duration_ms INTEGER NOT NULL,
    result_count INTEGER,
    cache_hit BOOLEAN DEFAULT 0,
    error BOOLEAN DEFAULT 0,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Usage statistics per building
CREATE TABLE IF NOT EXISTS building_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    building TEXT NOT NULL,
    date TEXT NOT NULL,  -- YYYY-MM-DD
    requests_count INTEGER DEFAULT 0,
    avg_response_ms INTEGER,
    errors_count INTEGER DEFAULT 0,
    UNIQUE(building, date)
);

-- Daily snapshots for trends
CREATE TABLE IF NOT EXISTS daily_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL UNIQUE,  -- YYYY-MM-DD
    total_tickets INTEGER,
    total_directives INTEGER,
    total_queries INTEGER,
    total_notifications INTEGER,
    avg_health_score REAL,
    snapshot_data TEXT  -- JSON with full daily data
);

-- ============================================================================
-- NEW: Cross-Project Coordination Schema
-- ============================================================================

-- External project monitoring
CREATE TABLE IF NOT EXISTS external_projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    repo_url TEXT,
    last_check TIMESTAMP,
    open_prs INTEGER DEFAULT 0,
    open_issues INTEGER DEFAULT 0,
    blocked_count INTEGER DEFAULT 0,
    health_status TEXT CHECK (health_status IN ('healthy', 'warning', 'critical')),
    metadata TEXT  -- JSON
);

-- Cross-project dependencies
CREATE TABLE IF NOT EXISTS project_dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_project TEXT NOT NULL,
    target_project TEXT NOT NULL,
    dependency_type TEXT CHECK (dependency_type IN ('code', 'data', 'api', 'blocking')),
    status TEXT CHECK (status IN ('active', 'resolved', 'blocked')),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP
);

-- Project alerts/notifications
CREATE TABLE IF NOT EXISTS project_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,  -- 'pr_stale', 'issue_critical', 'dependency_blocked', etc
    severity TEXT CHECK (severity IN ('info', 'warning', 'critical')),
    message TEXT NOT NULL,
    acknowledged BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- NEW: Enhanced tracking tables
-- ============================================================================

-- Library API call tracking (enhanced)
CREATE TABLE IF NOT EXISTS library_api_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backend TEXT NOT NULL,  -- 'brave', 'perplexity', 'firecrawl'
    query_hash TEXT,  -- for deduplication
    query_preview TEXT,  -- first 100 chars
    duration_ms INTEGER,
    cache_hit BOOLEAN DEFAULT 0,
    result_count INTEGER,
    error BOOLEAN DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Postal delivery tracking (enhanced)
CREATE TABLE IF NOT EXISTS postal_deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    handoff_id TEXT NOT NULL,
    source_building TEXT NOT NULL,
    dest_building TEXT NOT NULL,
    status TEXT CHECK (status IN ('queued', 'in_transit', 'delivered', 'failed')),
    priority TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    delivered_at TIMESTAMP,
    error_message TEXT
);

-- Immigration spawn history (enhanced)
CREATE TABLE IF NOT EXISTS spawn_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id TEXT NOT NULL,
    building TEXT NOT NULL,
    ticket_id TEXT,
    model TEXT,
    priority TEXT,
    spawn_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completion_time TIMESTAMP,
    status TEXT CHECK (status IN ('active', 'completed', 'failed', 'terminated')),
    result_summary TEXT
);

-- Factory ticket queue tracking
CREATE TABLE IF NOT EXISTS ticket_queue (
    id TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL,
    status TEXT CHECK (status IN ('queued', 'processing', 'completed', 'failed')),
    priority TEXT,
    building TEXT,
    queue_depth INTEGER,  -- snapshot of queue size when added
    queued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- Museum diagram files tracking (auto-scanned)
CREATE TABLE IF NOT EXISTS museum_diagrams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    filepath TEXT NOT NULL,
    diagram_type TEXT,  -- 'mermaid', 'svg', 'png', etc
    file_size_bytes INTEGER,
    last_modified TIMESTAMP,
    building_source TEXT,  -- which cartographer generated it
    scan_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Indexes for performance
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_building ON tickets(building);
CREATE INDEX IF NOT EXISTS idx_directives_status ON directives(status);
CREATE INDEX IF NOT EXISTS idx_residents_building ON residents(building);

-- New indexes
CREATE INDEX IF NOT EXISTS idx_security_events_type ON security_events(event_type);
CREATE INDEX IF NOT EXISTS idx_security_events_created ON security_events(created_at);
CREATE INDEX IF NOT EXISTS idx_security_events_agent ON security_events(agent_id);
CREATE INDEX IF NOT EXISTS idx_auth_attempts_status ON auth_attempts(status);
CREATE INDEX IF NOT EXISTS idx_auth_attempts_building ON auth_attempts(building);
CREATE INDEX IF NOT EXISTS idx_analytics_metrics_name ON analytics_metrics(metric_name);
CREATE INDEX IF NOT EXISTS idx_analytics_metrics_time ON analytics_metrics(timestamp);
CREATE INDEX IF NOT EXISTS idx_query_performance_type ON query_performance(query_type);
CREATE INDEX IF NOT EXISTS idx_query_performance_time ON query_performance(timestamp);
CREATE INDEX IF NOT EXISTS idx_library_api_calls_backend ON library_api_calls(backend);
CREATE INDEX IF NOT EXISTS idx_library_api_calls_time ON library_api_calls(created_at);
CREATE INDEX IF NOT EXISTS idx_postal_deliveries_status ON postal_deliveries(status);
CREATE INDEX IF NOT EXISTS idx_postal_deliveries_time ON postal_deliveries(created_at);
CREATE INDEX IF NOT EXISTS idx_spawn_history_building ON spawn_history(building);
CREATE INDEX IF NOT EXISTS idx_spawn_history_time ON spawn_history(spawn_time);
CREATE INDEX IF NOT EXISTS idx_museum_diagrams_type ON museum_diagrams(diagram_type);
CREATE INDEX IF NOT EXISTS idx_external_projects_health ON external_projects(health_status);
CREATE INDEX IF NOT EXISTS idx_project_alerts_project ON project_alerts(project_id);
