"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";
import { 
  Home, 
  Activity, 
  Bot, 
  MessageSquare, 
  FileText, 
  Users, 
  BookOpen, 
  Code,
  Zap
} from "lucide-react";

const navItems = [
  { href: "/", label: "Home", icon: Home },
  { href: "/ops", label: "Ops", icon: Activity },
  { href: "/agents", label: "Agents", icon: Bot },
  { href: "/chat", label: "Chat", icon: MessageSquare },
  { href: "/content", label: "Content", icon: FileText },
  { href: "/comms", label: "Comms", icon: Users },
  { href: "/knowledge", label: "Knowledge", icon: BookOpen },
  { href: "/code", label: "Code", icon: Code },
];

export function Navigation() {
  const pathname = usePathname();

  return (
    <header className="fixed top-0 left-0 right-0 z-50 h-16 bg-[#12121a]/80 backdrop-blur-xl border-b border-white/[0.06]">
      <div className="h-full max-w-[1600px] mx-auto px-4 flex items-center justify-between">
        {/* Logo */}
        <Link href="/" className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#00d4ff] to-[#00ff88] flex items-center justify-center">
            <Zap className="w-5 h-5 text-[#0a0a0f]" />
          </div>
          <span className="hidden md:inline font-semibold text-sm tracking-wide">
            MISSION CONTROL
          </span>
        </Link>

        {/* Nav Items */}
        <nav className="flex items-center flex-1 justify-center gap-1">
          {navItems.map((item) => {
            const isActive = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;

            return (
              <Link
                key={item.href}
                href={item.href}
                className={`relative flex items-center gap-2 px-3 py-2 rounded-lg text-[clamp(0.45rem,0.75vw,0.6875rem)] font-medium transition-colors ${
                  isActive
                    ? "text-white bg-white/[0.06]"
                    : "text-[#a0a0b0] hover:text-white hover:bg-white/[0.03]"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span className="hidden sm:inline">{item.label}</span>
                {isActive && (
                  <motion.div
                    layoutId="nav-indicator"
                    className="absolute inset-0 bg-white/[0.06] rounded-lg -z-10"
                    transition={{ type: "spring", bounce: 0.2, duration: 0.6 }}
                  />
                )}
              </Link>
            );
          })}
        </nav>

        {/* Right side - Live indicator */}
        <div className="flex items-center gap-2 text-[10px] uppercase tracking-wider text-[#606070]">
          <span className="w-2 h-2 rounded-full bg-[#00ff88] animate-pulse" />
          <span className="hidden md:inline">Live</span>
        </div>
      </div>
    </header>
  );
}
