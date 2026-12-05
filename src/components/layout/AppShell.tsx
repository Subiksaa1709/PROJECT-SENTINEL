import React, { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  AlertOctagon,
  Brain,
  CheckCircle2,
  FileBarChart2,
  GitBranch,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  Wrench,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/monitoring", label: "Monitoring", icon: Activity },
  { to: "/services", label: "Services", icon: Server },
  { to: "/anomalies", label: "Anomaly Detection", icon: AlertOctagon },
  { to: "/ai-insights", label: "AI Insights", icon: Brain },
  { to: "/root-cause", label: "Root Cause", icon: GitBranch },
  { to: "/incidents", label: "Incidents", icon: ShieldAlert },
  { to: "/recovery", label: "Recovery Center", icon: Wrench },
  { to: "/verification", label: "Verification", icon: CheckCircle2 },
  { to: "/history", label: "Incident History", icon: History },
  { to: "/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const currentNav = NAV_ITEMS.find((item) =>
    item.end ? location.pathname === item.to : location.pathname.startsWith(item.to)
  );

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-black border-r border-zinc-800">
      <div>
        <div className="flex items-center gap-2.5 px-5 py-4 border-b border-zinc-800">
          <div className="flex h-8 w-8 items-center justify-center rounded border border-white bg-white text-black">
            <Shield className="h-4 w-4" />
          </div>
          <div>
            <p className="text-xs font-bold tracking-widest uppercase text-white">SENTINEL</p>
            <p className="text-[10px] font-mono text-zinc-400">ENTERPRISE AIOPS</p>
          </div>
        </div>
        <nav className="space-y-0.5 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-md px-3 py-2 text-xs font-medium transition-colors",
                    isActive
                      ? "bg-white text-black"
                      : "text-zinc-400 hover:bg-zinc-900 hover:text-white"
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-zinc-800 p-4 space-y-3">
        <div className="rounded border border-zinc-800 bg-zinc-950 p-3">
          <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
          <p className="text-[11px] font-mono text-zinc-400 truncate">{user?.email}</p>
          <div className="mt-2 flex items-center gap-1.5">
            <Badge variant="subtle">{user?.role || "SRE"}</Badge>
            <Badge variant="outline">{user?.has_ai_api_key ? user.ai_provider : "DEMO AI"}</Badge>
          </div>
        </div>
        <Button variant="outline" size="sm" className="w-full" onClick={() => void logout()}>
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-black text-white flex">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/80" onClick={() => setMobileOpen(false)}>
            <button
              aria-label="Close navigation"
              className="m-4 rounded border border-zinc-700 bg-black p-2 text-white"
              onClick={() => setMobileOpen(false)}
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-zinc-800 bg-black/95 backdrop-blur px-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded border border-zinc-800 p-1.5 text-zinc-300 hover:text-white"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-white">
                {currentNav?.label || "Project Sentinel"}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Badge variant="subtle" className="hidden sm:inline-flex">
              ISOLATED WORKSPACE
            </Badge>
            <Badge variant="outline" className="hidden md:inline-flex">
              SIMULATED RECOVERY ONLY
            </Badge>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18 }}
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
