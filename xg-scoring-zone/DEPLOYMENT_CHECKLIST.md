# Deployment Checklist

## Pre-Deployment (Local Testing)

### Build & Run

- [ ] `cd app && npm run build` succeeds with no errors
- [ ] `npm run dev` starts without crashing
- [ ] Browser opens without 404s
- [ ] Open DevTools console → no red errors

### Functional Testing

**Dashboard:**
- [ ] Select different nations → heatmaps load
- [ ] Analyst Summary displays text (not blank)
- [ ] Key Findings panel shows stats
- [ ] Insights panel renders (strengths/weaknesses/recommendations)
- [ ] Trend chart displays (not empty)
- [ ] Export Scout Report button appears
- [ ] Click export → file downloads

**Compare Page:**
- [ ] Navigate to /compare
- [ ] Change team 1 dropdown → heatmap updates
- [ ] Change team 2 dropdown → heatmap updates
- [ ] Comparison section shows differences
- [ ] Both heatmaps render side-by-side

**Matches Page:**
- [ ] Filter dropdown works
- [ ] Sort button works
- [ ] Match list displays

### Data Validation

- [ ] Open 3 different nations, check:
  - [ ] Goals ≤ Shots (impossible to score more than you shoot)
  - [ ] xG > 0 (expected goals positive)
  - [ ] Residual = Goals - xG (matches stat card)
  - [ ] Heatmap has colored zones (not all gray)
  - [ ] No NaN values in heatmap

- [ ] Open Scout Report for:
  - [ ] England (high residual)
  - [ ] A neutral team (residual ~0)
  - [ ] Spain (low residual)
  - [ ] Verify insights match the data (no contradictions)

- [ ] Trends page:
  - [ ] Shows exactly 5 matches (not 0, not 6)
  - [ ] Chart lines connect chronologically (no jumping)
  - [ ] Form label matches trend direction

### Mobile Testing

Use Chrome DevTools or actual phone:

- [ ] Dashboard readable on mobile
- [ ] Heatmap fits screen
- [ ] Export button accessible
- [ ] Compare page stacks vertically
- [ ] No horizontal scrolling

---

## Deployment (Step-by-Step)

### 1. GitHub Push

```bash
cd D:\WC26_extracted
git init  # if not already a repo
git add .
git commit -m "feat: full-stack WC26 ScoringZone with ML analytics"
git remote add origin https://github.com/YOUR_USERNAME/wc26-scoring-zone
git push -u origin main
```

Verify on GitHub:
- [ ] Repo is public
- [ ] README.md displays (not blank)
- [ ] ARCHITECTURE.md is there
- [ ] No large binaries (node_modules/ should be .gitignored)

### 2. Frontend → Vercel

1. Go to [vercel.com](https://vercel.com)
2. Sign in with GitHub
3. "New Project" → select your repo
4. Set root directory: `app`
5. Add environment variable:
   - `VITE_API_URL` = `http://localhost:3001` (temporary)
6. Deploy

Wait for build to complete:
- [ ] Build succeeds (green checkmark)
- [ ] Preview link works
- [ ] Dashboard loads
- [ ] No 404s in console

### 3. Backend → Railway

1. Go to [railway.app](https://railway.app)
2. "New Project" → "Deploy from GitHub repo"
3. Select your repo
4. Set root directory: `backend`
5. Add env vars:
   - `SUPABASE_URL` = your Supabase URL
   - `SUPABASE_SERVICE_KEY` = your service role key
   - `FRONTEND_URL` = your Vercel URL (from step 2)
6. Deploy

Wait for deploy:
- [ ] Build succeeds
- [ ] Service starts
- [ ] Railway assigns public URL (copy it)

### 4. Test Backend

Replace `RAILWAY_URL` with your Railway public URL:

```bash
curl https://RAILWAY_URL/health
# Should return: {"status":"ok","ts":12345}

curl https://RAILWAY_URL/api/nations
# Should return: [{"name":"England",...}, {...}, ...]
```

- [ ] Health check returns 200
- [ ] API endpoints return data (not 500 errors)
- [ ] CORS allows Vercel domain

### 5. Update Frontend

Go back to Vercel:
1. Settings → Environment Variables
2. Update `VITE_API_URL` to your Railway URL
3. Redeploy

```bash
# Or from CLI:
vercel env add VITE_API_URL https://RAILWAY_URL
vercel redeploy
```

Wait for redeploy:
- [ ] Build succeeds
- [ ] Refresh dashboard
- [ ] Scout report export still works (API now used)

### 6. Final Production Tests

On the live Vercel URL:

**Dashboard:**
- [ ] Select England
- [ ] Scroll through entire page
- [ ] Export scout report
- [ ] Refresh page → data persists

**Compare:**
- [ ] Go to /compare
- [ ] Change teams
- [ ] Heatmaps load

**Mobile:**
- [ ] Open on phone
- [ ] All pages readable

---

## Troubleshooting

### "API 500 error"

**Cause:** Backend not connected to Supabase  
**Fix:** Check Railway env vars are correct:
```bash
railway env
# Verify SUPABASE_URL and SUPABASE_SERVICE_KEY
```

### "Heatmaps are blank"

**Cause:** Zones not loading from API  
**Fix:** 
```bash
# Check if zones exist in Supabase
curl https://RAILWAY_URL/api/nations/ENG/zones
```

### "CORS error in console"

**Cause:** Frontend and backend domains don't match  
**Fix:** Update backend FRONTEND_URL env var to match Vercel URL, redeploy

### "Export button doesn't work"

**Cause:** Browser blocked download (security)  
**Fix:** Check browser console for errors, may need to whitelist domain

---

## Post-Deployment

Once all tests pass:

- [ ] Update README with live link
- [ ] Take screenshots of live dashboard
- [ ] Record 90-second demo video
- [ ] Add resume bullet point
- [ ] Update GitHub profile/LinkedIn
- [ ] Share link with friends for feedback

---

## Expected Outcome

✅ Live dashboard at `https://wc26-scoring-zone.vercel.app`  
✅ Working API at `https://your-railway-url.railway.app`  
✅ All 32 nations accessible  
✅ Heatmaps rendering  
✅ Export working  
✅ Mobile responsive  

**Timeline:** 30 min local testing + 30 min deployment + 30 min troubleshooting = **1.5 hours**

If something breaks, **that's expected.** Fix it, don't abandon the deployment.
