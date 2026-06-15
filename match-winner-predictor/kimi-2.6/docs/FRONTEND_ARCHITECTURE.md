# FRONTEND_ARCHITECTURE.md — Kimi 2.6

> Next.js (App Router) + TypeScript for web, React Native (Expo) for mobile, sharing domain types
> and logic. The frontend's hardest jobs are (1) rendering dense football visualizations fast and
> (2) honoring reveal-gating in the UI so gated data is never even shipped to unauthorized clients.

---

## 1. Application structure & routing
```
app/
  (public)/
    page.tsx                  # landing
    leaderboard/[tid]/        # public, reveal-gated
    p/[shareId]/              # shared revealed prediction card
  (auth)/
    login/  signup/
  (app)/                      # authenticated shell
    dashboard/                # personal hub
    matches/[matchId]/
      predict/                # commit a sealed prediction
      reveal/                 # reveal after kickoff
      xg/                     # xG heatmap + shot map
    players/[playerId]/       # finishing analysis
    analytics/                # zone/historical deep dives
    sim/[tournamentId]/       # tournament simulation
  api/                        # route handlers / BFF edges
```
- **App Router + React Server Components**: heavy payloads (SHAP arrays, shot lists) render on the server; the client bundle stays lean.
- **Route groups** separate public / auth / app shells with different layouts and auth guards.
- Server-side auth guard on `(app)/*`; gated routes additionally re-check ownership server-side.

## 2. Page hierarchy & navigation
- **Primary nav:** Dashboard · Matches · Players · Analytics · Leaderboards · Simulations.
- **Match detail** is the hub: Predict / Reveal / xG tabs, status-aware (SCHEDULED → LIVE → FT).
- **Reveal-aware navigation:** UI never offers "reveal" before kickoff; never renders live-score widgets to non-owners.

## 3. Component architecture
- **Reveal-gated components:** a `<Gated owner reveal>` wrapper that renders the sealed/placeholder state by default and only mounts the revealed payload when the server has authorized it. Gated data is **fetched server-side with RBAC** — it is *not* sent to the client and hidden with CSS (which would leak via devtools).
- **Visualization components:** pitch heatmap, shot map, SHAP waterfall, calibration/reliability diagram, zone grid — built on **D3 + Canvas/WebGL** for thousands of shot points, with SVG only for low-cardinality charts.
- **Real-time components:** live-reveal feed, leaderboard ticker — subscribe to filtered WS topics.
- Design-system primitives (buttons, cards, tabs) in a shared package consumed by web + mobile.

## 4. State management
- **Server state:** **TanStack Query** (caching, background refetch, optimistic commit UX). The commit action is optimistic with idempotency-key retry.
- **Client/UI state:** lightweight store (Zustand) for ephemeral UI; no global Redux sprawl.
- **Realtime sync:** WS events patch the Query cache (e.g., a reveal event invalidates the relevant queries) → one consistent cache, no dueling state trees.
- **Cryptographic UX:** salt generated client-side, commitment computed locally (or server-assisted), salt stored encrypted in the user's vault so reveal "just works" without the user managing secrets.

## 5. Real-time systems
- **WebSocket (WSS)** primary, subscribing to `match:{id}`, `user:{id}`, `leaderboard:{tid}` — all server-side RBAC-filtered.
- **SSE / long-poll fallback** for restrictive networks; the client auto-negotiates transport.
- **Offline support:** service worker caches shell + last-known public data; queued commits replay on reconnect (with server timestamp authority, so a queued commit can't backdate past kickoff).
- **Reconnection:** exponential backoff + resume-from-cursor so no reveal/leaderboard event is missed.

## 6. Mobile responsiveness
- Web is responsive-first (fluid pitch viz, touch-friendly tabs); React Native app reuses domain logic + types and shares the design system.
- Visualizations degrade gracefully: full WebGL heatmap on desktop, simplified zone-grid on small screens.
- Native push for "match kicking off / reveal available."

## 7. Performance optimization
- **Code splitting + lazy loading:** viz libraries (D3/WebGL) and the simulation view are dynamically imported so the landing/dashboard stay light.
- **RSC streaming + Suspense:** above-the-fold renders before heavy shot data resolves.
- **Visualization rendering:** Canvas/WebGL for high-cardinality shot maps; virtualization for long leaderboards/shot lists; memoized selectors; offscreen/worker computation for SHAP layout.
- **Asset/data:** edge CDN for public projections; image/font optimization; HTTP caching aligned with the DB caching strategy (public-cacheable vs never-cache-gated).
- **Budgets:** enforced bundle-size and Core Web Vitals budgets in CI; Lighthouse gates on PRs.

## 8. Security at the edge (frontend's share of reveal-gating)
- Gated/live data is **never serialized to unauthorized clients** — enforced server-side, not hidden client-side.
- JWT in httpOnly cookies; CSRF protection on mutations; CSP locked down.
- Share links render only the **already-revealed** payload; sealed content is never exposed in shareable HTML.
