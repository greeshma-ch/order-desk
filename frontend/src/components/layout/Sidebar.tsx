// Sidebar Navigation Component
import { useState, useEffect } from 'react';
import { cn } from '../../utils';
import { Mic, Layers, Sparkles, Radio, Volume2, ChevronLeft, ChevronRight } from 'lucide-react';
import { useNavigate, useLocation } from 'react-router-dom';

interface SidebarProps {
  pendingCount: number;
  className?: string;
}

export function Sidebar({ pendingCount, className }: SidebarProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);

  // Persist collapse state
  useEffect(() => {
    const saved = localStorage.getItem('sidebar-collapsed');
    if (saved !== null) setCollapsed(saved === 'true');
  }, []);

  useEffect(() => {
    localStorage.setItem('sidebar-collapsed', String(collapsed));
  }, [collapsed]);

  const navItems = [
    { path: '/', label: 'Live Order Desk Console', icon: Mic, badge: pendingCount > 0 ? pendingCount : null },
    { path: '/architecture', label: 'System Architecture & Menu', icon: Layers },
  ];

  const quickActions = [
    { label: 'Simulate Customer Voice Order', icon: Sparkles, action: () => navigate('/simulator') },
  ];

  const sidebarWidth = collapsed ? 'w-16' : 'lg:w-[260px]';
  const sidebarClass = cn(
    'bg-stone-950 text-stone-50 flex flex-col justify-between border-b lg:border-b-0 lg:border-r border-stone-800 shrink-0 transition-all duration-300',
    sidebarWidth,
    className
  );

  return (
    <aside className={sidebarClass}>
      {/* Collapse Toggle */}
      <button
        onClick={() => setCollapsed(!collapsed)}
        className="absolute -right-2 top-10 z-10 w-4 h-8 rounded-r-lg bg-stone-800 border border-stone-700 text-stone-400 hover:bg-stone-700 flex items-center justify-center transition-colors lg:hidden"
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      >
        {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
      </button>
      <div className="flex flex-col">
        {/* Brand Header */}
        <div className="p-5 border-b border-stone-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-600 to-orange-700 flex items-center justify-center shadow-lg shadow-orange-950/50 flex-shrink-0">
              <Mic className="w-5 h-5 text-white" />
            </div>
            {!collapsed && (
              <div className="min-w-0 overflow-hidden">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-lg tracking-tight text-white truncate">Order Desk</span>
                  <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 flex-shrink-0">
                    Voice AI
                  </span>
                </div>
                <p className="text-xs text-stone-400 truncate">Bhasha-First Food Commerce</p>
              </div>
            )}
          </div>
        </div>

        {/* Active Kitchen Card */}
        {!collapsed && (
          <div className="p-4 mx-4 mt-4 rounded-xl bg-stone-900/50 border border-stone-800">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-semibold text-orange-400 uppercase tracking-wider">Active Kitchen</span>
              <span className="flex items-center gap-1.5 text-[11px] text-emerald-400 font-medium">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                Simulator
              </span>
            </div>
            <h3 className="text-sm font-bold text-white">Hindusthan Sweet & Biryani House</h3>
            <p className="text-xs text-stone-400 mt-0.5">Gariahat Road • Owner: Tarun Da</p>
            <div className="mt-3 pt-2.5 border-t border-stone-800 flex items-center justify-between text-[11px] text-stone-500">
              <span>Supported:</span>
              <span className="font-medium text-amber-300">EN • HI • BN • Hinglish • Benglish</span>
            </div>
          </div>
        )}

        {/* Primary Views Navigation */}
        {!collapsed && (
          <nav className="p-4 space-y-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-stone-500 px-3 mb-2">
              Workspace Views
            </div>
            {navItems.map((item) => {
              const isActive = location.pathname === item.path;
              return (
                <button
                  key={item.path}
                  onClick={() => navigate(item.path)}
                  className={cn(
                    'w-full flex items-center justify-between px-3.5 py-3 rounded-xl text-sm font-medium transition-all',
                    isActive
                      ? 'bg-gradient-to-r from-orange-600 to-orange-700 text-white shadow-md shadow-orange-950/40'
                      : 'text-stone-400 hover:bg-stone-900/50 hover:text-white'
                  )}
                >
                  <div className="flex items-center gap-3">
                    <Radio className="w-4 h-4" />
                    <span>{item.label}</span>
                  </div>
                  {item.badge && (
                    <span
                      className={cn(
                        'px-2 py-0.5 text-xs rounded-full font-bold',
                        isActive ? 'bg-white text-orange-700' : 'bg-orange-600 text-white'
                      )}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        )}

        {/* Simulate Customer Voice CTA */}
        {!collapsed && (
          <div className="px-4 mb-4">
            {quickActions.map((action, index) => (
              <button
                key={index}
                onClick={action.action}
                className="w-full py-3 px-4 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-emerald-300 flex items-center justify-center gap-2 text-xs font-semibold transition-all shadow-sm"
              >
                <action.icon className="w-4 h-4 text-emerald-400" />
                <span>{action.label}</span>
              </button>
            ))}
          </div>
        )}

        {/* Collapsed quick action - icon only */}
        {collapsed && (
          <div className="px-2 mb-4">
            {quickActions.map((action, index) => (
              <button
                key={index}
                onClick={action.action}
                className="w-full py-3 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-emerald-300 flex items-center justify-center transition-all shadow-sm"
                title={action.label}
              >
                <action.icon className="w-5 h-5 text-emerald-400" />
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Bottom Pipeline Telemetry */}
      {!collapsed && (
        <div className="p-4 m-4 rounded-xl bg-stone-900/50 border border-stone-800 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-stone-400 flex items-center gap-1.5">
              <Mic className="w-3.5 h-3.5 text-orange-400" /> ASR Engine
            </span>
            <span className="text-stone-200 font-mono text-[11px]">Gnani Prisma v3.0 (STT)</span>
          </div>
          <div className="flex items-center justify-between text-xs">
            <span className="text-stone-400 flex items-center gap-1.5">
              <Volume2 className="w-3.5 h-3.5 text-emerald-400" /> Neural TTS
            </span>
            <span className="text-stone-200 font-mono text-[11px]">Gnani Timbre (TTS)</span>
          </div>
        </div>
      )}
    </aside>
  );
}