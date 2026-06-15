# Kimi — Hidden Prediction Platform

Predict football match results. Your prediction stays **cryptographically sealed** until you choose to reveal it after the match.

## Quick Start

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:3001
- Admin panel: http://localhost:3000/admin

## Demo Flow (5 minutes)

### 1. Create predictions on upcoming matches
1. Go to http://localhost:3000 → Sign up
2. Click **Matches** → pick any `SCHEDULED` match → **Predict**
3. Enter scoreline + first scorer → Submit
4. See the prediction hash — **proof it was made before kickoff**

### 2. Simulate kickoff (automatic)
The backend runs a lock job every 30 seconds. Once a match's kickoff time passes, all DRAFT predictions for it become LOCKED automatically.

For instant testing: go to **/admin**, click **"Create Demo Match"** (kicks off in 90 seconds), predict on it, then wait.

### 3. Complete the match
Go to **/admin** → select your match → set the score → **Mark as Completed**.

### 4. Reveal & score
Go to **My Predictions** → your prediction shows a **"Reveal Prediction"** button.
Click it to:
- Make your prediction public
- Verify the SHA-256 hash proves it wasn't modified
- Collect points and climb the leaderboard

## Scoring

| Outcome | Points |
|---------|--------|
| Correct result (W/D/L) | +3 |
| Correct exact scoreline | +2 |
| Correct first scorer | +5 |

## Prediction States

```
DRAFT → (kickoff) → LOCKED → (match ends + user clicks) → SCORED → ARCHIVED
```

- **DRAFT**: editable, private
- **LOCKED**: frozen at kickoff — no edits possible
- **SCORED**: revealed, scored, public

## Cryptographic Verification

Every prediction is sealed as:

```
SHA-256(canonical_json | salt)
```

After reveal, the `/api/predictions/:id/verify` endpoint lets anyone independently confirm the prediction was not modified after kickoff.

```bash
curl http://localhost:3001/api/predictions/{id}/verify
```

Returns `{ verified: true, hash, computed_hash, salt, payload }`.

## API Reference

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/register` | No | Sign up |
| POST | `/api/auth/login` | No | Login |
| GET | `/api/matches` | No | List matches |
| POST | `/api/predictions` | Yes | Create prediction |
| GET | `/api/predictions` | Yes | My predictions |
| PATCH | `/api/predictions/:id` | Yes | Edit (DRAFT only) |
| POST | `/api/predictions/:id/reveal` | Yes | Reveal prediction |
| GET | `/api/predictions/:id/verify` | No | Verify hash |
| GET | `/api/leaderboard` | No | Global leaderboard |
| POST | `/api/admin/matches/:id/complete` | Admin key | Set match result |
| POST | `/api/admin/matches/demo` | Admin key | Create demo match |

## Railway Deployment

1. Create a Railway project
2. Add a PostgreSQL service
3. Deploy the backend service with env vars:
   - `DATABASE_URL` from Railway's Postgres
   - `JWT_SECRET` (long random string)
   - `ADMIN_KEY` (your choice)
4. Deploy the frontend service with:
   - `NEXT_PUBLIC_API_URL` = your backend Railway URL
