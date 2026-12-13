# SaathRide Intelligent Route-Matching Algorithm

**Important Note on Terminology:** SaathRide's matching engine is a **deterministic, explainable geospatial and temporal compatibility algorithm** backed by Amazon Location Service. It is intentionally transparent and rule-based, not opaque machine learning.

## 1. Six-Step Pipeline

### Step 1 — Candidate Filtering (Zero Table Scans)
Using DynamoDB `GSI3` (`GSI3PK = UNIV#{university_id}#DEST#{destination_id}#DATE#{departure_date}`), the engine retrieves only active (`PUBLISHED` or `GROUPED`) travel posts from the **same university**, heading to the **same destination** on the **same departure date**. Posts created by the requesting user are excluded.

### Step 2 — Road-Route Calculation
Using Amazon Location Service `CalculateRoute` (`TravelMode="Car"`, `IncludeLegGeometry=True`), road distance, duration, and route geometry (`LineString` waypoints) are calculated for both the requester and each time-compatible candidate.
- In AWS environments (`USE_MOCK_ROUTING=false`), real road geometry is retrieved from Amazon Location Service.
- In explicitly configured local/test environments (`USE_MOCK_ROUTING=true`), a deterministic great-circle + road circuity approximation is used.

### Step 3 — Route Corridor & Detour Compatibility
1. **Sampled Corridor Overlap (`route_corridor_overlap_ratio`):** Both route geometries are sampled (up to 12 waypoints excluding the final destination) and compared using a 2.5 km lateral corridor proximity threshold.
2. **Joint Detour Ratio (`detour_ratio`):** Using `CalculateRouteMatrix`, inter-origin road distances $d_{AB}$ and $d_{BA}$ are evaluated:
   $$\text{detour\_ratio} = \frac{\min(d_{AB} + d_{B \to \text{Dest}},\; d_{BA} + d_{A \to \text{Dest}})}{\max(d_{A \to \text{Dest}},\; d_{B \to \text{Dest}})}$$
3. Candidates exceeding `MAX_ROUTE_DETOUR_RATIO` (default `1.35`) or scoring below `30/100` on route compatibility are rejected.
4. **Method Provenance:** Every match explicitly returns `route_similarity_method` as `MEASURED_GEOMETRY_CORRIDOR` (when Amazon Location Service geometry is present) or `HEURISTIC_FALLBACK`.

### Step 4 — Common Pickup Point Identification
Using Amazon Location Service `CalculateRouteMatrix` (`TravelMode="Walking"`), all administrator-approved public pickup locations for the university are evaluated simultaneously from both travellers' approximate origins:
- Points exceeding `MAX_PICKUP_WALK_MINUTES` (default `25`) or `MAX_PICKUP_DISTANCE_KM` (default `6.0`) for either traveller are rejected.
- Remaining points are ranked by balancing average walking time (60%) and worst-case walking time (40%).
- If no accessible common pickup point exists, the candidate is rejected.

### Step 5 — Configurable Weighted Match Score
$$\text{Match Score} = \text{round}\big(w_{\text{route}} \cdot S_{\text{route}} + w_{\text{time}} \cdot S_{\text{time}} + w_{\text{pickup}} \cdot S_{\text{pickup}}\big)$$
Default weights (validated at startup to sum to `1.0`):
- Route compatibility: **40%** (`MATCH_WEIGHT_ROUTE=0.40`)
- Departure-window compatibility: **30%** (`MATCH_WEIGHT_TIME=0.30`)
- Common pickup accessibility: **30%** (`MATCH_WEIGHT_PICKUP=0.30`)

### Step 6 — Match Explanation
Each match returns the overall score (0–100), full `score_breakdown`, top suggested pickup point + up to 2 alternatives with walking time/distance estimates, and human-readable `match_reasons`.
