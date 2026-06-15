import { metadata } from '@/lib/data'

export default function Footer() {
  return (
    <footer className="border-t border-white/10 bg-[#0a0a0f] py-4 px-4">
      <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-[#94a3b8]">
        <span>
          Built with {metadata.source} &middot; All metrics from real match data
        </span>
        <a
          href="#/matches"
          className="text-[#3b82f6] hover:text-[#3b82f6]/80 transition-colors"
        >
          Model: {metadata.model} &middot; AUC {metadata.metrics.auc_ours.toFixed(3)}
        </a>
      </div>
    </footer>
  );
}
