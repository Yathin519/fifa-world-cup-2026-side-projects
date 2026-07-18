import { Link, useLocation } from 'react-router'
import { Eye, EyeOff, Menu, X } from 'lucide-react'
import { useState } from 'react'
import { useSpoiler } from '@/contexts/SpoilerContext'
import { cn } from '@/lib/utils'
import { metadata } from '@/lib/data'

export default function Navbar() {
  const { spoilerFree, toggleSpoilerFree } = useSpoiler();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isActive = (path: string) => {
    if (path === '/dashboard') {
      return location.pathname.startsWith('/dashboard');
    }
    return location.pathname === path;
  };

  const navLinks = [
    { to: '/dashboard', label: 'Dashboard' },
    { to: '/compare', label: 'Compare' },
    { to: '/matches', label: 'Matches' },
  ];

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-[#0a0a0f]/90 backdrop-blur-md border-b border-white/10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-14">
          {/* Title */}
          <Link to="/" className="flex items-center gap-2 shrink-0">
            <div>
              <span className="text-lg font-bold text-[#f1f5f9] tracking-tight">
                xG ScoringZone
              </span>
              <p className="text-xs text-[#6b7280]">{metadata.competitions[0]} · {metadata.n_shots} shots · StatsBomb</p>
            </div>
          </Link>

          {/* Desktop nav links */}
          <div className="hidden md:flex items-center gap-1">
            {navLinks.map(link => (
              <Link
                key={link.to}
                to={link.to}
                className={cn(
                  "px-3 py-1.5 rounded-md text-sm font-medium transition-colors",
                  isActive(link.to)
                    ? "bg-white/10 text-[#f1f5f9]"
                    : "text-[#94a3b8] hover:text-[#f1f5f9] hover:bg-white/5"
                )}
              >
                {link.label}
              </Link>
            ))}
          </div>

          {/* Spoiler toggle + mobile menu */}
          <div className="flex items-center gap-2">
            <button
              onClick={toggleSpoilerFree}
              className={cn(
                "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium transition-colors",
                spoilerFree
                  ? "bg-[#22c55e]/20 text-[#22c55e] hover:bg-[#22c55e]/30"
                  : "bg-white/10 text-[#94a3b8] hover:bg-white/20 hover:text-[#f1f5f9]"
              )}
              title={spoilerFree ? 'Spoiler-free mode is ON' : 'Spoiler-free mode is OFF'}
            >
              {spoilerFree ? <EyeOff size={16} /> : <Eye size={16} />}
              <span className="hidden sm:inline">Spoiler-Free</span>
            </button>

            {/* Mobile hamburger */}
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="md:hidden p-1.5 rounded-md text-[#94a3b8] hover:text-[#f1f5f9] hover:bg-white/5"
            >
              {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>

        {/* Mobile menu */}
        {mobileMenuOpen && (
          <div className="md:hidden pb-3 border-t border-white/10 pt-2">
            {navLinks.map(link => (
              <Link
                key={link.to}
                to={link.to}
                onClick={() => setMobileMenuOpen(false)}
                className={cn(
                  "block px-3 py-2 rounded-md text-sm font-medium transition-colors",
                  isActive(link.to)
                    ? "bg-white/10 text-[#f1f5f9]"
                    : "text-[#94a3b8] hover:text-[#f1f5f9] hover:bg-white/5"
                )}
              >
                {link.label}
              </Link>
            ))}
          </div>
        )}
      </div>
    </nav>
  );
}
