/* SaathRide Minimalist Mobile-First Client — Connected to FastAPI (/api/v1) */

const $ = (id) => document.getElementById(id);

const CAMPUS_ORIGINS = [
  { label: "Hostel Block A", lat: 20.1462, lon: 85.6688 },
  { label: "Hostel Block B", lat: 20.1478, lon: 85.6704 },
  { label: "Hostel Block C", lat: 20.1455, lon: 85.6675 },
  { label: "Hostel Block D", lat: 20.1470, lon: 85.6695 },
  { label: "Faculty Quarters East", lat: 20.1515, lon: 85.6750 },
  { label: "Campus Administrative Block", lat: 20.1495, lon: 85.6725 },
  { label: "Argul Enclave", lat: 20.1610, lon: 85.6875 },
  { label: "Cuttack North Off-Campus", lat: 20.4625, lon: 85.8830 }
];

const DESTINATIONS = {
  RAILWAY_STATION: [
    { id: "dest-rly-bbs", name: "Bhubaneswar Railway Station", lat: 20.2669, lon: 85.8435 },
    { id: "dest-rly-khordha", name: "Khordha Road Junction", lat: 20.1544, lon: 85.7027 }
  ],
  AIRPORT: [
    { id: "dest-air-bbi", name: "Biju Patnaik International Airport", lat: 20.2444, lon: 85.8178 }
  ]
};

function defaultApiBase() {
  if (["localhost", "127.0.0.1"].includes(window.location.hostname)) {
    return "http://localhost:8080";
  }
  if (window.location.protocol.startsWith("http")) {
    return window.location.origin;
  }
  return "https://saathride-api.onrender.com";
}

const appState = {
  apiBase: localStorage.getItem("saathride_api_base") || defaultApiBase(),
  token: localStorage.getItem("saathride_token") || "",
  user: null,
  destType: "RAILWAY_STATION",
  boardDestType: "",
  lastMatches: [],
  approvedPickups: [],
  adminTab: "reports"
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.remove("show"), 3000);
}

function defaultTermBreakDate() {
  return new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
}

async function apiFetch(path, options = {}) {
  const base = appState.apiBase.replace(/\/+$/, "");
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (appState.token) {
    headers["Authorization"] = `Bearer ${appState.token}`;
  }
  const resp = await fetch(`${base}${path}`, { ...options, headers });
  const text = await resp.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { message: text };
  }
  if (!resp.ok) {
    const errMsg = data?.message || data?.detail?.[0]?.msg || data?.detail || `Request failed (${resp.status})`;
    throw new Error(errMsg);
  }
  return data;
}

/* -------------------- NAVIGATION & BOTTOM SHEET -------------------- */

function showView(name) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  const target = $(`view-${name}`);
  if (target) target.classList.add("active");

  document.querySelectorAll(".desktop-nav button[data-view], .bottom-nav button[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === name);
  });

  if (name === "board" && appState.user) loadBoard();
  if (name === "groups" && appState.user) loadGroupsAndPosts();
  if (name === "trips" && appState.user) loadTripsAndReports();
  if (name === "admin" && appState.user?.role === "ADMIN") loadAdminDashboard();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function openModal(title, html) {
  $("modal-title").textContent = title;
  $("modal-body").innerHTML = html;
  $("modal").classList.remove("hidden");
}

function closeModal() {
  $("modal").classList.add("hidden");
}

/* -------------------- MINIMALIST CORRIDOR MAP -------------------- */

function updateCorridorPreview(suggestedPickup = null) {
  const { origin, dest } = getSelectedOriginAndDest();
  $("map-route-label").textContent = `${origin.label} → ${dest.name}`;

  const svg = $("corridor-svg");
  const gridLines = [];
  for (let x = 40; x < 600; x += 60) {
    gridLines.push(`<line x1="${x}" y1="0" x2="${x}" y2="230" stroke="#e0e3e7" stroke-width="1"/>`);
  }
  for (let y = 30; y < 230; y += 50) {
    gridLines.push(`<line x1="0" y1="${y}" x2="600" y2="${y}" stroke="#e0e3e7" stroke-width="1"/>`);
  }

  // Project lat/lon onto SVG viewport deterministically
  const lats = [origin.lat, dest.lat, ...(suggestedPickup ? [suggestedPickup.latitude] : [])];
  const lons = [origin.lon, dest.lon, ...(suggestedPickup ? [suggestedPickup.longitude] : [])];
  const minLat = Math.min(...lats) - 0.02;
  const maxLat = Math.max(...lats) + 0.02;
  const minLon = Math.min(...lons) - 0.02;
  const maxLon = Math.max(...lons) + 0.02;

  const px = (lon) => 90 + ((lon - minLon) / Math.max(0.001, maxLon - minLon)) * 420;
  const py = (lat) => 175 - ((lat - minLat) / Math.max(0.001, maxLat - minLat)) * 115;

  const ox = px(origin.lon);
  const oy = py(origin.lat);
  const dx = px(dest.lon);
  const dy = py(dest.lat);
  const cx = (ox + dx) / 2;
  const cy = Math.min(oy, dy) - 34;

  let pickupSvg = "";
  if (suggestedPickup) {
    const kx = px(suggestedPickup.longitude);
    const ky = py(suggestedPickup.latitude);
    pickupSvg = `
      <circle cx="${kx}" cy="${ky}" r="11" fill="#05944f" opacity="0.22"/>
      <circle cx="${kx}" cy="${ky}" r="5.5" fill="#05944f" stroke="#ffffff" stroke-width="2"/>
    `;
  }

  svg.innerHTML = `
    <rect width="600" height="230" fill="#eef0f3"/>
    ${gridLines.join("")}
    <path d="M ${ox} ${oy} Q ${cx} ${cy} ${dx} ${dy}" fill="none" stroke="#111111" stroke-width="3.5" stroke-linecap="round"/>
    <path d="M ${ox} ${oy} Q ${cx} ${cy} ${dx} ${dy}" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="6 6" opacity="0.55"/>
    ${pickupSvg}
    <circle cx="${ox}" cy="${oy}" r="7" fill="#ffffff" stroke="#000000" stroke-width="3"/>
    <rect x="${dx - 6}" y="${dy - 6}" width="12" height="12" rx="2" fill="#000000" stroke="#ffffff" stroke-width="2"/>
  `;
}

/* -------------------- HEALTH & AUTH -------------------- */

async function checkBackendHealth() {
  const pill = $("backend-status-pill");
  const textEl = pill.querySelector(".status-text");
  try {
    const health = await apiFetch("/health");
    pill.className = "status-dot-pill live";
    textEl.textContent = health.storage_backend === "sql" ? "Live" : "AWS";
  } catch {
    pill.className = "status-dot-pill offline";
    textEl.textContent = "Offline";
  }
}

async function hydrateCurrentUser() {
  const label = $("nav-auth-label");
  const adminDesktop = $("nav-admin-desktop");
  const adminMobile = $("nav-admin-mobile");

  if (!appState.token) {
    appState.user = null;
    label.textContent = "Sign in";
    adminDesktop.classList.add("hidden");
    adminMobile.classList.add("hidden");
    return;
  }
  try {
    appState.user = await apiFetch("/api/v1/users/me");
    label.textContent = appState.user.full_name.split(" ")[0];
    const isAdmin = appState.user.role === "ADMIN";
    adminDesktop.classList.toggle("hidden", !isAdmin);
    adminMobile.classList.toggle("hidden", !isAdmin);
    await loadApprovedPickups();
  } catch {
    appState.token = "";
    appState.user = null;
    localStorage.removeItem("saathride_token");
    label.textContent = "Sign in";
    adminDesktop.classList.add("hidden");
    adminMobile.classList.add("hidden");
  }
}

async function loadApprovedPickups() {
  if (!appState.user) return;
  try {
    appState.approvedPickups = await apiFetch("/api/v1/pickup-points");
  } catch {
    appState.approvedPickups = [];
  }
}

function openAuthModal() {
  if (appState.user) {
    openModal(
      "Campus account",
      `
      <div class="notice green">
        <b>${escapeHtml(appState.user.full_name)}</b><br>
        ${escapeHtml(appState.user.university_email)} · ${escapeHtml(appState.user.role)} (${escapeHtml(appState.user.verification_status)})
      </div>
      <div class="input-box" style="margin:12px 0">
        <label for="cfg-api-base">API endpoint</label>
        <input id="cfg-api-base" value="${escapeHtml(appState.apiBase)}">
      </div>
      <div class="two-col">
        <button class="btn-uber outline" onclick="saveApiBase()">Save URL</button>
        <button class="btn-uber danger" onclick="logoutUser()">Sign out</button>
      </div>
      `
    );
    return;
  }

  openModal(
    "Sign in to SaathRide",
    `
    <div class="segmented-bar">
      <button class="active" id="auth-tab-login" onclick="switchAuthTab('login')">Sign in</button>
      <button id="auth-tab-reg" onclick="switchAuthTab('register')">Create account</button>
    </div>

    <div id="auth-login-pane" class="stack-gap">
      <div class="input-box">
        <label for="login-email">University email</label>
        <input id="login-email" type="email" autocomplete="email" placeholder="student1@campus.ac.in">
      </div>
      <div class="input-box">
        <label for="login-pass">Password</label>
        <input id="login-pass" type="password" autocomplete="current-password" placeholder="Password">
      </div>
      <button class="btn-uber primary full" onclick="submitLogin()">Continue</button>

      <div class="notice">
        <b>Demo accounts</b> (password <code>SaathRideDemo#2026</code>):
        <div class="demo-pills">
          <button onclick="quickDemoLogin('student1@campus.ac.in')">Student 1</button>
          <button onclick="quickDemoLogin('student2@campus.ac.in')">Student 2</button>
          <button onclick="quickDemoLogin('faculty1@campus.ac.in')">Staff 1</button>
          <button onclick="quickDemoLogin('safety.admin@campus.ac.in')">Admin</button>
        </div>
      </div>
    </div>

    <div id="auth-reg-pane" class="stack-gap hidden">
      <div class="input-box">
        <label for="reg-name">Full name</label>
        <input id="reg-name" placeholder="Ananya Sharma">
      </div>
      <div class="input-box">
        <label for="reg-email">University email</label>
        <input id="reg-email" type="email" placeholder="name@campus.ac.in">
      </div>
      <div class="two-col">
        <div class="input-box">
          <label for="reg-pass">Password (8+ chars)</label>
          <input id="reg-pass" type="password" placeholder="Password">
        </div>
        <div class="input-box">
          <label for="reg-role">Role</label>
          <select id="reg-role"><option value="STUDENT">Student</option><option value="STAFF">Staff</option></select>
        </div>
      </div>
      <div class="input-box">
        <label for="reg-affil">Hostel or department (optional)</label>
        <input id="reg-affil" placeholder="Hostel Block A">
      </div>
      <button class="btn-uber primary full" onclick="submitRegister()">Verify &amp; create account</button>
    </div>

    <details class="optional-drawer" style="margin-top:12px">
      <summary>API connection settings</summary>
      <div class="two-col" style="margin-top:8px">
        <div class="input-box"><label for="cfg-api-base">Backend URL</label><input id="cfg-api-base" value="${escapeHtml(appState.apiBase)}"></div>
        <button class="btn-uber outline" onclick="saveApiBase()">Save</button>
      </div>
    </details>
    `
  );
}

function switchAuthTab(tab) {
  $("auth-tab-login").classList.toggle("active", tab === "login");
  $("auth-tab-reg").classList.toggle("active", tab === "register");
  $("auth-login-pane").classList.toggle("hidden", tab !== "login");
  $("auth-reg-pane").classList.toggle("hidden", tab !== "register");
}

function saveApiBase() {
  const val = $("cfg-api-base").value.trim();
  if (!val) return;
  appState.apiBase = val;
  localStorage.setItem("saathride_api_base", val);
  toast("API endpoint saved.");
  checkBackendHealth();
}

async function quickDemoLogin(email) {
  $("login-email").value = email;
  $("login-pass").value = "SaathRideDemo#2026";
  await submitLogin();
}

async function submitLogin() {
  try {
    const res = await apiFetch("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({
        university_email: $("login-email").value.trim(),
        password: $("login-pass").value
      })
    });
    appState.token = res.access_token;
    localStorage.setItem("saathride_token", res.access_token);
    await hydrateCurrentUser();
    closeModal();
    toast(`Signed in as ${res.user.full_name}`);
  } catch (err) {
    toast(err.message);
  }
}

async function submitRegister() {
  try {
    const res = await apiFetch("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: $("reg-name").value.trim(),
        university_email: $("reg-email").value.trim(),
        password: $("reg-pass").value,
        role: $("reg-role").value,
        campus_affiliation: $("reg-affil").value.trim() || null
      })
    });
    appState.token = res.access_token;
    localStorage.setItem("saathride_token", res.access_token);
    await hydrateCurrentUser();
    closeModal();
    toast(`Account verified: ${res.user.full_name}`);
  } catch (err) {
    toast(err.message);
  }
}

function logoutUser() {
  appState.token = "";
  appState.user = null;
  localStorage.removeItem("saathride_token");
  hydrateCurrentUser();
  closeModal();
  toast("Signed out");
  showView("home");
}

/* -------------------- RIDE: TRAVEL POST & MATCHING -------------------- */

function setDestType(type) {
  appState.destType = type;
  $("dest-tab-rly").classList.toggle("active", type === "RAILWAY_STATION");
  $("dest-tab-air").classList.toggle("active", type === "AIRPORT");
  const list = DESTINATIONS[type];
  $("post-dest").innerHTML = list
    .map((d, idx) => `<option value="${idx}">${escapeHtml(d.name)}</option>`)
    .join("");
  updateCorridorPreview();
}

function getSelectedOriginAndDest() {
  const origin = CAMPUS_ORIGINS[Number($("post-origin").value) || 0];
  const dest = DESTINATIONS[appState.destType][Number($("post-dest").value) || 0];
  return { origin, dest };
}

async function publishTravelPost() {
  if (!appState.user) {
    openAuthModal();
    toast("Sign in to publish a travel plan");
    return;
  }
  const { origin, dest } = getSelectedOriginAndDest();
  try {
    const post = await apiFetch("/api/v1/travel-posts", {
      method: "POST",
      body: JSON.stringify({
        origin_area: origin.label,
        origin_coordinates: { latitude: origin.lat, longitude: origin.lon },
        destination_type: appState.destType,
        destination_name: dest.name,
        destination_id: dest.id,
        destination_coordinates: { latitude: dest.lat, longitude: dest.lon },
        departure_date: $("post-date").value,
        departure_window_start: $("post-win-start").value,
        departure_window_end: $("post-win-end").value,
        approximate_number_of_travellers: Number($("post-travellers").value),
        preferred_pickup_area: $("post-pickup-pref").value.trim() || "University Main Gate",
        optional_notes: $("post-notes").value.trim() || null,
        publish_immediately: true
      })
    });
    toast("Plan published — finding route matches");
    const matchRes = await apiFetch(`/api/v1/travel-posts/${post.post_id}/matches`);
    renderMatchResults(matchRes, post.post_id);
  } catch (err) {
    toast(err.message);
  }
}

async function searchMatchesOnly() {
  if (!appState.user) {
    openAuthModal();
    toast("Sign in to preview matches");
    return;
  }
  const { origin, dest } = getSelectedOriginAndDest();
  try {
    const matchRes = await apiFetch("/api/v1/matches/search", {
      method: "POST",
      body: JSON.stringify({
        origin_area: origin.label,
        origin_coordinates: { latitude: origin.lat, longitude: origin.lon },
        destination_type: appState.destType,
        destination_id: dest.id,
        destination_name: dest.name,
        destination_coordinates: { latitude: dest.lat, longitude: dest.lon },
        departure_date: $("post-date").value,
        departure_window_start: $("post-win-start").value,
        departure_window_end: $("post-win-end").value
      })
    });
    renderMatchResults(matchRes, null);
  } catch (err) {
    toast(err.message);
  }
}

function renderMatchResults(res, sourcePostId) {
  const matches = res.matches || [];
  appState.lastMatches = matches;
  $("matches-count-pill").textContent = `${matches.length} match${matches.length === 1 ? "" : "es"}`;
  $("matches-sub").textContent = `${res.total_candidates_evaluated} post(s) checked`;

  updateCorridorPreview(matches[0]?.suggested_pickup_point || null);

  if (!matches.length) {
    $("match-results").innerHTML =
      '<div class="empty-card"><strong>No compatible matches yet</strong>Try widening your time window or check the Term-Break Board.</div>';
    return;
  }

  $("match-results").innerHTML = matches
    .map((m) => {
      const sb = m.score_breakdown;
      const pkp = m.suggested_pickup_point;
      const cta = m.active_group_id
        ? `<button class="btn-uber primary full" onclick="requestJoinFromMatch('${escapeHtml(m.active_group_id)}', '${escapeHtml(sourcePostId || "")}')">Request to join group</button>`
        : sourcePostId
          ? `<button class="btn-uber primary full" onclick="createGroupFromPost('${escapeHtml(sourcePostId)}', '${escapeHtml(pkp?.point_id || "")}')">Form group · ${escapeHtml(pkp?.name || "Main Gate")}</button>`
          : `<button class="btn-uber ghost full" onclick="publishTravelPost()">Publish plan to connect</button>`;

      return `
        <article class="match-item">
          <div class="match-head">
            <div>
              <div class="match-title">${escapeHtml(m.origin_area)} → ${escapeHtml(m.destination)}</div>
              <div class="match-sub">${escapeHtml(m.departure_date)} · ${escapeHtml(m.departure_window.start)}–${escapeHtml(m.departure_window.end)} · ${m.approximate_number_of_travellers} seat(s)</div>
            </div>
            <span class="score-pill">${m.match_score}% match</span>
          </div>

          ${pkp ? `<div class="pickup-strip"><span>Pickup: ${escapeHtml(pkp.name)}</span><span>~${pkp.estimated_walk_minutes_requester}m / ~${pkp.estimated_walk_minutes_candidate}m walk</span></div>` : ""}

          <div class="metrics-line">
            <span>Route ${Math.round(sb.route_compatibility_score)}%</span>
            <span>Time ${Math.round(sb.departure_window_score)}%</span>
            <span>Pickup ${Math.round(sb.pickup_accessibility_score)}%</span>
          </div>

          ${cta}
        </article>
      `;
    })
    .join("");
}

async function createGroupFromPost(postId, suggestedPointId) {
  try {
    const res = await apiFetch("/api/v1/groups", {
      method: "POST",
      body: JSON.stringify({
        post_id: postId,
        preferred_group_size: 4,
        proposed_pickup_point_ids: suggestedPointId ? [suggestedPointId] : []
      })
    });
    toast(`Group ${res.group_id} created`);
    showView("groups");
  } catch (err) {
    toast(err.message);
  }
}

async function requestJoinFromMatch(groupId, postId) {
  try {
    await apiFetch(`/api/v1/groups/${groupId}/join`, {
      method: "POST",
      body: JSON.stringify({
        post_id: postId || null,
        message: "Matched via SaathRide"
      })
    });
    toast("Join request sent");
    showView("groups");
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- BOARD -------------------- */

function setBoardDestChip(type, btn) {
  appState.boardDestType = type;
  document.querySelectorAll("#board-type-chips .chip").forEach((c) => c.classList.remove("active"));
  btn.classList.add("active");
  loadBoard();
}

let boardDebounce;
function debouncedLoadBoard() {
  clearTimeout(boardDebounce);
  boardDebounce = setTimeout(loadBoard, 300);
}

async function loadBoard() {
  if (!appState.user) {
    $("board-container").innerHTML = '<div class="empty-card">Sign in to view your university Term-Break Travel Board.</div>';
    return;
  }
  const params = new URLSearchParams();
  if ($("board-date").value) params.set("departure_date", $("board-date").value);
  if (appState.boardDestType) params.set("destination_type", appState.boardDestType);
  if ($("board-window").value) params.set("departure_window", $("board-window").value);
  if ($("board-dest-filter").value.trim()) params.set("destination", $("board-dest-filter").value.trim());

  try {
    const board = await apiFetch(`/api/v1/term-break-board?${params.toString()}`);
    if (!board.groups?.length) {
      $("board-container").innerHTML = '<div class="empty-card">No departures found for this date and filter.</div>';
      return;
    }

    $("board-container").innerHTML = board.groups
      .map(
        (g) => `
      <div class="board-group">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px">
          <div>
            <strong style="font-size:17px">${escapeHtml(g.destination_name)}</strong>
            <div style="font-size:12px;color:var(--muted)">${escapeHtml(g.departure_date)} · ${g.total_posts} departure(s)</div>
          </div>
          <span class="badge blue">${escapeHtml(g.destination_type === "AIRPORT" ? "Airport" : "Station")}</span>
        </div>

        ${g.time_buckets
          .map(
            (b) => `
          <div class="board-bucket">
            <div class="board-bucket-title">${escapeHtml(b.label)}</div>
            ${b.slots
              .map(
                (s) => `
              <div class="board-slot">
                <div style="display:flex;justify-content:space-between;align-items:center">
                  <strong style="font-size:14px">${escapeHtml(s.start)} – ${escapeHtml(s.end)}</strong>
                  <span class="badge">${s.post_count} post(s)</span>
                </div>
                <div class="board-posts">
                  ${s.posts
                    .map(
                      (p) => `
                    <div class="board-post">
                      <strong>${escapeHtml(p.origin_area)}</strong>
                      <span style="font-size:12px;color:var(--muted)">Pickup: ${escapeHtml(p.preferred_pickup_area)} · ${p.approximate_number_of_travellers} seat(s)</span>
                      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:4px;gap:6px">
                        <span class="badge ${p.post_status === "GROUPED" ? "amber" : "green"}">${escapeHtml(p.post_status)}</span>
                        ${
                          p.active_group_id
                            ? `<button class="btn-uber primary sm" onclick="requestJoinFromMatch('${escapeHtml(p.active_group_id)}', '')">Join</button>`
                            : `<button class="btn-uber outline sm" onclick="inspectMatchesForBoardPost('${escapeHtml(p.post_id)}')">Match</button>`
                        }
                      </div>
                    </div>`
                    )
                    .join("")}
                </div>
              </div>`
              )
              .join("")}
          </div>`
          )
          .join("")}
      </div>`
      )
      .join("");
  } catch (err) {
    $("board-container").innerHTML = `<div class="empty-card">${escapeHtml(err.message)}</div>`;
  }
}

async function inspectMatchesForBoardPost(postId) {
  try {
    const res = await apiFetch(`/api/v1/travel-posts/${postId}/matches`);
    renderMatchResults(res, null);
    showView("home");
    toast(`Found ${res.matches.length} compatible route(s)`);
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- GROUPS & PICKUPS -------------------- */

function switchGroupsTab(tab, btn) {
  document.querySelectorAll("#view-groups .segmented-bar button").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  $("groups-pane-groups").classList.toggle("hidden", tab !== "groups");
  $("groups-pane-posts").classList.toggle("hidden", tab !== "posts");
  $("groups-pane-requests").classList.toggle("hidden", tab !== "requests");
}

async function loadGroupsAndPosts() {
  if (!appState.user) return;
  try {
    const [postsPage, joinReqs, groups] = await Promise.all([
      apiFetch("/api/v1/travel-posts"),
      apiFetch("/api/v1/join-requests/my"),
      apiFetch("/api/v1/groups/my")
    ]);

    $("my-groups-list").innerHTML = groups.length
      ? groups
          .map(
            (g) => `
          <div class="list-card" style="margin-bottom:10px">
            <div class="list-card-body">
              <strong>${escapeHtml(g.destination_name)} · ${escapeHtml(g.departure_date)}</strong>
              <p>${escapeHtml(g.departure_window.start)}–${escapeHtml(g.departure_window.end)} · ${g.member_count}/${g.preferred_group_size} members · <span class="badge ${g.group_status === "CONFIRMED" ? "green" : "blue"}">${escapeHtml(g.group_status)}</span></p>
              ${g.confirmed_pickup_point ? `<p style="color:var(--green);font-weight:600">Pickup: ${escapeHtml(g.confirmed_pickup_point.name)}</p>` : ""}
            </div>
            <div class="list-card-actions">
              <button class="btn-uber primary sm" onclick="openGroupWorkspace('${escapeHtml(g.group_id)}')">Manage</button>
              ${g.group_status !== "CANCELLED" && g.group_status !== "COMPLETED" ? `<button class="btn-uber danger sm" onclick="leaveOrCancelGroup('${escapeHtml(g.group_id)}', ${g.organiser_id === appState.user.user_id})">${g.organiser_id === appState.user.user_id ? "Cancel" : "Leave"}</button>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="empty-card">No active shared ride groups yet.</div>';

    const posts = postsPage.items || [];
    $("my-posts-list").innerHTML = posts.length
      ? posts
          .map(
            (p) => `
          <div class="list-card" style="margin-bottom:10px">
            <div class="list-card-body">
              <strong>${escapeHtml(p.origin_area)} → ${escapeHtml(p.destination_name)}</strong>
              <p>${escapeHtml(p.departure_date)} · ${escapeHtml(p.departure_window_start)}–${escapeHtml(p.departure_window_end)} · <span class="badge">${escapeHtml(p.post_status)}</span></p>
            </div>
            <div class="list-card-actions">
              ${p.post_status === "PUBLISHED" ? `<button class="btn-uber primary sm" onclick="createGroupFromPost('${escapeHtml(p.post_id)}', '')">Form Group</button>` : ""}
              ${p.post_status === "PUBLISHED" ? `<button class="btn-uber danger sm" onclick="cancelPost('${escapeHtml(p.post_id)}')">Cancel</button>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="empty-card">No travel posts yet.</div>';

    $("my-join-requests-list").innerHTML = joinReqs.length
      ? joinReqs
          .map(
            (r) => `
          <div class="list-card" style="margin-bottom:10px">
            <div class="list-card-body">
              <strong>Group ${escapeHtml(r.group_id)}</strong>
              <p>Request ${escapeHtml(r.request_id)} · <span class="badge ${r.status === "ACCEPTED" ? "green" : r.status === "REJECTED" ? "red" : "amber"}">${escapeHtml(r.status)}</span></p>
            </div>
          </div>`
          )
          .join("")
      : '<div class="empty-card">No outgoing join requests yet.</div>';
  } catch (err) {
    toast(err.message);
  }
}

async function cancelPost(postId) {
  try {
    await apiFetch(`/api/v1/travel-posts/${postId}`, { method: "DELETE" });
    toast("Travel post cancelled");
    loadGroupsAndPosts();
  } catch (err) {
    toast(err.message);
  }
}

async function leaveOrCancelGroup(groupId, isOrganiser) {
  try {
    await apiFetch(`/api/v1/groups/${groupId}/${isOrganiser ? "cancel" : "leave"}`, { method: "POST" });
    toast(isOrganiser ? "Group cancelled" : "Left group");
    loadGroupsAndPosts();
  } catch (err) {
    toast(err.message);
  }
}

async function openGroupWorkspace(groupId) {
  try {
    const [group, members, proposals] = await Promise.all([
      apiFetch(`/api/v1/groups/${groupId}`),
      apiFetch(`/api/v1/groups/${groupId}/members`),
      apiFetch(`/api/v1/groups/${groupId}/pickup-proposals`)
    ]);
    const isOrganiser = group.organiser_id === appState.user.user_id;
    const joinReqs = isOrganiser ? await apiFetch(`/api/v1/groups/${groupId}/requests`) : [];

    const stages = ["FORMING", "AWAITING_PICKUP_CONFIRMATION", "CONFIRMED", "COMPLETED"];
    const stepIdx = stages.indexOf(group.group_status);
    const pickupOpts = appState.approvedPickups
      .map((p) => `<option value="${escapeHtml(p.point_id)}">${escapeHtml(p.name)}</option>`)
      .join("");
    const approvedProposal = proposals.find((p) => p.approval_status === "APPROVED");

    openModal(
      `${group.destination_name}`,
      `
      <div class="stepper">
        ${["Forming", "Pickup vote", "Confirmed", "Done"]
          .map((lbl, idx) => `<div class="step ${stepIdx >= idx ? "done" : ""}">${lbl}</div>`)
          .join("")}
      </div>
      <div class="notice">
        <b>${escapeHtml(group.departure_date)} · ${escapeHtml(group.departure_window.start)}–${escapeHtml(group.departure_window.end)}</b><br>
        Members (${members.length}/${group.preferred_group_size}): ${members.map((m) => escapeHtml(m.full_name)).join(", ")}
      </div>

      ${
        isOrganiser && joinReqs.some((r) => r.status === "PENDING")
          ? `<div style="margin:12px 0"><div class="section-label" style="margin-bottom:6px">Join requests</div>
          ${joinReqs
            .filter((r) => r.status === "PENDING")
            .map(
              (r) => `
            <div class="board-slot" style="display:flex;justify-content:space-between;align-items:center;gap:8px">
              <span style="font-size:13px">${escapeHtml(r.requester_id)}</span>
              <span style="display:flex;gap:6px">
                <button class="btn-uber primary sm" onclick="handleJoinDecision('${escapeHtml(r.request_id)}','accept','${escapeHtml(groupId)}')">Accept</button>
                <button class="btn-uber danger sm" onclick="handleJoinDecision('${escapeHtml(r.request_id)}','reject','${escapeHtml(groupId)}')">Reject</button>
              </span>
            </div>`
            )
            .join("")}</div>`
          : ""
      }

      <div style="margin:12px 0">
        <div class="section-label" style="margin-bottom:6px">Pickup consensus</div>
        ${
          proposals.length
            ? proposals
                .map(
                  (p) => `
              <div class="board-slot">
                <div style="display:flex;justify-content:space-between;align-items:center">
                  <strong style="font-size:14px">${escapeHtml(p.location_name)}</strong>
                  <span class="badge ${p.approval_status === "APPROVED" ? "green" : p.approval_status === "REJECTED" ? "red" : "amber"}">${escapeHtml(p.approval_status)}</span>
                </div>
                <div style="font-size:12px;color:var(--muted);margin-top:3px">${escapeHtml(p.approximate_address)} · ${p.approvals.length}/${group.member_count} approved</div>
                ${
                  group.group_status !== "CONFIRMED" && group.group_status !== "CANCELLED"
                    ? `<div style="display:flex;gap:8px;margin-top:8px">
                        <button class="btn-uber primary sm" onclick="voteProposal('${escapeHtml(groupId)}','${escapeHtml(p.pickup_proposal_id)}','APPROVE')">Approve</button>
                        <button class="btn-uber danger sm" onclick="voteProposal('${escapeHtml(groupId)}','${escapeHtml(p.pickup_proposal_id)}','REJECT')">Reject</button>
                       </div>`
                    : ""
                }
              </div>`
                )
                .join("")
            : '<div class="notice">No pickup proposed yet.</div>'
        }
      </div>

      ${
        group.group_status !== "CONFIRMED" && group.group_status !== "CANCELLED"
          ? `<div class="two-col" style="margin-top:10px">
              <div class="input-box"><label for="modal-pickup-select">Approved pickup</label><select id="modal-pickup-select">${pickupOpts}</select></div>
              <button class="btn-uber outline" onclick="proposePickup('${escapeHtml(groupId)}')">Propose</button>
             </div>`
          : ""
      }

      ${
        isOrganiser && approvedProposal && group.group_status !== "CONFIRMED"
          ? `<button class="btn-uber primary full" style="margin-top:12px" onclick="confirmGroupPickup('${escapeHtml(groupId)}','${escapeHtml(approvedProposal.pickup_proposal_id)}')">Confirm pickup &amp; create trip</button>`
          : ""
      }
      `
    );
  } catch (err) {
    toast(err.message);
  }
}

async function handleJoinDecision(requestId, action, groupId) {
  try {
    await apiFetch(`/api/v1/join-requests/${requestId}/${action}`, { method: "POST" });
    toast(`Request ${action}ed`);
    openGroupWorkspace(groupId);
    loadGroupsAndPosts();
  } catch (err) {
    toast(err.message);
  }
}

async function proposePickup(groupId) {
  const ptId = $("modal-pickup-select").value;
  if (!ptId) return;
  try {
    await apiFetch(`/api/v1/groups/${groupId}/pickup-proposals`, {
      method: "POST",
      body: JSON.stringify({ pickup_point_id: ptId })
    });
    toast("Pickup proposed");
    openGroupWorkspace(groupId);
  } catch (err) {
    toast(err.message);
  }
}

async function voteProposal(groupId, proposalId, vote) {
  try {
    await apiFetch(`/api/v1/groups/${groupId}/pickup-proposals/${proposalId}/vote`, {
      method: "POST",
      body: JSON.stringify({ vote })
    });
    toast(`Vote recorded: ${vote}`);
    openGroupWorkspace(groupId);
  } catch (err) {
    toast(err.message);
  }
}

async function confirmGroupPickup(groupId, proposalId) {
  try {
    const res = await apiFetch(`/api/v1/groups/${groupId}/confirm-pickup`, {
      method: "POST",
      body: JSON.stringify({ proposal_id: proposalId })
    });
    toast(`Confirmed · Trip ${res.trip.trip_id}`);
    closeModal();
    loadGroupsAndPosts();
    showView("trips");
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- ACTIVITY: TRIPS & REPORTS -------------------- */

async function loadTripsAndReports() {
  if (!appState.user) return;
  try {
    const [trips, reports] = await Promise.all([
      apiFetch("/api/v1/trips/my"),
      apiFetch("/api/v1/reports/my")
    ]);

    $("my-trips-list").innerHTML = trips.length
      ? trips
          .map(
            (t) => `
          <div class="list-card">
            <div class="list-card-body">
              <strong>${escapeHtml(t.destination.destination_name)}</strong>
              <p>${escapeHtml(t.scheduled_departure)} · ${escapeHtml(t.confirmed_pickup_point.name)}</p>
              <p><span class="badge ${t.trip_status === "COMPLETED" ? "green" : t.trip_status === "CANCELLED" ? "red" : "blue"}">${escapeHtml(t.trip_status)}</span></p>
            </div>
            <div class="list-card-actions">
              ${t.trip_status === "CONFIRMED" ? `<button class="btn-uber outline sm" onclick="tripAction('${escapeHtml(t.trip_id)}','confirm-departure')">Departed</button>` : ""}
              ${t.trip_status === "CONFIRMED" || t.trip_status === "DEPARTED" ? `<button class="btn-uber primary sm" onclick="tripAction('${escapeHtml(t.trip_id)}','complete')">Complete</button>` : ""}
              ${t.trip_status === "CONFIRMED" || t.trip_status === "SCHEDULED" ? `<button class="btn-uber danger sm" onclick="tripAction('${escapeHtml(t.trip_id)}','cancel')">Cancel</button>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="empty-card">No digital trips yet. Confirm a group pickup to create one.</div>';

    $("my-reports-list").innerHTML = reports.length
      ? reports
          .map(
            (r) => `
          <div class="list-card">
            <div class="list-card-body">
              <strong>${escapeHtml(r.category)} <span class="badge amber">${escapeHtml(r.report_status)}</span></strong>
              <p>${escapeHtml(r.description)}</p>
              ${r.resolution_summary ? `<p style="color:var(--green)"><b>Resolution:</b> ${escapeHtml(r.resolution_summary)}</p>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="empty-card">No reports submitted.</div>';
  } catch (err) {
    toast(err.message);
  }
}

async function tripAction(tripId, action) {
  try {
    await apiFetch(`/api/v1/trips/${tripId}/${action}`, { method: "POST" });
    toast("Trip updated");
    loadTripsAndReports();
  } catch (err) {
    toast(err.message);
  }
}

async function submitReport() {
  if (!appState.user) {
    openAuthModal();
    return;
  }
  const desc = $("report-description").value.trim();
  if (desc.length < 10) {
    toast("Please enter at least 10 characters");
    return;
  }
  try {
    await apiFetch("/api/v1/reports", {
      method: "POST",
      body: JSON.stringify({
        category: $("report-category").value,
        group_id: $("report-group-id").value.trim() || null,
        trip_id: $("report-trip-id").value.trim() || null,
        description: desc
      })
    });
    $("report-description").value = "";
    toast("Confidential report submitted");
    loadTripsAndReports();
  } catch (err) {
    toast(err.message);
  }
}

function showEmergencyModal() {
  openModal(
    "Emergency assistance",
    `<div class="notice warn">In an immediate emergency, dial <b>112</b> (National Emergency Number in India) or contact Campus Security.</div>
     <p style="font-size:13px;color:var(--muted)">You can also submit a confidential safety report in the Activity tab for campus administrator review.</p>`
  );
}

/* -------------------- ADMIN -------------------- */

function setAdminTab(tab, btn) {
  appState.adminTab = tab;
  document.querySelectorAll("#view-admin .segmented-bar button").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  loadAdminDashboard();
}

async function loadAdminDashboard() {
  if (!appState.user || appState.user.role !== "ADMIN") return;
  try {
    const dash = await apiFetch("/api/v1/admin/dashboard");
    $("adm-users").textContent = dash.total_users;
    $("adm-groups").textContent = dash.active_groups;
    $("adm-reports").textContent = dash.open_reports + dash.under_review_reports;
    $("adm-pickups").textContent = dash.approved_pickup_points;

    if (appState.adminTab === "reports") {
      const reports = await apiFetch("/api/v1/admin/reports");
      $("admin-tab-body").innerHTML = `<div class="table-scroll"><table>
        <thead><tr><th>ID</th><th>Category</th><th>Details</th><th>Status</th><th></th></tr></thead>
        <tbody>${reports.length ? reports.map((r) => `
          <tr>
            <td><code>${escapeHtml(r.report_id)}</code></td>
            <td>${escapeHtml(r.category)}</td>
            <td>${escapeHtml(r.description)}</td>
            <td><span class="badge amber">${escapeHtml(r.report_status)}</span></td>
            <td><button class="btn-uber primary sm" onclick="openAdminReportModal('${escapeHtml(r.report_id)}')">Review</button></td>
          </tr>`).join("") : '<tr><td colspan="5">No reports</td></tr>'}
        </tbody></table></div>`;
    } else if (appState.adminTab === "users") {
      const users = await apiFetch("/api/v1/admin/users");
      $("admin-tab-body").innerHTML = `<div class="table-scroll"><table>
        <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th></th></tr></thead>
        <tbody>${users.map((u) => `
          <tr>
            <td>${escapeHtml(u.full_name)}</td>
            <td>${escapeHtml(u.university_email)}</td>
            <td>${escapeHtml(u.role)}</td>
            <td><span class="badge ${u.verification_status === "VERIFIED" ? "green" : u.verification_status === "SUSPENDED" ? "red" : "amber"}">${escapeHtml(u.verification_status)}</span></td>
            <td style="display:flex;gap:6px">
              ${u.verification_status !== "VERIFIED" ? `<button class="btn-uber primary sm" onclick="adminVerifyUser('${escapeHtml(u.user_id)}')">Verify</button>` : ""}
              ${u.verification_status !== "SUSPENDED" && u.user_id !== appState.user.user_id ? `<button class="btn-uber danger sm" onclick="adminSuspendUser('${escapeHtml(u.user_id)}')">Suspend</button>` : ""}
            </td>
          </tr>`).join("")}
        </tbody></table></div>`;
    } else {
      const pts = await apiFetch("/api/v1/pickup-points");
      $("admin-tab-body").innerHTML = `
        <div style="margin-bottom:12px"><button class="btn-uber primary sm" onclick="openAddPickupModal()">+ Add pickup point</button></div>
        <div class="table-scroll"><table>
          <thead><tr><th>Name</th><th>Address</th><th>Category</th><th>Coordinates</th></tr></thead>
          <tbody>${pts.map((p) => `
            <tr>
              <td>${escapeHtml(p.name)}</td>
              <td>${escapeHtml(p.approximate_address)}</td>
              <td>${escapeHtml(p.category)}</td>
              <td>${p.coordinates.latitude.toFixed(4)}, ${p.coordinates.longitude.toFixed(4)}</td>
            </tr>`).join("")}
          </tbody></table></div>`;
    }
  } catch (err) {
    toast(err.message);
  }
}

function openAdminReportModal(reportId) {
  openModal(
    `Review ${reportId}`,
    `
    <div class="stack-gap">
      <div class="input-box"><label for="adm-rep-status">Status</label>
        <select id="adm-rep-status"><option value="UNDER_REVIEW">UNDER_REVIEW</option><option value="RESOLVED">RESOLVED</option><option value="DISMISSED">DISMISSED</option></select>
      </div>
      <div class="input-box"><label for="adm-rep-notes">Internal notes</label><textarea id="adm-rep-notes" rows="2"></textarea></div>
      <div class="input-box"><label for="adm-rep-summary">Resolution summary</label><textarea id="adm-rep-summary" rows="2"></textarea></div>
      <button class="btn-uber primary full" onclick="submitAdminReportUpdate('${escapeHtml(reportId)}')">Save decision</button>
    </div>`
  );
}

async function submitAdminReportUpdate(reportId) {
  try {
    await apiFetch(`/api/v1/admin/reports/${reportId}`, {
      method: "PATCH",
      body: JSON.stringify({
        report_status: $("adm-rep-status").value,
        admin_notes: $("adm-rep-notes").value.trim() || null,
        resolution_summary: $("adm-rep-summary").value.trim() || null
      })
    });
    closeModal();
    toast("Report updated");
    loadAdminDashboard();
  } catch (err) {
    toast(err.message);
  }
}

async function adminVerifyUser(userId) {
  try {
    await apiFetch(`/api/v1/admin/users/${userId}/verify`, {
      method: "POST",
      body: JSON.stringify({ reason: "Verified via admin console" })
    });
    toast("User verified");
    loadAdminDashboard();
  } catch (err) {
    toast(err.message);
  }
}

async function adminSuspendUser(userId) {
  try {
    await apiFetch(`/api/v1/admin/users/${userId}/suspend`, {
      method: "POST",
      body: JSON.stringify({ reason: "Suspended by administrator" })
    });
    toast("User suspended");
    loadAdminDashboard();
  } catch (err) {
    toast(err.message);
  }
}

function openAddPickupModal() {
  openModal(
    "New approved pickup",
    `
    <div class="stack-gap">
      <div class="input-box"><label for="new-pkp-name">Name</label><input id="new-pkp-name" placeholder="Campus Library Plaza"></div>
      <div class="input-box"><label for="new-pkp-addr">Approximate address</label><input id="new-pkp-addr" placeholder="Central Academic Zone"></div>
      <div class="two-col">
        <div class="input-box"><label for="new-pkp-lat">Latitude</label><input id="new-pkp-lat" type="number" step="0.0001" value="20.1490"></div>
        <div class="input-box"><label for="new-pkp-lon">Longitude</label><input id="new-pkp-lon" type="number" step="0.0001" value="85.6720"></div>
      </div>
      <div class="input-box"><label for="new-pkp-cat">Category</label>
        <select id="new-pkp-cat"><option value="CAMPUS_GATE">CAMPUS_GATE</option><option value="HOSTEL_HUB">HOSTEL_HUB</option><option value="TRANSIT_HUB">TRANSIT_HUB</option><option value="PUBLIC_LANDMARK">PUBLIC_LANDMARK</option></select>
      </div>
      <button class="btn-uber primary full" onclick="submitNewPickup()">Save pickup point</button>
    </div>`
  );
}

async function submitNewPickup() {
  try {
    await apiFetch("/api/v1/admin/pickup-points", {
      method: "POST",
      body: JSON.stringify({
        name: $("new-pkp-name").value.trim(),
        approximate_address: $("new-pkp-addr").value.trim(),
        coordinates: {
          latitude: Number($("new-pkp-lat").value),
          longitude: Number($("new-pkp-lon").value)
        },
        category: $("new-pkp-cat").value
      })
    });
    closeModal();
    toast("Pickup point saved");
    loadAdminDashboard();
    loadApprovedPickups();
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- INIT -------------------- */

async function init() {
  $("post-origin").innerHTML = CAMPUS_ORIGINS.map(
    (o, idx) => `<option value="${idx}">${escapeHtml(o.label)}</option>`
  ).join("");
  setDestType("RAILWAY_STATION");
  const defaultDate = defaultTermBreakDate();
  $("post-date").value = defaultDate;
  $("board-date").value = defaultDate;

  await checkBackendHealth();
  await hydrateCurrentUser();
}

init();
