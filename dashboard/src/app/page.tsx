"use client";

import { useEffect, useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";
import { 
  Server, 
  Bot, 
  Clock, 
  Activity,
  ArrowRight,
  AlertCircle,
  RefreshCw,
  Wifi,
  WifiOff,
  Loader2,
  Zap
} from "lucide-react";
import { useParadiseCityRealtime } from "@/hooks/useParadiseCitySocket";

interface Building {
  id: string;
  name: string;
  icon: string;
  status: "online" | "warning" | "offline" | "unknown" | "idle";
  health: number;
  metrics: Record<string, number | string>;
  description?: string;
  recentActivity?: Array<{ time: string; event: string }>;
}

export default function DashboardPage() {
  const [buildingsList, setBuildingsList] = useState<Building[]>([]);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [initialLoading, setInitialLoading] = useState(true);

  const {
    buildings,
    events,
    status,
    isConnected,
    isUsingFallback,
    error,
    reconnect,
  } = useParadiseCityRealtime();

  // Transform buildings object to array when it updates
  useEffect(() => {
    if (Object.keys(buildings).length > 0) {
      const list = Object.entries(buildings).map(([id, data]: [string, any]) => ({
        id: data.id || id,
        name: data.name || id,
        icon: data.icon || "🏢",
        status: mapStatus(data.status),
        health: data.health ?? 50,
        metrics: data.metrics || {},
        description: data.description || "",
        recentActivity: data.recent_activity || data.recentActivity || [],
      }));
      setBuildingsList(list);
      setLastUpdated(new Date());
      setInitialLoading(false);
    }
  }, [buildings]);

  // Fetch initial data via API (for faster initial load)
  const fetchInitialData = useCallback(async () => {
    try {
      const res = await fetch("/api/buildings");
      if (res.ok) {
        const data = await res.json();
        if (data.buildings) {
          const list = Object.entries(data.buildings).map(([id, b]: [string, any]) => ({
            id: b.id || id,
            name: b.name || id,
            icon: b.icon || "🏢",
            status: mapStatus(b.status),
            health: b.health ?? 50,
            metrics: b.metrics || {},
            description: b.description || "",
            recentActivity: b.recent_activity || b.recentActivity || [],
          }));
          setBuildingsList(list);
          setLastUpdated(new Date());
        }
      }
    } catch (err) {
      console.error("Failed to fetch initial data:", err);
    } finally {
      setInitialLoading(false);
    }
  }, []);

  // Load initial data
  useEffect(() => {
    fetchInitialData();
  }, [fetchInitialData]);

  const mapStatus = (status: string): Building["status"] => {
    const statusMap: Record<string, Building["status"]> = {
      "online": "online",
      "idle": "idle",
      "active": "online",
      "warning": "warning",
      "paused": "warning",
      "offline": "offline",
      "error": "offline",
      "critical": "offline",
    };
    return statusMap[status?.toLowerCase()] || "unknown";
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "online":
      case "idle":
        return "text-[#00ff88]";
      case "warning":
        return "text-[#ffcc00]";
      case "offline":
        return "text-[#ff3366]";
      default:
        return "text-[#606070]";
    }
  };

  const getStatusBg = (status: string) => {
    switch (status) {
      case "online":
      case "idle":
        return "bg-[#00ff88]";
      case "warning":
        return "bg-[#ffcc00]";
      case "offline":
        return "bg-[#ff3366]";
      default:
        return "bg-[#606070]";
    }
  };

  const getHealthBarColor = (health: number) => {
    if (health >= 80) return "from-[#00ff88] to-[#00d4ff]";
    if (health >= 50) return "from-[#ffcc00] to-[#ff9500]";
    return "from-[#ff3366] to-[#ff0066]";
  };

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: { opacity: 1, transition: { staggerChildren: 0.05 } },
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 10 },
    visible: { opacity: 1, y: 0 },
  };

  // Loading state
  if (initialLoading && buildingsList.length === 0) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-[#0a0a0f]">
        <Loader2 className="w-8 h-8 text-[#00d4ff] animate-spin mb-4" />
        <div className="text-[#00d4ff] text-lg">Loading Paradise City...</div>
        <div className="text-[#606070] text-sm mt-2">Connecting to backend</div>
      </div>
    );
  }

  const isLive = isConnected || (!isUsingFallback && lastUpdated && (Date.now() - lastUpdated.getTime()) < 10000);

  return (
    <div className="min-h-screen bg-[#0a0a0f] p-6">
      <div className="max-w-[1600px] mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-semibold text-white">Paradise City Command</h1>
            <div className="flex items-center gap-2 text-sm text-[#606070]">
              <span>Real-time building status</span>
              {lastUpdated && (
                <span className="text-[#404050]">
                  • Updated {lastUpdated.toLocaleTimeString()}
                </span>
              )}
              {isUsingFallback && (
                <span className="text-[#ffcc00]">• Polling mode</span>
              )}
            </div>
          </div>
          
          <div className="flex items-center gap-4">
            {/* Connection Status */}
            <div className="flex items-center gap-2 text-xs">
              {isConnected ? (
                <>
                  <Zap className="w-4 h-4 text-[#00ff88]" />
                  <span className="text-[#00ff88]">REALTIME</span>
                </>
              ) : isUsingFallback ? (
                <>
                  <RefreshCw className="w-4 h-4 text-[#ffcc00]" />
                  <span className="text-[#ffcc00]">POLLING</span>
                </>
              ) : (
                <>
                  <WifiOff className="w-4 h-4 text-[#606070]" />
                  <span className="text-[#606070]">CONNECTING</span>
                </>
              )}
            </div>
            
            {/* Refresh Button */}
            <button
              onClick={() => {
                reconnect();
                fetchInitialData();
              }}
              className="p-2 rounded-lg bg-white/5 hover:bg-white/10 transition-colors"
              title="Reconnect"
            >
              <RefreshCw className="w-4 h-4 text-[#00d4ff]" />
            </button>
            
            {/* Status Indicator */}
            <div className="flex items-center gap-2 text-xs">
              <span className={`w-2 h-2 rounded-full animate-pulse ${getStatusBg(
                error ? "offline" : isLive ? "online" : "warning"
              )}`} />
              <span className={error ? "text-[#ff3366]" : isLive ? "text-[#00ff88]" : "text-[#ffcc00]"}>
                {error ? "ERROR" : isLive ? "LIVE" : "STALE"}
              </span>
            </div>
          </div>
        </div>

        {/* Error Banner */}
        <AnimatePresence>
          {error && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="mb-6"
            >
              <div className="glass-card border-[#ff3366]/30 bg-[#ff3366]/10 p-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <AlertCircle className="w-5 h-5 text-[#ff3366]" />
                  <div>
                    <div className="text-[#ff3366] font-medium">
                      WebSocket Connection Failed
                    </div>
                    <div className="text-[#ff3366]/80 text-sm">
                      {error.message}. Falling back to polling.
                    </div>
                  </div>
                </div>
                <button
                  onClick={reconnect}
                  className="px-4 py-2 bg-[#ff3366]/20 hover:bg-[#ff3366]/30 text-[#ff3366] rounded-lg text-sm transition-colors"
                >
                  Reconnect
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Buildings Grid */}
        <motion.div
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
          variants={containerVariants}
          initial="hidden"
          animate="visible"
        >
          {buildingsList.map((building) => (
            <motion.div
              key={building.id}
              variants={itemVariants}
              className="glass-card glass-card-hover p-5 cursor-pointer group relative overflow-hidden"
            >
              {/* Status Indicator Bar */}
              <div className={`absolute top-0 left-0 right-0 h-1 ${getStatusBg(building.status)}`} />
              
              <Link href={`/ops?building=${building.id}`}>
                <div className="flex items-start justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <span className="text-2xl">{building.icon}</span>
                    <div>
                      <h3 className="font-semibold text-white group-hover:text-[#00d4ff] transition-colors">
                        {building.name}
                      </h3>
                      <span className={`text-xs uppercase ${getStatusColor(building.status)}`}>
                        {building.status}
                      </span>
                    </div>
                  </div>
                  <ArrowRight className="w-4 h-4 text-[#606070] group-hover:text-[#00d4ff] transition-colors" />
                </div>

                {/* Description if available */}
                {building.description && (
                  <p className="text-xs text-[#606070] mb-3 line-clamp-1">
                    {building.description}
                  </p>
                )}

                {/* Metrics */}
                <div className="space-y-2">
                  {Object.entries(building.metrics).slice(0, 3).map(([key, value]) => (
                    <div key={key} className="flex justify-between text-sm">
                      <span className="text-[#606070] capitalize">{key.replace(/_/g, ' ')}</span>
                      <span className="text-white font-mono">{value}</span>
                    </div>
                  ))}
                </div>

                {/* Health Bar */}
                <div className="mt-4">
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#606070]">Health</span>
                    <span className="text-white">{building.health}%</span>
                  </div>
                  <div className="h-1 bg-white/10 rounded-full overflow-hidden">
                    <motion.div 
                      className={`h-full bg-gradient-to-r ${getHealthBarColor(building.health)} rounded-full transition-all`}
                      initial={{ width: 0 }}
                      animate={{ width: `${building.health}%` }}
                      transition={{ duration: 0.5 }}
                    />
                  </div>
                </div>

                {/* Recent Activity Preview */}
                {building.recentActivity && building.recentActivity.length > 0 && (
                  <div className="mt-4 pt-3 border-t border-white/5">
                    <div className="text-xs text-[#606070] mb-1">Recent</div>
                    <div className="text-xs text-white/70 truncate">
                      {building.recentActivity[0].time} • {building.recentActivity[0].event}
                    </div>
                  </div>
                )}
              </Link>
            </motion.div>
          ))}
        </motion.div>

        {/* Empty State */}
        {buildingsList.length === 0 && !initialLoading && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="text-center py-20"
          >
            <div className="text-4xl mb-4">🏗️</div>
            <div className="text-[#606070] text-lg">No buildings found</div>
            <div className="text-[#404050] text-sm mt-2">
              Paradise City backend may not be running on port 5000
            </div>
            <div className="mt-4 text-xs text-[#606070]">
              Start it with: <code className="bg-white/5 px-2 py-1 rounded">python real_dashboard.py</code>
            </div>
            <button
              onClick={fetchInitialData}
              className="mt-4 px-4 py-2 bg-[#00d4ff]/20 hover:bg-[#00d4ff]/30 text-[#00d4ff] rounded-lg text-sm transition-colors"
            >
              Try Again
            </button>
          </motion.div>
        )}

        {/* Quick Actions */}
        <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4">
          <Link href="/ops" className="glass-card p-4 hover:border-[#00d4ff]/30 transition-colors">
            <Activity className="w-5 h-5 text-[#00d4ff] mb-2" />
            <div className="text-sm font-medium text-white">Operations</div>
            <div className="text-xs text-[#606070]">Manage tasks & calendar</div>
          </Link>
          
          <Link href="/agents" className="glass-card p-4 hover:border-[#00d4ff]/30 transition-colors">
            <Bot className="w-5 h-5 text-[#00ff88] mb-2" />
            <div className="text-sm font-medium text-white">Agents</div>
            <div className="text-xs text-[#606070]">Registry & models</div>
          </Link>
          
          <Link href="/chat" className="glass-card p-4 hover:border-[#00d4ff]/30 transition-colors">
            <Server className="w-5 h-5 text-[#a855f7] mb-2" />
            <div className="text-sm font-medium text-white">Chat</div>
            <div className="text-xs text-[#606070]">Command center</div>
          </Link>
          
          <Link href="/content" className="glass-card p-4 hover:border-[#00d4ff]/30 transition-colors">
            <Clock className="w-5 h-5 text-[#f97316] mb-2" />
            <div className="text-sm font-medium text-white">Content</div>
            <div className="text-xs text-[#606070]">Pipeline management</div>
          </Link>
        </div>

        {/* Footer Info */}
        <div className="mt-8 flex items-center justify-between text-xs text-[#404050]">
          <div>
            Paradise City Dashboard • v0.1.0
          </div>
          <div className="flex items-center gap-4">
            <span>{buildingsList.length} buildings</span>
            <span>{buildingsList.filter(b => b.status === "online").length} online</span>
            {events.length > 0 && <span>{events.length} recent events</span>}
          </div>
        </div>
      </div>
    </div>
  );
}
