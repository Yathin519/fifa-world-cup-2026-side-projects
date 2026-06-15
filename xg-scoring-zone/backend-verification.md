# Backend Verification Checklist

## Status: UNVERIFIED

Backend failed to start due to missing environment variables. This document defines what must be verified before deployment.

---

## Required Environment Variables

```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-role-key
FRONTEND_URL=http://localhost:5173
PORT=3001
```

**Source:** `backend/src/db/supabase.js` (lines 3-5)

```javascript
if (!process.env.SUPABASE_URL || !process.env.SUPABASE_SERVICE_KEY) {
  throw new Error('Missing SUPABASE_URL or SUPABASE_SERVICE_KEY env vars');
}
```

**Current behavior:** Startup fails immediately if missing.

---

## Backend Startup Sequence

### Local Development
```bash
cd backend
cp .env.example .env
# Edit .env with real Supabase credentials
npm install
npm start
```

**Expected output:**
```
WC26 ScoringZone API running on :3001
```

### Production (Railway)
```bash
npm start
# Railway loads env vars from dashboard
```

---

## Health Check Endpoint

**Route:** `GET /health`

**Expected response:**
```json
{
  "status": "ok",
  "ts": 1718385600000
}
```

**Purpose:** Verify server is running and responding to requests.

**Current implementation:** `src/index.js` line 34-35

```javascript
app.get('/health', (_req, res) => res.json({ status: 'ok', ts: Date.now() }));
```

---

## Database Connection Test

### Connection Point
`src/db/supabase.js` — creates Supabase client

```javascript
export const supabase = createClient(
  process.env.SUPABASE_URL,
  process.env.SUPABASE_SERVICE_KEY
);
```

### Test Endpoint
`GET /api/nations` should return nations from database

**Expected response:**
```json
[
  {
    "name": "England",
    "code": "ENG",
    "shots": 120,
    "goals": 45,
    "xg": 42.2,
    "goals_minus_xg": 2.8
  },
  ...
]
```

**Success criteria:**
- Returns HTTP 200
- Returns array of 32 nations
- Each nation has all 6 fields

---

## Verification Checklist

### Step 1: Set Up Environment
- [ ] Create `backend/.env` file
- [ ] Add `SUPABASE_URL` from Supabase dashboard
- [ ] Add `SUPABASE_SERVICE_KEY` from Supabase dashboard  
- [ ] Verify Supabase project exists
- [ ] Verify database schema exists (run `schema.sql` in Supabase)
- [ ] Verify data was seeded (run `npm run seed`)

### Step 2: Start Backend Locally
```bash
cd backend
npm install
npm start
```

- [ ] No startup errors
- [ ] Console shows: "WC26 ScoringZone API running on :3001"
- [ ] Process doesn't crash immediately

### Step 3: Test Health Endpoint
```bash
curl http://localhost:3001/health
```

- [ ] Returns HTTP 200
- [ ] Response contains `"status":"ok"`
- [ ] Response contains timestamp

### Step 4: Test API Endpoint
```bash
curl http://localhost:3001/api/nations
```

- [ ] Returns HTTP 200
- [ ] Returns array (not empty)
- [ ] First nation has `name`, `code`, `shots`, `goals`, `xg`, `goals_minus_xg`

### Step 5: Test Database Connection
```bash
curl http://localhost:3001/api/nations/ENG/zones
```

- [ ] Returns HTTP 200
- [ ] Returns array of zones
- [ ] Each zone has `col`, `row`, `residual` fields

---

## Failure Scenarios to Test

### Missing SUPABASE_URL
**Expected:** Startup fails with error message
**Test:** Start backend without SUPABASE_URL env var
```
Error: Missing SUPABASE_URL or SUPABASE_SERVICE_KEY env vars
```

### Missing SUPABASE_SERVICE_KEY
**Expected:** Startup fails with error message
**Test:** Start backend without SUPABASE_SERVICE_KEY env var

### Invalid SUPABASE_URL
**Expected:** API calls fail with 500 error
**Test:** Set invalid URL, try to query `/api/nations`

### Database Not Seeded
**Expected:** `/api/nations` returns empty array
**Test:** Connect to Supabase but don't run seed, query endpoint

---

## Startup Log Example (Success)

```
$ npm start

> wc26-scoring-zone-api@1.0.0 start
> node src/index.js

WC26 ScoringZone API running on :3001
```

## Startup Log Example (Failure - Missing Env)

```
$ npm start

> wc26-scoring-zone-api@1.0.0 start
> node src/index.js

/path/to/backend/src/db/supabase.js:4
  throw new Error('Missing SUPABASE_URL or SUPABASE_SERVICE_KEY env vars');
  ^
Error: Missing SUPABASE_URL or SUPABASE_SERVICE_KEY env vars
```

---

## Railway Configuration

When deploying to Railway, add env vars in Railway dashboard:

| Variable | Value | Source |
|----------|-------|--------|
| `SUPABASE_URL` | `https://xxx.supabase.co` | Supabase Settings → API |
| `SUPABASE_SERVICE_KEY` | `your-key-here` | Supabase Settings → API |
| `FRONTEND_URL` | `https://wc26-scoring-zone.vercel.app` | Vercel deploy URL |
| `PORT` | `3001` | Default (Railway assigns dynamically) |

Railway will:
1. Load these env vars
2. Run `npm install`
3. Run `npm start`
4. Expect health endpoint at `/health`

---

## Success Criteria

Backend is **PASS** only when:

- ✅ Starts successfully with env vars set
- ✅ `/health` endpoint responds 200
- ✅ `/api/nations` endpoint responds 200 with data
- ✅ At least one database query succeeds
- ✅ CORS headers present in responses
- ✅ No unhandled errors in logs

Backend is **FAIL** if:

- ❌ Startup fails due to missing env vars (requires fix in deployment)
- ❌ Health endpoint returns error
- ❌ Database query fails (connection issue)
- ❌ CORS errors occur
- ❌ Unhandled exceptions in logs

---

## Next Steps

1. **Before Railway deployment:**
   - [ ] Set up Supabase project with schema
   - [ ] Run seed script (`npm run seed`)
   - [ ] Test locally with real env vars
   - [ ] Verify all 5 checks above pass

2. **During Railway deployment:**
   - [ ] Set env vars in Railway dashboard
   - [ ] Deploy from GitHub
   - [ ] Check Railway logs for startup errors
   - [ ] Test health endpoint on Railway URL

3. **After Railway deployment:**
   - [ ] Verify health endpoint at `https://railway-url/health`
   - [ ] Verify API endpoint at `https://railway-url/api/nations`
   - [ ] Connect frontend to Railway URL

**Do not proceed to deployment without completing all local verification checks.**
