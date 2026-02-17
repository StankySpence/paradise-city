/**
 * Paradise City Mayor Dashboard - Frontend
 * Real-time city management with WebSocket updates
 */

// ============================================
// STATE
// ============================================

let socket = null;
let buildings = {};
let directives = [];
let events = [];
let cityState = {};
let swarmControl = {};
let overrides = {};
let healthChart = null;
let currentBuildingId = null;
let eventsPaused = false;

// Building type icons
const buildingIcons = {
    'government': '🏛️',
    'power': '⚡',
    'water': '💧',
    'healthcare': '🏥',
    'security': '🚔',
    'emergency': '🚒',
    'residential': '🏘️',
    'industrial': '🏭',
    'commercial': '🏢',
    'entertainment': '🏟️'
};

const buildingColors = {
    'government': '#00d4ff',
    'power': '#ffcc00',
    'water': '#4488ff',
    'healthcare': '#ff3366',
    'security': '#00ff88',
    'emergency': '#ff6b35',
    'residential': '#a855f7',
    'industrial': '#f97316',
    'commercial': '#22d3ee',
    'entertainment': '#ec4899'
};

// ============================================
// INITIALIZATION
// ============================================

document.addEventListener('DOMContentLoaded', () => {
    initSocket();
    initChart();
    startClock();
    initBuildingSelect();
});

function initSocket() {
    socket = io();
    
    socket.on('connect', () => {
        console.log('Connected to Paradise City server');
        updateConnectionStatus(true);
    });
    
    socket.on('disconnect', () => {
        console.log('Disconnected from server');
        updateConnectionStatus(false);
    });
    
    socket.on('init_data', (data) => {
        console.log('Received initial data');
        buildings = data.buildings;
        directives = data.directives;
        events = data.events;
        cityState = data.city_state;
        swarmControl = data.swarm;
        overrides = data.overrides;
        
        updateAllViews();
    });
    
    socket.on('buildings_update', (data) => {
        buildings = data;
        renderBuildings();
        updateHealthChart();
    });
    
    socket.on('city_state_update', (data) => {
        cityState = data;
        updateCityStats();
    });
    
    socket.on('directives_update', (data) => {
        directives = data;
        renderDirectives();
    });
    
    socket.on('new_event', (event) => {
        if (!eventsPaused) {
            events.unshift(event);
            if (events.length > 100) events.pop();
            renderEvents();
        }
    });
    
    socket.on('swarm_update', (data) => {
        swarmControl = data;
        updateSwarmUI();
    });
    
    socket.on('overrides_update', (data) => {
        overrides = data;
        updateOverridesUI();
    });
}

function initChart() {
    const ctx = document.getElementById('healthChart').getContext('2d');
    
    Chart.defaults.color = '#8b92a8';
    Chart.defaults.borderColor = '#2a3040';
    
    healthChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: [],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '70%',
            plugins: {
                legend: {
                    display: false
                }
            }
        }
    });
}

function initBuildingSelect() {
    const select = document.getElementById('dirTarget');
    select.innerHTML = '<option value="">-- All Buildings --</option>';
    
    Object.values(buildings).forEach(building => {
        const option = document.createElement('option');
        option.value = building.id;
        option.textContent = building.name;
        select.appendChild(option);
    });
}

// ============================================
// RENDER FUNCTIONS
// ============================================

function updateAllViews() {
    renderBuildings();
    renderDirectives();
    renderEvents();
    updateCityStats();
    updateHealthChart();
    updateHealthSummary();
    updateSwarmUI();
    updateOverridesUI();
}

function renderBuildings() {
    const container = document.getElementById('buildingsMap');
    container.innerHTML = '';
    
    Object.values(buildings).forEach(building => {
        const card = createBuildingCard(building);
        container.appendChild(card);
    });
}

function createBuildingCard(building) {
    const card = document.createElement('div');
    card.className = `building-card ${building.status}`;
    card.onclick = () => openBuildingModal(building.id);
    
    const icon = buildingIcons[building.type] || '🏢';
    const healthPercent = Math.round(building.health);
    const healthClass = healthPercent > 70 ? '' : healthPercent > 40 ? 'warning' : 'critical';
    
    let alertsHtml = '';
    if (building.alerts && building.alerts.length > 0) {
        alertsHtml = '<div class="building-alerts">' + 
            building.alerts.map(alert => `<span class="alert-badge">${alert.replace(/_/g, ' ')}</span>`).join('') +
            '</div>';
    }
    
    card.innerHTML = `
        <div class="building-header">
            <div class="building-icon">${icon}</div>
            <span class="building-name">${building.name}</span>
        </div>
        <span class="building-status ${building.status}">${building.status}</span>
        <div class="building-health">
            <div class="health-bar">
                <div class="health-fill ${healthClass}" style="width: ${healthPercent}%"></div>
            </div>
            <div class="health-text">${healthPercent}% health</div>
        </div>
        ${alertsHtml}
    `;
    
    return card;
}

function renderDirectives() {
    const container = document.getElementById('directivesList');
    container.innerHTML = '';
    
    directives.forEach(directive => {
        const card = document.createElement('div');
        card.className = `directive-card ${directive.status}`;
        
        const time = new Date(directive.issued_at).toLocaleTimeString();
        
        card.innerHTML = `
            <div class="directive-header">
                <span class="directive-id">${directive.id}</span>
                <span class="directive-priority ${directive.priority}">${directive.priority}</span>
            </div>
            <div class="directive-title">${directive.title}</div>
            <div class="directive-meta">
                <span>Type: ${directive.type}</span>
                <span>Target: ${directive.target || 'All'}</span>
                <span>${time}</span>
            </div>
            ${directive.status === 'active' ? `
                <div class="directive-actions">
                    <button class="btn-small" onclick="cancelDirective('${directive.id}', event)">Cancel</button>
                </div>
            ` : ''}
        `;
        
        container.appendChild(card);
    });
}

function renderEvents() {
    const container = document.getElementById('eventsLog');
    container.innerHTML = '';
    
    events.slice(0, 50).forEach(event => {
        const item = document.createElement('div');
        item.className = `event-item ${event.level}`;
        
        const icons = {
            'critical': '🔴',
            'warning': '🟡',
            'success': '🟢',
            'info': '🔵'
        };
        
        const time = new Date(event.timestamp).toLocaleTimeString();
        
        item.innerHTML = `
            <span class="event-icon">${icons[event.level] || '⚪'}</span>
            <div class="event-content">
                <div class="event-message">${event.message}</div>
                <div class="event-meta">${time} | ${event.source}</div>
            </div>
        `;
        
        container.appendChild(item);
    });
}

function updateCityStats() {
    document.getElementById('population').textContent = cityState.population?.toLocaleString() || '---';
    document.getElementById('happiness').textContent = (cityState.happiness || 0) + '%';
    document.getElementById('budget').textContent = '$' + Math.round((cityState.budget || 0) / 1000000) + 'M';
    
    const statusEl = document.getElementById('cityStatus');
    const statusText = statusEl.querySelector('.status-text');
    const indicator = statusEl.querySelector('.status-indicator');
    
    if (cityState.status === 'operational') {
        statusText.textContent = 'SYSTEM OPERATIONAL';
        indicator.className = 'status-indicator operational';
    } else if (cityState.status === 'warning') {
        statusText.textContent = 'SYSTEM WARNING';
        indicator.className = 'status-indicator warning';
    } else {
        statusText.textContent = 'SYSTEM CRITICAL';
        indicator.className = 'status-indicator critical';
    }
}

function updateHealthChart() {
    if (!healthChart) return;
    
    const buildingList = Object.values(buildings);
    const labels = buildingList.map(b => b.name);
    const data = buildingList.map(b => b.health);
    const colors = buildingList.map(b => buildingColors[b.type] || '#8b92a8');
    
    healthChart.data.labels = labels;
    healthChart.data.datasets[0].data = data;
    healthChart.data.datasets[0].backgroundColor = colors;
    healthChart.update();
}

function updateHealthSummary() {
    const container = document.getElementById('healthSummary');
    if (!container) return;
    
    const buildingList = Object.values(buildings);
    const avgHealth = buildingList.reduce((sum, b) => sum + b.health, 0) / buildingList.length;
    const criticalCount = buildingList.filter(b => b.health < 50).length;
    const offlineCount = buildingList.filter(b => b.status === 'offline').length;
    
    container.innerHTML = `
        <div class="health-stat">
            <div class="health-stat-value">${Math.round(avgHealth)}%</div>
            <div class="health-stat-label">Avg Health</div>
        </div>
        <div class="health-stat">
            <div class="health-stat-value" style="color: ${criticalCount > 0 ? '#ff3366' : '#00ff88'}">${criticalCount}</div>
            <div class="health-stat-label">Critical</div>
        </div>
        <div class="health-stat">
            <div class="health-stat-value" style="color: ${offlineCount > 0 ? '#ff3366' : '#00ff88'}">${offlineCount}</div>
            <div class="health-stat-label">Offline</div>
        </div>
        <div class="health-stat">
            <div class="health-stat-value" style="color: #00d4ff">${buildingList.length}</div>
            <div class="health-stat-label">Total</div>
        </div>
    `;
}

function updateSwarmUI() {
    document.getElementById('droneCount').textContent = `${swarmControl.drones_active}/${swarmControl.drones_total}`;
    document.getElementById('botCount').textContent = `${swarmControl.bots_active}/${swarmControl.bots_total}`;
    document.getElementById('autoSpawn').checked = swarmControl.auto_spawn;
    document.getElementById('maintMode').checked = swarmControl.maintenance_mode;
    document.getElementById('patrolIntensity').value = swarmControl.patrol_intensity;
}

function updateOverridesUI() {
    const cards = {
        'emergency_lockdown': document.getElementById('override-lockdown'),
        'power_rationing': document.getElementById('override-power'),
        'water_rationing': document.getElementById('override-water'),
        'traffic_manual': document.getElementById('override-traffic')
    };
    
    Object.entries(cards).forEach(([key, card]) => {
        if (card) {
            const isActive = overrides[key];
            card.classList.toggle('active', isActive);
            const statusEl = card.querySelector('.override-status');
            statusEl.textContent = isActive ? 'ACTIVE' : 'INACTIVE';
            statusEl.style.color = isActive ? '#ff3366' : '#5a6275';
            
            const checkbox = card.querySelector('input[type="checkbox"]');
            if (checkbox) checkbox.checked = isActive;
        }
    });
}

function updateConnectionStatus(connected) {
    const el = document.getElementById('connectionStatus');
    if (connected) {
        el.textContent = '● Connected';
        el.classList.remove('disconnected');
    } else {
        el.textContent = '● Disconnected';
        el.classList.add('disconnected');
    }
}

// ============================================
// ACTIONS
// ============================================

function refreshBuildings() {
    fetch('/api/buildings')
        .then(r => r.json())
        .then(data => {
            buildings = data;
            renderBuildings();
        });
}

function toggleViewMode() {
    const mapView = document.getElementById('buildingsMap');
    const listView = document.getElementById('buildingsList');
    
    if (mapView.style.display === 'none') {
        mapView.style.display = 'grid';
        listView.style.display = 'none';
    } else {
        mapView.style.display = 'none';
        listView.style.display = 'block';
        // Render list view
        listView.innerHTML = '<p>List view coming soon...</p>';
    }
}

function openDirectiveModal() {
    document.getElementById('dirTitle').focus();
}

function submitDirective(event) {
    event.preventDefault();
    
    const data = {
        title: document.getElementById('dirTitle').value,
        type: document.getElementById('dirType').value,
        priority: document.getElementById('dirPriority').value,
        target: document.getElementById('dirTarget').value,
        description: document.getElementById('dirDescription').value
    };
    
    fetch('/api/directives', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    })
    .then(r => r.json())
    .then(() => {
        document.getElementById('directiveForm').reset();
    });
}

function cancelDirective(id, event) {
    event.stopPropagation();
    
    fetch(`/api/directives/${id}/cancel`, {
        method: 'POST'
    });
}

function clearEvents() {
    events = [];
    renderEvents();
}

function pauseEvents() {
    eventsPaused = !eventsPaused;
}

function updateSwarmControl(key, value) {
    fetch('/api/swarm/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [key]: value })
    });
}

function spawnDrones() {
    updateSwarmControl('drones_active', Math.min(swarmControl.drones_total, swarmControl.drones_active + 5));
    addLocalEvent('Deploying 5 additional drones', 'info', 'swarm_control');
}

function recallSwarm() {
    updateSwarmControl('drones_active', 0);
    updateSwarmControl('bots_active', 0);
    addLocalEvent('All units recalled to base', 'warning', 'swarm_control');
}

function emergencySwarm() {
    updateSwarmControl('drones_active', swarmControl.drones_total);
    updateSwarmControl('bots_active', swarmControl.bots_total);
    updateSwarmControl('patrol_intensity', 'maximum');
    addLocalEvent('EMERGENCY: All units deployed at maximum intensity', 'critical', 'swarm_control');
}

function toggleOverride(key, value) {
    fetch('/api/overrides', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [key]: value })
    });
}

// ============================================
// BUILDING MODAL
// ============================================

function openBuildingModal(buildingId) {
    currentBuildingId = buildingId;
    const building = buildings[buildingId];
    if (!building) return;
    
    document.getElementById('modalBuildingName').textContent = building.name;
    
    const icon = buildingIcons[building.type] || '🏢';
    
    document.getElementById('modalBuildingBody').innerHTML = `
        <div class="building-detail-header">
            <div style="font-size: 48px; margin-bottom: 16px;">${icon}</div>
            <div class="building-status ${building.status}" style="font-size: 14px; padding: 6px 16px;">
                ${building.status.toUpperCase()}
            </div>
        </div>
        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; margin-top: 20px;">
            <div class="detail-item">
                <span style="color: #8b92a8; font-size: 11px;">HEALTH</span>
                <div style="font-family: 'Share Tech Mono'; font-size: 24px; color: ${getHealthColor(building.health)}">
                    ${Math.round(building.health)}%
                </div>
            </div>
            <div class="detail-item">
                <span style="color: #8b92a8; font-size: 11px;">OCCUPANCY</span>
                <div style="font-family: 'Share Tech Mono'; font-size: 24px;">${building.occupancy}%</div>
            </div>
            <div class="detail-item">
                <span style="color: #8b92a8; font-size: 11px;">POWER USAGE</span>
                <div style="font-family: 'Share Tech Mono'; font-size: 24px;">${building.power_usage} kW</div>
            </div>
            <div class="detail-item">
                <span style="color: #8b92a8; font-size: 11px;">WATER USAGE</span>
                <div style="font-family: 'Share Tech Mono'; font-size: 24px;">${building.water_usage} L</div>
            </div>
        </div>
        ${building.alerts && building.alerts.length > 0 ? `
            <div style="margin-top: 20px; padding: 12px; background: rgba(255, 51, 102, 0.1); border-radius: 8px; border: 1px solid rgba(255, 51, 102, 0.3);">
                <span style="color: #ff3366; font-size: 11px; text-transform: uppercase;">Active Alerts</span>
                <div style="margin-top: 8px;">
                    ${building.alerts.map(a => `<span style="color: #ff3366; font-size: 12px;">⚠️ ${a.replace(/_/g, ' ')}</span>`).join('<br>')}
                </div>
            </div>
        ` : ''}
    `;
    
    document.getElementById('buildingModal').classList.add('active');
}

function closeBuildingModal() {
    document.getElementById('buildingModal').classList.remove('active');
    currentBuildingId = null;
}

function repairCurrentBuilding() {
    if (currentBuildingId) {
        fetch(`/api/buildings/${currentBuildingId}/repair`, {
            method: 'POST'
        });
        closeBuildingModal();
    }
}

function toggleCurrentBuilding() {
    if (currentBuildingId) {
        fetch(`/api/buildings/${currentBuildingId}/toggle`, {
            method: 'POST'
        });
        closeBuildingModal();
    }
}

function getHealthColor(health) {
    if (health > 70) return '#00ff88';
    if (health > 40) return '#ffcc00';
    return '#ff3366';
}

// ============================================
// UTILITIES
// ============================================

function startClock() {
    const update = () => {
        const now = new Date();
        document.getElementById('clock').textContent = now.toLocaleTimeString('en-US', { 
            hour12: false,
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
        document.getElementById('lastUpdate').textContent = 'Last update: ' + now.toLocaleTimeString();
    };
    update();
    setInterval(update, 1000);
}

function addLocalEvent(message, level, source) {
    const event = {
        id: `EVT-${Date.now()}`,
        timestamp: new Date().toISOString(),
        message,
        level,
        source,
        building_id: null
    };
    events.unshift(event);
    if (events.length > 100) events.pop();
    renderEvents();
}

// Close modal on outside click
document.addEventListener('click', (e) => {
    const modal = document.getElementById('buildingModal');
    if (e.target === modal) {
        closeBuildingModal();
    }
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeBuildingModal();
    }
});

// ============================================
// SCREENSAVER - AGENT ACTIVITY DISPLAY
// ============================================

let idleTimer = null;
let isScreensaverActive = false;
const IDLE_TIMEOUT = 30000; // 30 seconds of inactivity
let activeAgents = [];
let completedTasks = 0;

// Agent colors for visual variety
const agentColors = ['#00d4ff', '#00ff88', '#ffcc00', '#ff3366', '#a855f7', '#22d3ee', '#f97316'];

function initScreensaver() {
    // Reset idle timer on any activity
    const resetIdle = () => {
        if (isScreensaverActive) {
            hideScreensaver();
        }
        clearTimeout(idleTimer);
        idleTimer = setTimeout(showScreensaver, IDLE_TIMEOUT);
    };
    
    // Track all user activity
    document.addEventListener('mousemove', resetIdle);
    document.addEventListener('mousedown', resetIdle);
    document.addEventListener('keydown', resetIdle);
    document.addEventListener('touchstart', resetIdle);
    document.addEventListener('scroll', resetIdle);
    
    // Click on screensaver to exit
    document.getElementById('screensaver').addEventListener('click', hideScreensaver);
    
    // Start idle timer
    idleTimer = setTimeout(showScreensaver, IDLE_TIMEOUT);
    
    // Update screensaver clock
    setInterval(updateScreensaverClock, 1000);
    
    // Fetch agents periodically
    setInterval(fetchActiveAgents, 5000);
    fetchActiveAgents();
}

function showScreensaver() {
    if (isScreensaverActive) return;
    
    isScreensaverActive = true;
    document.getElementById('screensaver').classList.add('active');
    
    // Update stats immediately
    updateScreensaverStats();
    renderActiveAgents();
    
    console.log('Screensaver activated - showing agent activity');
}

function hideScreensaver() {
    if (!isScreensaverActive) return;
    
    isScreensaverActive = false;
    document.getElementById('screensaver').classList.remove('active');
    
    // Reset idle timer
    clearTimeout(idleTimer);
    idleTimer = setTimeout(showScreensaver, IDLE_TIMEOUT);
    
    console.log('Screensaver deactivated');
}

function updateScreensaverClock() {
    const now = new Date();
    const timeStr = now.toLocaleTimeString('en-US', { 
        hour12: false,
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
    const clockEl = document.getElementById('screensaverClock');
    if (clockEl) {
        clockEl.textContent = timeStr;
    }
}

async function fetchActiveAgents() {
    try {
        // In real implementation, this would fetch from the server
        // For now, simulate with socket events or mock data
        const response = await fetch('/api/agents/active');
        if (response.ok) {
            const data = await response.json();
            activeAgents = data.agents || [];
            completedTasks = data.completed_tasks || completedTasks;
            
            if (isScreensaverActive) {
                renderActiveAgents();
                updateScreensaverStats();
            }
        }
    } catch (error) {
        // Fallback to mock data for demo
        simulateAgentData();
    }
}

function simulateAgentData() {
    // Mock agents for demonstration - in production, this comes from the server
    const mockAgents = [
        { id: 'agent-1', name: 'Straincellar Enricher', status: 'working', task: 'Processing strain 1,174 of 2,388', progress: 49, runtime: '2h 15m' },
        { id: 'agent-2', name: 'Abledumb Synth', status: 'working', task: 'Building audio synthesis engine', progress: 65, runtime: '45m' },
        { id: 'agent-3', name: 'Math Research', status: 'idle', task: 'Waiting for next arXiv scan', progress: 0, runtime: '5m' },
        { id: 'agent-4', name: 'Test Runner', status: 'completed', task: 'Paradise City tests complete', progress: 100, runtime: '3m' },
        { id: 'agent-5', name: 'Backend Builder', status: 'completed', task: 'Vitruvian API schemas done', progress: 100, runtime: '8m' }
    ];
    
    activeAgents = mockAgents;
    
    if (isScreensaverActive) {
        renderActiveAgents();
        updateScreensaverStats();
    }
}

function renderActiveAgents() {
    const grid = document.getElementById('agentsGrid');
    if (!grid) return;
    
    if (activeAgents.length === 0) {
        grid.innerHTML = `
            <div class="no-agents" style="text-align: center; padding: 40px; color: var(--text-muted);">
                <div style="font-size: 48px; margin-bottom: 16px;">😴</div>
                <div>No active agents</div>
                <div style="font-size: 13px; margin-top: 8px;">System is idle</div>
            </div>
        `;
        return;
    }
    
    grid.innerHTML = activeAgents.map((agent, index) => {
        const color = agentColors[index % agentColors.length];
        const statusClass = agent.status;
        const statusIcon = agent.status === 'working' ? '⚡' : agent.status === 'completed' ? '✓' : '⏸️';
        
        return `
            <div class="agent-card" style="--agent-color: ${color}">
                <div class="agent-header">
                    <div class="agent-name">${agent.name}</div>
                    <div class="agent-status ${statusClass}">
                        <span>${statusIcon}</span>
                        <span>${agent.status}</span>
                    </div>
                </div>
                <div class="agent-task">${agent.task}</div>
                <div class="agent-progress">
                    <div class="agent-progress-bar">
                        <div class="agent-progress-fill" style="width: ${agent.progress}%"></div>
                    </div>
                    <div class="agent-meta">
                        <span>${agent.progress}% complete</span>
                        <span>⏱️ ${agent.runtime}</span>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

function updateScreensaverStats() {
    const activeCount = activeAgents.filter(a => a.status === 'working').length;
    const activeEl = document.getElementById('activeAgentCount');
    const tasksEl = document.getElementById('tasksCompletedCount');
    const healthEl = document.getElementById('avgHealthDisplay');
    
    if (activeEl) activeEl.textContent = activeCount;
    if (tasksEl) tasksEl.textContent = completedTasks;
    
    // Calculate average building health
    let avgHealth = 0;
    const buildingValues = Object.values(buildings);
    if (buildingValues.length > 0) {
        avgHealth = buildingValues.reduce((sum, b) => sum + b.health, 0) / buildingValues.length;
    }
    if (healthEl) healthEl.textContent = Math.round(avgHealth) + '%';
}

function updateScreensaverActivity() {
    const activityEl = document.getElementById('screensaverActivity');
    if (!activityEl || events.length === 0) return;
    
    // Show last 3 events
    const recentEvents = events.slice(0, 3);
    activityEl.innerHTML = recentEvents.map(event => {
        const time = new Date(event.timestamp).toLocaleTimeString('en-US', { 
            hour12: false, 
            hour: '2-digit', 
            minute: '2-digit' 
        });
        const icon = event.level === 'error' ? '🔴' : event.level === 'warning' ? '🟡' : '🟢';
        return `
            <div class="activity-item">
                <span class="activity-time">${time}</span>
                <span>${icon}</span>
                <span>${event.message}</span>
            </div>
        `;
    }).join('');
}

// Initialize screensaver on load
document.addEventListener('DOMContentLoaded', initScreensaver);

// Also update activity feed periodically
setInterval(() => {
    if (isScreensaverActive) {
        updateScreensaverActivity();
    }
}, 2000);

// ============================================
// PROJECT HEALTH DASHBOARD
// ============================================

let projectHealthData = null;
let projectHealthDetailsVisible = false;

function initProjectHealth() {
    // Load project health on init
    refreshProjectHealth();
    
    // Refresh every 60 seconds
    setInterval(refreshProjectHealth, 60000);
}

async function refreshProjectHealth() {
    try {
        const response = await fetch('/api/projects/health');
        if (response.ok) {
            projectHealthData = await response.json();
            renderProjectHealth();
        }
    } catch (error) {
        console.error('Failed to load project health:', error);
    }
}

function renderProjectHealth() {
    if (!projectHealthData) return;
    
    const summary = projectHealthData.summary;
    const projects = projectHealthData.projects;
    
    // Update summary metrics
    document.getElementById('phAvgHealth').textContent = summary.average_health_score + '%';
    document.getElementById('phHealthy').textContent = summary.healthy;
    document.getElementById('phWarning').textContent = summary.warning;
    document.getElementById('phCritical').textContent = summary.critical;
    
    // Color code the average health
    const avgEl = document.getElementById('phAvgHealth');
    if (summary.average_health_score >= 80) {
        avgEl.style.color = '#00ff88';
    } else if (summary.average_health_score >= 50) {
        avgEl.style.color = '#ffcc00';
    } else {
        avgEl.style.color = '#ff3366';
    }
    
    // Render project list
    const listContainer = document.getElementById('projectHealthList');
    if (listContainer) {
        listContainer.innerHTML = projects.map(proj => {
            const statusClass = proj.status;
            const statusIcon = proj.status === 'healthy' ? '🟢' : 
                              proj.status === 'warning' ? '🟡' : 
                              proj.status === 'critical' ? '🔴' : '⚪';
            
            const alerts = proj.alerts || [];
            const alertHtml = alerts.length > 0 ? 
                `<div class="ph-alerts">${alerts.map(a => `<span class="ph-alert">⚠️ ${a}</span>`).join('')}</div>` : '';
            
            const testIcon = proj.test_status === 'pass' ? '✓' : 
                            proj.test_status === 'fail' ? '✗' : 
                            proj.test_status === 'timeout' ? '⏱' : '−';
            
            return `
                <div class="ph-project ${statusClass}">
                    <div class="ph-project-header">
                        <span class="ph-project-icon">${statusIcon}</span>
                        <span class="ph-project-name">${proj.name}</span>
                        <span class="ph-project-health">${proj.health_score}%</span>
                    </div>
                    <div class="ph-project-meta">
                        <span>Branch: ${proj.git_branch || 'N/A'}</span>
                        <span>Tests: ${testIcon}</span>
                        ${proj.open_issues !== null ? `<span>Issues: ${proj.open_issues}</span>` : ''}
                    </div>
                    ${alertHtml}
                </div>
            `;
        }).join('');
    }
    
    // Show warning if there are unhealthy projects
    const unhealthyCount = summary.warning + summary.critical;
    if (unhealthyCount > 0) {
        addLocalEvent(`${unhealthyCount} project(s) need attention`, 'warning', 'project_health');
    }
}

function toggleProjectHealthDetails() {
    projectHealthDetailsVisible = !projectHealthDetailsVisible;
    const list = document.getElementById('projectHealthList');
    const details = document.getElementById('projectHealthDetails');
    
    if (projectHealthDetailsVisible) {
        list.style.display = 'none';
        details.style.display = 'block';
        renderProjectHealthDetails();
    } else {
        list.style.display = 'block';
        details.style.display = 'none';
    }
}

function renderProjectHealthDetails() {
    const container = document.getElementById('projectHealthDetails');
    if (!container || !projectHealthData) return;
    
    container.innerHTML = projectHealthData.projects.map(proj => {
        const statusClass = proj.status;
        return `
            <div class="ph-detail-card ${statusClass}">
                <div class="ph-detail-header">
                    <span class="ph-detail-name">${proj.name}</span>
                    <span class="ph-detail-status ${statusClass}">${proj.status}</span>
                </div>
                <div class="ph-detail-stats">
                    <div class="ph-detail-stat">
                        <span class="ph-detail-label">Health</span>
                        <span class="ph-detail-value">${proj.health_score}%</span>
                    </div>
                    <div class="ph-detail-stat">
                        <span class="ph-detail-label">Branch</span>
                        <span class="ph-detail-value">${proj.git_branch || 'N/A'}</span>
                    </div>
                    <div class="ph-detail-stat">
                        <span class="ph-detail-label">Changes</span>
                        <span class="ph-detail-value">+${proj.uncommitted_changes}/?${proj.untracked_files}</span>
                    </div>
                    <div class="ph-detail-stat">
                        <span class="ph-detail-label">Tests</span>
                        <span class="ph-detail-value">${proj.test_status || 'N/A'}</span>
                    </div>
                </div>
                ${proj.last_commit_date ? `
                    <div class="ph-detail-commit">
                        <span class="ph-detail-label">Last Commit</span>
                        <span class="ph-detail-value">${proj.last_commit_date.split('T')[0]} (${proj.days_since_commit} days ago)</span>
                    </div>
                ` : ''}
            </div>
        `;
    }).join('');
}

// Initialize project health on load
document.addEventListener('DOMContentLoaded', initProjectHealth);
