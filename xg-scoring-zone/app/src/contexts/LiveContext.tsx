import { createContext, useContext, useEffect, useState, useRef, type ReactNode } from 'react';
import { io, type Socket } from 'socket.io-client';
import type { LiveMatch } from '@/lib/api';

interface LiveContextValue {
  liveMatches: LiveMatch[];
  connected: boolean;
  lastUpdated: number | null;
}

const LiveContext = createContext<LiveContextValue>({
  liveMatches: [],
  connected: false,
  lastUpdated: null,
});

export function LiveProvider({ children }: { children: ReactNode }) {
  const [liveMatches, setLiveMatches] = useState<LiveMatch[]>([]);
  const [connected, setConnected] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);
  const socketRef = useRef<Socket | null>(null);

  useEffect(() => {
    const socket = io(import.meta.env.VITE_API_URL ?? 'http://localhost:3001', {
      transports: ['websocket', 'polling'],
    });
    socketRef.current = socket;

    socket.on('connect', () => setConnected(true));
    socket.on('disconnect', () => setConnected(false));
    socket.on('live_update', ({ matches, timestamp }: { matches: LiveMatch[]; timestamp: number }) => {
      setLiveMatches(matches);
      setLastUpdated(timestamp);
    });

    return () => { socket.disconnect(); };
  }, []);

  return (
    <LiveContext.Provider value={{ liveMatches, connected, lastUpdated }}>
      {children}
    </LiveContext.Provider>
  );
}

export const useLive = () => useContext(LiveContext);
