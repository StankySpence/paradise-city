"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import Link from "next/link";
import { 
  Server, 
  Bot, 
  Clock, 
  Activity,
  ArrowRight
} from "lucide-react";

interface Building {
  id: string;
  name: string;
  icon: string;
  status: string;
  health: number;
  metrics: Record<string, number | string>;
}

export default function DashboardPage() {
  const [buildings, setBuildings] = useState<Building[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchBuildings();
    const interval = setInterval(fetchBuildings, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchBuildings = async () => {
    try {
      const res = await fetch("/api/buildings");
      if (res.ok) {
        const data = await res.json();
        setBuildings(Object.values(data.buildings || {}));
      }
    } catch (error) {
      console.error("Failed to fetch buildings:", error);
    } finally {
      setLoading(false);
    }
  };

  const getIcon = (name: string) => {
    const icons: Record<string, string> = {
      "Factory": "🏭",
      "Library": "📚",
      "Museum": "🗺️",
      "Test Track": "🧪",
      "Repair Shop": "🔧",
      "Immigration": "🐝",
      "Control Tower": "🗼",
      "Notifications": "📡",
      "Memory": "💾",
    };
    return icons[name] || "🏢";
  };

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: { opacity: 1, transition: { staggerChildren: 0.05 } },
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 10 },
    visible: { opacity: 1, y: 0 },
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#0a0a0f]">
        <div className="text-[#00d4ff]">Loading Paradise City...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] p-6">
      <div className="max-w-[1600px] mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-semibold text-white">Paradise City Command</h1>
            <p className="text-sm text-[#606070]">Real-time building status</p>
          </div>
          <div className="flex items-center gap-2 text-xs text-[#606070]">
            <span className="w-2 h-2 rounded-full bg-[#00ff88] animate-pulse" />
            LIVE
          </div>
        </div>

        {/* Buildings Grid */}
        <motion.div
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
          variants={containerVariants}
          initial="hidden"
          animate="visible"
        >
          {buildings.map((building) => (
            <motion.div
              key={building.id}
              variants={itemVariants}
              className="glass-card glass-card-hover p-5 cursor-pointer group"
            >
              <Link href={`/ops?building=${building.id}`}>
                <div className="flex items-start justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <span className="text-2xl">{getIcon(building.name)}</span>
                    <div>
                      <h3 className="font-semibold text-white group-hover:text-[#00d4ff] transition-colors">
                        {building.name}
                      </h3>
                      <span className={`text-xs uppercase ${
                        building.status === 'online' ? 'text-[#00ff88]' : 
                        building.status === 'warning' ? 'text-[#ffcc00]' : 
                        'text-[#ff3366]'
                      }`}>
                        {building.status}
                      </span>
                    </div>
                  </div>
                  <ArrowRight className="w-4 h-4 text-[#606070] group-hover:text-[#00d4ff] transition-colors" />
                </div>

                <div className="space-y-2">
                  {Object.entries(building.metrics).slice(0, 2).map(([key, value]) => (
                    <div key={key} className="flex justify-between text-sm">
                      <span className="text-[#606070] capitalize">{key.replace(/_/g, ' ')}</span>
                      <span className="text-white font-mono">{value}</span>
                    </div>
                  ))}
                </div>

                <div className="mt-4">
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#606070]">Health</span>
                    <span className="text-white">{building.health}%</span>
                  </div>
                  <div className="h-1 bg-white/10 rounded-full overflow-hidden">
                    <div 
                      className="h-full bg-gradient-to-r from-[#00ff88] to-[#00d4ff] rounded-full transition-all"
                      style={{ width: `${building.health}%` }}
                    />
                  </div>
                </div>
              </Link>
            </motion.div>
          ))}
        </motion.div>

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
      </div>
    </div>
  );
}
