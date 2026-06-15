import { useState } from 'react';
import { Link, useParams } from 'react-router';
import { Menu, X } from 'lucide-react';
import { getFlagEmoji } from '@/lib/flags';
import { getSortedNations } from '@/lib/data';
import { cn } from '@/lib/utils';

export default function NationPicker() {
  const { nationCode } = useParams<{ nationCode?: string }>();
  const [collapsed, setCollapsed] = useState(false);
  const nations = getSortedNations();

  return (
    <>
      {/* Mobile hamburger */}
      <button
        onClick={() => setCollapsed(!collapsed)}
        className="lg:hidden fixed bottom-4 right-4 z-40 p-3 rounded-full bg-[#1e1e2e] border border-white/10 text-[#f1f5f9] shadow-lg hover:bg-[#2a2a3e] transition-colors"
        aria-label="Toggle nation picker"
      >
        {collapsed ? <X size={20} /> : <Menu size={20} />}
      </button>

      {/* Sidebar */}
      <aside
        className={cn(
          "fixed lg:sticky top-14 left-0 z-30 h-[calc(100dvh-3.5rem)] w-64 bg-[#14141f] border-r border-white/10 overflow-y-auto transition-transform duration-200 ease-out lg:translate-x-0",
          collapsed ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        )}
      >
        <div className="p-3">
          <h2 className="text-xs font-semibold text-[#94a3b8] uppercase tracking-wider mb-2 px-2">
            Nations
          </h2>
          <nav className="space-y-0.5">
            {nations.map(nation => (
              <Link
                key={nation.code}
                to={`/dashboard/${nation.code}`}
                onClick={() => {
                  if (window.innerWidth < 1024) {
                    setCollapsed(false);
                  }
                }}
                className={cn(
                  "flex items-center gap-2 px-2 py-1.5 rounded-md text-sm transition-colors",
                  nationCode === nation.code
                    ? "bg-white/10 border border-[#22c55e]/40 text-[#f1f5f9]"
                    : "text-[#94a3b8] hover:text-[#f1f5f9] hover:bg-white/5 border border-transparent"
                )}
              >
                <span className="text-base shrink-0">{getFlagEmoji(nation.name)}</span>
                <span className="flex-1 truncate">{nation.name}</span>
                <span
                  className={cn(
                    "shrink-0 text-xs font-mono font-medium px-1.5 py-0.5 rounded",
                    nation.goals_minus_xg >= 0
                      ? "bg-[#22c55e]/20 text-[#22c55e]"
                      : "bg-[#ef4444]/20 text-[#ef4444]"
                  )}
                >
                  {nation.goals_minus_xg >= 0 ? '+' : ''}{nation.goals_minus_xg.toFixed(1)}
                </span>
              </Link>
            ))}
          </nav>
        </div>
      </aside>

      {/* Mobile overlay */}
      {collapsed && (
        <div
          className="fixed inset-0 bg-black/50 z-20 lg:hidden"
          onClick={() => setCollapsed(false)}
        />
      )}
    </>
  );
}
