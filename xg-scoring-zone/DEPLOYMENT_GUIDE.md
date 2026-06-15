# Deployment Guide: Production-Quality First

## Philosophy

Don't aim for "deployed in 3 hours."

Aim for **"deployed correctly"** — which may take 6+ hours.

Every error you encounter (CORS, env vars, build failures, API mismatches) is an engineering problem you're solving. These are valuable.

---

## Phase 1: Build Verification (Local)

### Step 1: Clean Build

```bash
cd app
npm run build
```

**Expected:** Builds with zero errors.

**If it fails:** Fix every error before proceeding. Don't skip this.

```bash
npm run lint
```

**Expected:** Zero warnings in production code.

**Common issues:**
- Unused imports
- Type errors in TypeScript
- Missing dependencies

Fix everything.

### Step 2: Dev Server Test

```bash
npm run dev
```

Open http://localhost:5173

**Checklist:**
- [ ] Page loads without 404
- [ ] Navigation works (Dashboard → Compare → Matches)
- [ ] No red errors in DevTools console
- [ ] Heatmap renders
- [ ] Click export button (file downloads)

If anything fails → **Debug locally first, don't deploy broken code.**

---

## Phase 2: Frontend Deployment (Vercel)

### Why Frontend First?

If the frontend works but backend fails, you know the issue is backend.  
If both fail at once, you can't isolate the problem.

### Deploy

1. Push to GitHub
   ```bash
   git add .
   git commit -m "feat: production-ready build"
   git push origin main
   ```

2. Go to [vercel.com](https://vercel.com)
3. Import repo
4. Set root directory: `app`
5. **Don't add backend env vars yet**
6. Deploy

### Test Frontend in Production

Once Vercel finishes:

1. Open the live URL (e.g., `https://wc26-scoring-zone.vercel.app`)
2. Fill in this QA table:

| Feature | Pass/Fail | Notes |
|---------|-----------|-------|
| Page loads | | No 404, no blank screen |
| Dashboard loads | | Shows England by default |
| Navbar renders | | Dashboard, Compare, Matches links visible |
| Heatmap displays | | Colored zones visible, not blank |
| Select nation | | Clicking different nations updates display |
| Mobile layout | | Open on phone—readable? |

**If anything fails at this stage:**
- Check Vercel build logs
- Look for 404 on assets
- Verify environment variables

**Expected outcome:** Frontend works perfectly, but API calls fail (because backend isn't deployed yet). That's fine and expected.

---

## Phase 3: Backend Deployment (Railway)

### Deploy Backend

1. Go to [railway.app](https://railway.app)
2. New Project → Deploy from GitHub
3. Select repo
4. Set root directory: `backend`
5. Add environment variables:
   ```
   SUPABASE_URL=https://xxx.supabase.co
   SUPABASE_SERVICE_KEY=xxx
   FRONTEND_URL=https://wc26-scoring-zone.vercel.app
   ```
6. Deploy

### Test Backend Independently

Once Railway deploys, test the API directly:

```bash
RAILWAY_URL="https://your-railway-url.railway.app"

# Health check
curl $RAILWAY_URL/health

# Get nations
curl $RAILWAY_URL/api/nations

# Get England data
curl $RAILWAY_URL/api/nations/ENG/zones
```

**Expected responses:**
- `/health` → `{"status":"ok","ts":...}`
- `/api/nations` → Array of 32 nation objects
- `/api/nations/ENG/zones` → Array of zone objects

**If any fail:**
- Check Railway logs for errors
- Verify Supabase credentials are correct
- Check that database was seeded (`npm run seed`)

---

## Phase 4: Connect Frontend to Backend

### Update Frontend Env Var

1. Go back to Vercel project
2. Settings → Environment Variables
3. Change `VITE_API_URL`:
   ```
   From: http://localhost:3001
   To:   https://your-railway-url.railway.app
   ```
4. Click "Save and Redeploy"

Wait for redeploy (5-10 min).

### Test Integration

Go to live Vercel URL:

| Feature | Pass/Fail | Notes |
|---------|-----------|-------|
| Dashboard loads | | Real data from API |
| Heatmap shows correct zones | | Colors match calculation |
| Analyst Summary renders | | Shows text insights |
| Key Findings populates | | Shows best/worst nation |
| Trend chart displays | | Last 5 matches visible |
| **Compare page works** | | Select two teams, heatmaps load |
| **Scout report exports** | | Click button, file downloads |
| Mobile works | | Scroll on phone, readable |

If API calls fail at this point:

**Common issues:**

| Error | Cause | Fix |
|-------|-------|-----|
| 404 on API | Wrong Railway URL | Copy exact URL from Railway |
| CORS error | Blocked request | Update `FRONTEND_URL` in Railway env var, redeploy |
| 500 error | Database query failed | Check Railway logs, verify Supabase connection |
| Blank heatmap | No zone data | Verify `npm run seed` completed successfully |

---

## Phase 5: Production QA

Fill in this table with actual test results:

### Dashboard
| Test | Pass/Fail | Notes |
|------|-----------|-------|
| Select England | | Heatmap updates |
| Select Spain | | Different heatmap loads |
| Scroll to Analyst Summary | | Text visible, not blank |
| Scroll to Key Findings | | Shows global stats |
| Scroll to Trends | | Chart displays 5 matches |
| Scroll to Insights | | Strengths/weaknesses listed |
| Click Export button | | Scout report downloads |
| Refresh page | | Data persists |

### Compare Page
| Test | Pass/Fail | Notes |
|------|-----------|-------|
| Navigate to /compare | | Page loads |
| Change team 1 dropdown | | Heatmap 1 updates |
| Change team 2 dropdown | | Heatmap 2 updates |
| Scroll down | | Comparison section visible |
| Read comparison | | Makes logical sense |
| Mobile layout | | Stacks vertically |

### Matches Page
| Test | Pass/Fail | Notes |
|------|-----------|-------|
| Navigate to /matches | | Page loads |
| Filter by competition | | List updates |
| Sort matches | | Order changes |
| Scroll on mobile | | Readable |

### Mobile (on real phone or DevTools)
| Test | Pass/Fail | Notes |
|------|-----------|-------|
| Dashboard readable | | Text size OK |
| Heatmap fits screen | | Not zoomed in |
| Export button visible | | Can reach and click |
| Compare stacks vertically | | Not side-by-side |
| No horizontal scroll | | All content visible |

---

## When Things Break

This is normal. Expect:
- CORS errors (fix Railway `FRONTEND_URL`)
- 404 on assets (check Vercel build output)
- API 500 errors (check Railway logs)
- Empty data (check if seeding completed)

**Every error you fix teaches you something valuable.**

**Time estimates:**
- Clean build: 10 min
- Frontend deployment: 15 min
- Backend deployment: 15 min
- Integration: 20 min
- QA & debugging: 30-120 min (varies)

**Total: 1.5 - 3 hours if smooth. 4-6 hours if you hit issues.**

That's all normal.

---

## After All Tests Pass

1. **Document what broke and how you fixed it**
   - This is gold for interviews
   - "I deployed to Vercel + Railway and debugged a CORS issue by..."

2. **Screenshot the live app**
   - Dashboard
   - Compare page
   - Scout report

3. **Record 90-second demo**
   - Use live URL, not local

4. **Update README**
   - Add "Live Demo" link
   - Add screenshots
   - Add demo GIF

5. **Update resume**
   - Use the bullet point provided
   - Mention that you deployed it

---

## Success Criteria

✅ **Frontend live and functional**  
✅ **Backend live and responding**  
✅ **All 32 nations load with correct data**  
✅ **Heatmaps render for every nation**  
✅ **Scout reports export without errors**  
✅ **Mobile layout responsive**  
✅ **Compare page functional**  
✅ **Trends display correctly**  

When all of these pass → **You're done.**

