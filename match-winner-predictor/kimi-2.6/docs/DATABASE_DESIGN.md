# DATABASE_DESIGN.md — Kimi 2.6

> PostgreSQL is the OLTP source of truth; ClickHouse handles OLAP (shot analytics); Redis is the
> cache/realtime layer; S3 (Object-Lock) is immutable cold storage. Predictions are treated as
> financial-grade assets: immutable, append-only, cryptographically committed.

---

## 1. Schema (normalized, OLTP — PostgreSQL)

### Reference / domain
```sql
nations(
  nation_id        uuid PRIMARY KEY,
  code             char(3) UNIQUE NOT NULL,        -- ARG, FRA
  name             text NOT NULL,
  confederation    text
);

players(
  player_id        uuid PRIMARY KEY,
  nation_id        uuid REFERENCES nations(nation_id),
  full_name        text NOT NULL,
  position         text,
  dob              date,
  external_ids     jsonb DEFAULT '{}'              -- statsbomb/espn id mapping
);

teams(                                              -- club or national
  team_id          uuid PRIMARY KEY,
  name             text NOT NULL,
  nation_id        uuid REFERENCES nations(nation_id)
);

competitions(
  competition_id   uuid PRIMARY KEY,
  name             text NOT NULL,
  season           text NOT NULL,
  UNIQUE(name, season)
);

matches(
  match_id         uuid PRIMARY KEY,
  competition_id   uuid REFERENCES competitions(competition_id),
  home_team_id     uuid REFERENCES teams(team_id),
  away_team_id     uuid REFERENCES teams(team_id),
  kickoff_at       timestamptz NOT NULL,            -- AUTHORITATIVE reveal gate
  status           text NOT NULL                    -- SCHEDULED|LIVE|FT
                   CHECK (status IN ('SCHEDULED','LIVE','FT')),
  stage            text,                             -- group/R16/QF/...
  CHECK (home_team_id <> away_team_id)
);

-- Live scores live in a SEPARATE schema/service; never joined into prediction reads.
live_scores(                                         -- schema: livescore
  match_id         uuid PRIMARY KEY REFERENCES matches(match_id),
  home_goals       smallint NOT NULL DEFAULT 0,
  away_goals       smallint NOT NULL DEFAULT 0,
  minute           smallint,
  updated_at       timestamptz NOT NULL
);
```

### Shots (high-volume → partitioned, mirrored to ClickHouse)
```sql
shots(
  shot_id          uuid,
  match_id         uuid NOT NULL REFERENCES matches(match_id),
  player_id        uuid REFERENCES players(player_id),
  team_id          uuid REFERENCES teams(team_id),
  minute           smallint,
  x                real NOT NULL,                    -- normalized pitch coords 0..1
  y                real NOT NULL,
  body_part        text,                             -- left/right/head
  situation        text,                             -- open_play/set_piece/penalty
  is_goal          boolean NOT NULL,
  xg               real,                             -- model output v_n
  xg_model_version text,                             -- reproducibility link
  created_at       timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (shot_id, created_at)
) PARTITION BY RANGE (created_at);
```

### Identity & access
```sql
users(
  user_id          uuid PRIMARY KEY,
  tenant_id        uuid NOT NULL,                    -- multi-tenancy seam from day 1
  email_enc        bytea NOT NULL,                   -- field-level encrypted (KMS)
  handle           citext UNIQUE NOT NULL,
  role             text NOT NULL DEFAULT 'user',
  created_at       timestamptz NOT NULL DEFAULT now()
);
```

### Predictions — the crown jewel (immutable commit→reveal)
```sql
predictions(
  prediction_id    uuid PRIMARY KEY,
  user_id          uuid NOT NULL REFERENCES users(user_id),
  match_id         uuid NOT NULL REFERENCES matches(match_id),
  -- COMMIT phase (before kickoff):
  commitment       bytea NOT NULL,                   -- SHA-256(payload || salt)
  scheme           text NOT NULL DEFAULT 'SHA-256',
  sealed_at        timestamptz NOT NULL DEFAULT now(),-- server-authoritative
  seal_signature   bytea NOT NULL,                   -- server HMAC/sig over commit+ts
  status           text NOT NULL DEFAULT 'SEALED'
                   CHECK (status IN ('SEALED','REVEALED','VOID')),
  -- REVEAL phase (after kickoff), filled once:
  payload          jsonb,                            -- NULL until revealed
  salt             bytea,                            -- crypto-shreddable for GDPR
  revealed_at      timestamptz,
  score            numeric(6,3),                     -- post-match accuracy score
  -- INVARIANTS:
  CONSTRAINT one_prediction_per_user_match UNIQUE (user_id, match_id),
  CONSTRAINT reveal_consistency CHECK (
     (status='SEALED'   AND payload IS NULL AND revealed_at IS NULL)
  OR (status='REVEALED' AND payload IS NOT NULL AND revealed_at IS NOT NULL)
  OR (status='VOID')
  )
);
-- Reveal must not precede kickoff: enforced in app + trigger comparing matches.kickoff_at.
```

### Event store & audit (append-only, immutable)
```sql
prediction_events(                                   -- event-sourced source of truth
  event_id         bigint GENERATED ALWAYS AS IDENTITY,
  prediction_id    uuid NOT NULL,
  event_type       text NOT NULL,                    -- Committed|Revealed|Scored|Voided
  payload          jsonb NOT NULL,
  occurred_at      timestamptz NOT NULL DEFAULT now(),
  prev_hash        bytea,                            -- hash chain → tamper-evident
  this_hash        bytea NOT NULL,
  PRIMARY KEY (event_id)
) PARTITION BY RANGE (occurred_at);
-- No UPDATE/DELETE grants on this table. Cold-archived to S3 Object-Lock (WORM).

audit_logs(
  audit_id         bigint GENERATED ALWAYS AS IDENTITY,
  actor_user_id    uuid,
  action           text NOT NULL,
  resource         text NOT NULL,
  ip               inet,
  metadata         jsonb,
  occurred_at      timestamptz NOT NULL DEFAULT now()
) PARTITION BY RANGE (occurred_at);
```

---

## 2. Relationships & constraints (key invariants)
- `predictions.UNIQUE(user_id, match_id)` → **one prediction per user per match** (anti-cheat).
- `reveal_consistency` CHECK → a prediction is never half-revealed.
- Trigger: `revealed_at >= matches.kickoff_at` → **no early reveal**, ever, at the DB layer.
- `prediction_events` hash-chain (`prev_hash → this_hash`) → tamper-evidence independent of app code.
- Live scores physically isolated in a separate schema/service → **cannot be joined** into public prediction reads.
- FKs enforce referential integrity (shots→matches→competitions, predictions→users/matches).

---

## 3. Indexing strategy
- `predictions (user_id, match_id)` unique btree (lookup + invariant).
- Partial index `predictions (match_id) WHERE status='SEALED'` → fast "who to reveal at FT."
- `predictions (status, revealed_at)` for scoring sweeps.
- `shots (match_id)` and `shots (player_id, created_at)` for player/match drill-downs (in Postgres; analytics goes to ClickHouse).
- `matches (kickoff_at)` btree → upcoming-match queries and reveal-gate checks.
- BRIN on `prediction_events.occurred_at` (append-only, time-ordered → BRIN is cheap + tiny).
- `users (handle)` unique; `audit_logs (actor_user_id, occurred_at)`.

---

## 4. Partitioning strategy
- **Time-based (RANGE on `created_at`/`occurred_at`):** `shots`, `prediction_events`, `audit_logs` partitioned monthly. Old partitions detach → archive to S3; recent stay hot. Keeps indexes small and vacuum cheap.
- **Space/entity-based for analytics:** in ClickHouse, shots are partitioned by `toYYYYMM(match_date)` and ordered by `(competition_id, match_id, player_id)` so zone/player scans prune aggressively.
- **Tenant-based (future):** `tenant_id` reserved now; enterprise tier can shard by tenant without schema change.

---

## 5. Caching strategy (Redis + in-memory)
| Data | Pattern | TTL / invalidation |
|---|---|---|
| Leaderboards | Redis **sorted sets** (`ZADD` score, `ZREVRANGE`) | updated on `PredictionScored` events |
| Hot match metadata | Redis hash, read-through | short TTL + event-based bust |
| xG inference results | Redis key `(match_id, model_version)` | immutable per version → long TTL |
| Idempotency keys | Redis SET NX with TTL | 24h |
| Rate-limit counters | Redis token-bucket | rolling window |
| WS pub-sub | Redis pub-sub channels per topic | n/a |
| Public projections (profiles, revealed cards) | CDN edge cache + Redis | bust on reveal event |
- **Never cache gated/live data on shared/public layers.** Owner-only live scores are fetched per-request with RBAC, never edge-cached.
- In-memory (per-pod) LRU for ultra-hot read-only reference data (nations, competitions).

---

## 6. Data retention & archival
- **Predictions & events:** retained indefinitely (they are the product's trust ledger), but partitioned + tiered: hot (Postgres) → warm (Postgres detached partitions) → cold (S3 Object-Lock WORM). Audit/event log is **never** deleted.
- **Shots:** hot in Postgres for current+last season; full history in ClickHouse + S3 Parquet.
- **GDPR delete:** user PII tombstoned and `salt` crypto-shredded → the committed payload becomes cryptographically unrecoverable while the hash-chain audit integrity is preserved. (Right-to-erasure honored without breaking immutability.)
- **Live scores:** short OLTP retention; rolled into match results, then pruned.
- **Backups:** Postgres PITR (WAL archiving), daily base backups, cross-region replicas; restore drills scheduled.

---

## 7. Why this design holds up
- Reveal-gating is enforced by **constraints, triggers, physical isolation, and a hash chain** — four independent layers, not just app code.
- OLTP/OLAP split means heatmaps and leaderboards never threaten prediction write-latency.
- Partitioning + tiering keeps tournament-scale shot/event volume manageable without a NoSQL detour.
- The `tenant_id` seam and event log mean Phase-5 multi-tenancy and replay are additive, not rewrites.
