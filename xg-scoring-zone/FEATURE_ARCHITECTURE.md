# Feature Architecture — Phase 1-3 Upgrades

## Current State

```
App.tsx
├── Dashboard.tsx
│   ├── getNationByCode() → Nation
│   ├── getZonesForNation() → Zone[]
│   ├── getShotsForNation() → Shot[]
│   └── Render: Header + Heatmap + PlayerCards
├── Matches.tsx
│   └── Render: Match list
└── Home.tsx
    └── Auto-redirect
```

**Data flow:** Static JSON → components → UI

---

## Phase 1: Auto Insights Engine

### New Files

**`src/lib/insights.ts`** (✅ DONE)
```typescript
export interface Insight {
  strengths: string[]
  weaknesses: string[]
  recommendations: string[]
  bestZone: { zone, residual }
  worstZone: { zone, residual }
  summary: string
}

export function generateInsights(nation, zones, shots): Insight
```

**`src/components/InsightsPanel.tsx`** (✅ DONE)
```typescript
// Display strengths/weaknesses/recommendations in colored cards
```

### Integration Point

**`src/pages/Dashboard.tsx`** (MODIFY)
```typescript
const insight = generateInsights(nation, zones, shots)
return (
  <>
    <Header />
    <InsightsPanel insight={insight} />  // NEW
    <Heatmap />
    <Players />
  </>
)
```

### Data Flow
```
Nation + Zones + Shots
    ↓
generateInsights()
    ↓
Insight object
    ↓
InsightsPanel renders
```

---

## Phase 2: Key Findings Panel (Global)

### New Files

**`src/components/KeyFindings.tsx`**
```typescript
interface Props {
  nations: Nation[]
}

// Shows:
// - Best finishing nation (+X xG)
// - Worst finishing nation (-X xG)
// - Best zone overall
// - Worst zone overall
// - Recent trend highlights
```

### Integration Point

Add to **`src/pages/Dashboard.tsx`** (below header)
```typescript
<KeyFindings nations={allNations} />  // NEW
```

Or create a new page **`src/pages/Analytics.tsx`** for global view.

---

## Phase 3: Team Comparison

### New Page

**`src/pages/Compare.tsx`**
```typescript
const [team1Code, setTeam1Code] = useState('')
const [team2Code, setTeam2Code] = useState('')

return (
  <div className="grid grid-cols-2 gap-4">
    <ComparisonCard nation={team1} />
    <ComparisonCard nation={team2} />
  </div>
)
```

### New Component

**`src/components/ComparisonCard.tsx`**
```typescript
// Side-by-side display:
// - Stats cards (goals, xG, residual)
// - Heatmap
// - Key strengths
// - Key weaknesses
```

### New Route

**`src/App.tsx`** (MODIFY)
```typescript
<Route path="/compare" element={<Compare />} />
```

---

## Phase 4: Trend Analysis

### New Files

**`src/lib/trends.ts`**
```typescript
interface Trend {
  goalsPerMatch: number[]
  xgPerMatch: number[]
  residualPerMatch: number[]
  form: 'improving' | 'stable' | 'declining'
}

export function calculateTrends(matches, nation): Trend
```

**`src/components/TrendChart.tsx`**
```typescript
// Recharts LineChart showing:
// - Goals trend
// - xG trend
// - Residual trend
// - Form label (improving/stable/declining)
```

### Integration Point

Add to **`Dashboard.tsx`** (new section)
```typescript
const trends = calculateTrends(allMatches, nation)
return (
  <>
    <Header />
    <InsightsPanel />
    <TrendChart trends={trends} />  // NEW
    <Heatmap />
    <Players />
  </>
)
```

---

## Complete Updated Architecture

```
src/
├── pages/
│   ├── Home.tsx                 (unchanged)
│   ├── Dashboard.tsx            (MODIFIED - add InsightsPanel, TrendChart)
│   ├── Matches.tsx              (unchanged)
│   ├── Compare.tsx              (NEW)
│   └── Analytics.tsx            (NEW - optional: global insights)
│
├── components/
│   ├── InsightsPanel.tsx        (✅ NEW - displays analysis)
│   ├── KeyFindings.tsx          (NEW - global stats)
│   ├── ComparisonCard.tsx       (NEW - compare two nations)
│   ├── TrendChart.tsx           (NEW - trend visualization)
│   ├── NationPicker.tsx         (unchanged)
│   ├── Pitch.tsx                (unchanged)
│   ├── ZoneGrid.tsx             (unchanged)
│   ├── ShotMap.tsx              (unchanged)
│   ├── MatchCard.tsx            (unchanged)
│   ├── Layout.tsx               (unchanged)
│   └── Navbar.tsx               (MODIFY - add /compare link)
│
└── lib/
    ├── data.ts                  (unchanged)
    ├── api.ts                   (unchanged)
    ├── insights.ts              (✅ NEW - generate analysis)
    ├── trends.ts                (NEW - calculate trends)
    └── flags.ts                 (unchanged)
```

---

## Data Dependencies

### Phase 1 (Insights)
- **Input:** `Nation`, `Zone[]`, `Shot[]`
- **Output:** `Insight` object
- **No new API calls needed**
- **No external data needed**

### Phase 2 (Key Findings)
- **Input:** `Nation[]`
- **Output:** Global stats
- **No new API calls needed**

### Phase 3 (Comparison)
- **Input:** `Nation[]`, `Zone[]`
- **Output:** Side-by-side viz
- **No new API calls needed**

### Phase 4 (Trends)
- **Input:** `Match[]`, `Nation`
- **Output:** `Trend` object
- **No new API calls needed**

---

## Implementation Order

1. ✅ **Insights.ts** (utility function)
2. ✅ **InsightsPanel.tsx** (display component)
3. **Modify Dashboard.tsx** — add InsightsPanel
4. **KeyFindings.tsx** — global stats panel
5. **Trends.ts** — trend calculation
6. **TrendChart.tsx** — trend visualization
7. **Modify Dashboard.tsx** — add TrendChart
8. **Compare.tsx** — new page
9. **ComparisonCard.tsx** — compare display
10. **Modify App.tsx** — add /compare route
11. **Modify Navbar.tsx** — add compare link

---

## Why This Architecture?

✅ **Modular** — each file has one job
✅ **No new dependencies** — uses existing data
✅ **No API changes** — purely frontend enrichment
✅ **Reusable** — insights can be used anywhere
✅ **Scalable** — easy to add more analysis later
✅ **Fast to build** — minimal moving parts

---

## What Each Phase Adds to Portfolio Value

| Phase | Feature | Impact | Time |
|-------|---------|--------|------|
| 1 | Auto Insights | "Data → Wisdom" shift | 1-2 hrs |
| 2 | Key Findings | Global perspective | 1 hr |
| 3 | Comparison | Professional tool feel | 2 hrs |
| 4 | Trends | Predictive thinking | 2 hrs |

**Total: ~6 hours → transforms from "dashboard" to "analytics platform"**

---

## Should We Build All 4?

**If you have 1 weekend:** Phases 1-2 (insights + key findings)

**If you have 2 days:** Phases 1-3 (add comparison)

**If you have 3 days:** All 4 phases

Each phase is independently useful. You can stop after Phase 1 and still have a massive improvement.

---

## Questions Before Building?

1. Should Key Findings be a new page or inline on Dashboard?
2. For Trends, should we assume "last 5 matches" or make it configurable?
3. Want to add a /compare link to Navbar immediately?
4. Should comparison show side-by-side heatmaps or just stats?

