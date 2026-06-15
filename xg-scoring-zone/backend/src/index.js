import express from 'express';
import { createServer } from 'http';
import { Server } from 'socket.io';
import cors from 'cors';

import { apiLimiter, heavyLimiter } from './middleware/rateLimit.js';
import nationsRouter from './routes/nations.js';
import matchesRouter from './routes/matches.js';
import searchRouter from './routes/search.js';
import metadataRouter from './routes/metadata.js';
import { initSocket } from './socket/index.js';
import { initLiveUpdater } from './cron/liveUpdater.js';

const app = express();
const httpServer = createServer(app);

const ALLOWED_ORIGINS = [
  process.env.FRONTEND_URL ?? 'http://localhost:5173',
  'https://wc26-scoring-zone.vercel.app',
];

const io = new Server(httpServer, {
  cors: { origin: ALLOWED_ORIGINS, methods: ['GET'] },
});

app.use(cors({ origin: ALLOWED_ORIGINS }));
app.use(express.json());
app.use('/api', apiLimiter);

// Health check
app.get('/health', (_req, res) => res.json({ status: 'ok', ts: Date.now() }));

// Routes
app.use('/api/nations', nationsRouter);
app.use('/api/nations/:code/zones', heavyLimiter);
app.use('/api/nations/:code/shots', heavyLimiter);
app.use('/api/matches', matchesRouter);
app.use('/api/search', searchRouter);
app.use('/api/metadata', metadataRouter);

// 404 handler
app.use((_req, res) => res.status(404).json({ error: 'Not found' }));

// Error handler
app.use((err, _req, res, _next) => {
  console.error(err);
  res.status(500).json({ error: 'Internal server error' });
});

// Wire up Socket.io and live updater
initSocket(io);
initLiveUpdater(io);

const PORT = parseInt(process.env.PORT ?? '3001');
httpServer.listen(PORT, () => {
  console.log(`WC26 ScoringZone API running on :${PORT}`);
});
