import { createContext, useContext, useState, useCallback, useEffect, type ReactNode } from 'react';

interface SpoilerContextType {
  spoilerFree: boolean;
  revealedMatches: Set<string>;
  toggleSpoilerFree: () => void;
  revealMatch: (matchId: string) => void;
  hideMatch: (matchId: string) => void;
  isRevealed: (matchId: string) => boolean;
}

const SpoilerContext = createContext<SpoilerContextType | null>(null);

const STORAGE_KEY = 'revealed-matches';
const SPOILER_KEY = 'spoiler-free';

function loadRevealedMatches(): Set<string> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      return new Set(JSON.parse(raw));
    }
  } catch {
    // ignore
  }
  return new Set();
}

function saveRevealedMatches(set: Set<string>): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify([...set]));
}

function loadSpoilerFree(): boolean {
  try {
    const raw = sessionStorage.getItem(SPOILER_KEY);
    if (raw !== null) {
      return JSON.parse(raw);
    }
  } catch {
    // ignore
  }
  return true; // default to spoiler-free on
}

function saveSpoilerFree(value: boolean): void {
  sessionStorage.setItem(SPOILER_KEY, JSON.stringify(value));
}

export function SpoilerProvider({ children }: { children: ReactNode }) {
  const [spoilerFree, setSpoilerFree] = useState<boolean>(loadSpoilerFree);
  const [revealedMatches, setRevealedMatches] = useState<Set<string>>(loadRevealedMatches);

  useEffect(() => {
    saveSpoilerFree(spoilerFree);
  }, [spoilerFree]);

  useEffect(() => {
    saveRevealedMatches(revealedMatches);
  }, [revealedMatches]);

  const toggleSpoilerFree = useCallback(() => {
    setSpoilerFree(prev => !prev);
  }, []);

  const revealMatch = useCallback((matchId: string) => {
    setRevealedMatches(prev => {
      const next = new Set(prev);
      next.add(matchId);
      return next;
    });
  }, []);

  const hideMatch = useCallback((matchId: string) => {
    setRevealedMatches(prev => {
      const next = new Set(prev);
      next.delete(matchId);
      return next;
    });
  }, []);

  const isRevealed = useCallback((matchId: string) => {
    return revealedMatches.has(matchId);
  }, [revealedMatches]);

  return (
    <SpoilerContext.Provider
      value={{
        spoilerFree,
        revealedMatches,
        toggleSpoilerFree,
        revealMatch,
        hideMatch,
        isRevealed,
      }}
    >
      {children}
    </SpoilerContext.Provider>
  );
}

export function useSpoiler(): SpoilerContextType {
  const ctx = useContext(SpoilerContext);
  if (!ctx) {
    throw new Error('useSpoiler must be used within a SpoilerProvider');
  }
  return ctx;
}
