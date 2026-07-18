import { useState, useMemo } from 'react';
import { matches } from '@/lib/data';
import MatchCard from '@/components/MatchCard';
import { Filter, ArrowUpDown } from 'lucide-react';

export default function Matches() {
  const [selectedCompetition, setSelectedCompetition] = useState<string>('all');
  const [sortDesc, setSortDesc] = useState(true);

  // Get unique competitions
  const competitions = useMemo(() => {
    const comps = new Set(matches.map(m => m.competition));
    return ['all', ...Array.from(comps).sort()];
  }, []);

  // Filter and sort matches
  const filteredMatches = useMemo(() => {
    let filtered = [...matches];

    if (selectedCompetition !== 'all') {
      filtered = filtered.filter(m => m.competition === selectedCompetition);
    }

    // Sort by match_id as proxy for date (descending)
    filtered.sort((a, b) => {
      const cmp = parseInt(b.match_id) - parseInt(a.match_id);
      return sortDesc ? cmp : -cmp;
    });

    return filtered;
  }, [selectedCompetition, sortDesc]);

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <h1 className="text-2xl font-bold text-[#f1f5f9]">Matches</h1>

        <div className="flex items-center gap-3">
          {/* Filter */}
          <div className="flex items-center gap-2">
            <Filter size={16} className="text-[#94a3b8]" />
            <select
              value={selectedCompetition}
              onChange={(e) => setSelectedCompetition(e.target.value)}
              className="bg-[#14141f] border border-white/10 rounded-md px-3 py-1.5 text-sm text-[#f1f5f9] focus:outline-none focus:ring-1 focus:ring-[#3b82f6]"
            >
              {competitions.map(comp => (
                <option key={comp} value={comp}>
                  {comp === 'all' ? 'All Competitions' : comp}
                </option>
              ))}
            </select>
          </div>

          {/* Sort */}
          <button
            onClick={() => setSortDesc(!sortDesc)}
            className="flex items-center gap-1.5 bg-[#14141f] border border-white/10 rounded-md px-3 py-1.5 text-sm text-[#f1f5f9] hover:bg-[#1e1e2e] transition-colors"
          >
            <ArrowUpDown size={14} />
            <span>{sortDesc ? 'Newest' : 'Oldest'}</span>
          </button>
        </div>
      </div>

      {/* Match count */}
      <div className="text-sm text-[#94a3b8] mb-4">
        Showing {filteredMatches.length} match{filteredMatches.length !== 1 ? 'es' : ''}
        <span className="text-[#6b7280]"> · scores from shot events — penalties & own goals excluded</span>
      </div>

      {/* Match grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filteredMatches.map(match => (
          <MatchCard key={match.match_id} match={match} />
        ))}
      </div>

      {filteredMatches.length === 0 && (
        <div className="text-center py-12">
          <p className="text-[#94a3b8]">No matches found for the selected filter.</p>
        </div>
      )}
    </div>
  );
}
