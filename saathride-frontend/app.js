/* SaathRide Frontend Application — Connected to FastAPI Backend (/api/v1) */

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
  setTimeout(() => el.classList.remove("show"), 3000);
}

function defaultTermBreakDate() {
  const d = new Date(Date.now() + 7 * 86400000);
  return d.toISOString().slice(0, 10);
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
  let data = null;
  const text = await resp.text();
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

/* -------------------- NAVIGATION & MODAL -------------------- */

function showView(name) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  const target = $(`view-${name}`);
  if (target) target.classList.add("active");
  document.querySelectorAll(".nav button[data-view]").forEach((b) => {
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

/* -------------------- HEALTH & AUTH -------------------- */

async function checkBackendHealth() {
  const pill = $("backend-status-pill");
  try {
    const health = await apiFetch("/health");
    pill.textContent = `● ${health.storage_backend.toUpperCase()} LIVE`;
    pill.className = "pill green";
  } catch {
    pill.textContent = "● OFFLINE";
    pill.className = "pill red";
  }
}

async function hydrateCurrentUser() {
  const authBtn = $("nav-auth-btn");
  const adminBtn = $("nav-admin-btn");
  if (!appState.token) {
    appState.user = null;
    authBtn.textContent = "Sign in";
    adminBtn.classList.add("hidden");
    return;
  }
  try {
    appState.user = await apiFetch("/api/v1/users/me");
    authBtn.textContent = `${appState.user.full_name.split(" ")[0]} (${appState.user.role})`;
    adminBtn.classList.toggle("hidden", appState.user.role !== "ADMIN");
    await loadApprovedPickups();
  } catch {
    appState.token = "";
    appState.user = null;
    localStorage.removeItem("saathride_token");
    authBtn.textContent = "Sign in";
    adminBtn.classList.add("hidden");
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
      "Campus Account",
      `
      <div class="notice success">
        Signed in as <b>${escapeHtml(appState.user.full_name)}</b> (${escapeHtml(appState.user.university_email)})
      </div>
      <p class="muted">Role: <b>${escapeHtml(appState.user.role)}</b> · University: <b>${escapeHtml(appState.user.university_id)}</b> · Status: <b>${escapeHtml(appState.user.verification_status)}</b></p>
      <div class="field" style="margin-top:14px">
        <label>Backend API Base URL</label>
        <input id="cfg-api-base" value="${escapeHtml(appState.apiBase)}">
      </div>
      <div class="btn-row">
        <button class="btn outline" onclick="saveApiBase()">Save API URL</button>
        <button class="btn danger" onclick="logoutUser()">Sign out</button>
      </div>
      `
    );
    return;
  }

  openModal(
    "Campus Sign In / Register",
    `
    <div class="tabs">
      <button class="active" id="auth-tab-login" onclick="switchAuthTab('login')">Sign In</button>
      <button id="auth-tab-reg" onclick="switchAuthTab('register')">Register</button>
    </div>

    <div id="auth-login-pane">
      <div class="field"><label>University Email</label><input id="login-email" type="email" placeholder="student1@campus.ac.in"></div>
      <div class="field"><label>Password</label><input id="login-pass" type="password" placeholder="Password"></div>
      <button class="btn primary full" onclick="submitLogin()">Sign In →</button>
      <div class="notice" style="margin-top:12px">
        <b>Quick Demo Accounts</b> (when backend seeded with <code>AUTO_SEED_DEMO=true</code>, password <code>SaathRideDemo#2026</code>):
        <div class="demo-pills">
          <button onclick="quickDemoLogin('student1@campus.ac.in')">Student 1</button>
          <button onclick="quickDemoLogin('student2@campus.ac.in')">Student 2</button>
          <button onclick="quickDemoLogin('faculty1@campus.ac.in')">Staff 1</button>
          <button onclick="quickDemoLogin('safety.admin@campus.ac.in')">Admin</button>
        </div>
      </div>
    </div>

    <div id="auth-reg-pane" class="hidden">
      <div class="field"><label>Full Name</label><input id="reg-name" placeholder="e.g. Ananya Sharma"></div>
      <div class="field"><label>University Email</label><input id="reg-email" type="email" placeholder="name@campus.ac.in"></div>
      <div class="field-grid">
        <div class="field"><label>Password (min 8)</label><input id="reg-pass" type="password" placeholder="Strong password"></div>
        <div class="field"><label>Campus Role</label>
          <select id="reg-role"><option value="STUDENT">Student</option><option value="STAFF">Staff / Faculty</option></select>
        </div>
      </div>
      <div class="field"><label>Hostel / Department (Optional)</label><input id="reg-affil" placeholder="e.g. Hostel Block A"></div>
      <button class="btn primary full" onclick="submitRegister()">Create Campus Account →</button>
    </div>

    <div class="field" style="margin-top:16px;padding-top:12px;border-top:1px solid var(--line)">
      <label>Backend API Base URL</label>
      <div class="btn-row">
        <input id="cfg-api-base" style="flex:1" value="${escapeHtml(appState.apiBase)}">
        <button class="btn outline" onclick="saveApiBase()">Save</button>
      </div>
    </div>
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
  toast("API URL updated.");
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
    toast(`Welcome back, ${res.user.full_name}!`);
    loadBoard();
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
    toast(`Account verified & signed in: ${res.user.full_name}`);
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
  toast("Signed out.");
  showView("home");
}

/* -------------------- HOME: TRAVEL POST & MATCHING -------------------- */

function setDestType(type) {
  appState.destType = type;
  $("dest-tab-rly").classList.toggle("active", type === "RAILWAY_STATION");
  $("dest-tab-air").classList.toggle("active", type === "AIRPORT");
  const list = DESTINATIONS[type];
  $("post-dest").innerHTML = list
    .map((d, idx) => `<option value="${idx}">${escapeHtml(d.name)}</option>`)
    .join("");
}

function getSelectedOriginAndDest() {
  const origin = CAMPUS_ORIGINS[Number($("post-origin").value) || 0];
  const dest = DESTINATIONS[appState.destType][Number($("post-dest").value) || 0];
  return { origin, dest };
}

async function publishTravelPost() {
  if (!appState.user) {
    openAuthModal();
    toast("Please sign in first.");
    return;
  }
  const { origin, dest } = getSelectedOriginAndDest();
  const payload = {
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
  };

  try {
    const post = await apiFetch("/api/v1/travel-posts", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    toast("Travel post published! Finding compatible routes...");
    const matchRes = await apiFetch(`/api/v1/travel-posts/${post.post_id}/matches`);
    renderMatchResults(matchRes, post.post_id);
  } catch (err) {
    toast(err.message);
  }
}

async function searchMatchesOnly() {
  if (!appState.user) {
    openAuthModal();
    toast("Please sign in first.");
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
  $("matches-count-pill").textContent = `${matches.length} MATCH${matches.length === 1 ? "" : "ES"}`;
  $("matches-sub").textContent = `Evaluated ${res.total_candidates_evaluated} campus travel post(s)`;

  if (!matches.length) {
    $("match-results").innerHTML =
      '<div class="notice">No compatible route matches found for this window yet. Try adjusting your departure window or browse the Term-Break Travel Board.</div>';
    return;
  }

  $("match-results").innerHTML = matches
    .map((m) => {
      const sb = m.score_breakdown;
      const pkp = m.suggested_pickup_point;
      const actionBtn = m.active_group_id
        ? `<button class="btn primary" onclick="requestJoinFromMatch('${escapeHtml(m.active_group_id)}', '${escapeHtml(sourcePostId || "")}')">Request to Join Group →</button>`
        : sourcePostId
          ? `<button class="btn primary" onclick="createGroupFromPost('${escapeHtml(sourcePostId)}', '${escapeHtml(pkp?.point_id || "")}')">Form Group (${escapeHtml(pkp?.name || "Main Gate")}) →</button>`
          : `<button class="btn outline" onclick="publishTravelPost()">Publish Plan to Form Group</button>`;

      return `
        <article class="match-card">
          <div class="match-top">
            <div>
              <strong style="font-size:15px">${escapeHtml(m.origin_area)} → ${escapeHtml(m.destination)}</strong>
              <div class="muted">${escapeHtml(m.departure_date)} · ${escapeHtml(m.departure_window.start)}–${escapeHtml(m.departure_window.end)} · ${m.approximate_number_of_travellers} traveller(s)</div>
            </div>
            <div class="score-badge">${m.match_score}%<div style="font-size:9px;font-weight:700;color:#cbd5e1">MATCH</div></div>
          </div>

          <div class="score-bars">
            <div>Route (${Math.round(sb.route_compatibility_score)}%)<div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, sb.route_compatibility_score)}%"></div></div></div>
            <div>Timing (${Math.round(sb.departure_window_score)}%)<div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, sb.departure_window_score)}%"></div></div></div>
            <div>Pickup (${Math.round(sb.pickup_accessibility_score)}%)<div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, sb.pickup_accessibility_score)}%"></div></div></div>
          </div>

          ${pkp ? `<div class="notice success" style="margin:8px 0"><b>Suggested Common Pickup:</b> ${escapeHtml(pkp.name)} (${escapeHtml(pkp.approximate_address)}) · ~${pkp.estimated_walk_minutes_requester} min / ~${pkp.estimated_walk_minutes_candidate} min walk</div>` : ""}

          <ul class="reasons-list">
            ${(m.match_reasons || []).map((r) => `<li>${escapeHtml(r)}</li>`).join("")}
          </ul>

          <div class="btn-row">
            ${actionBtn}
            ${m.active_group_id ? `<span class="pill blue">Already in group ${escapeHtml(m.active_group_id)}</span>` : ""}
          </div>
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
    toast(`Group ${res.group_id} formed!`);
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
        message: "Matched via SaathRide route corridor"
      })
    });
    toast("Join request sent to group organiser!");
    showView("groups");
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- TERM-BREAK BOARD -------------------- */

async function loadBoard() {
  if (!appState.user) {
    $("board-container").innerHTML = '<div class="notice">Sign in to view your university Term-Break Travel Board.</div>';
    return;
  }
  const params = new URLSearchParams();
  if ($("board-date").value) params.set("departure_date", $("board-date").value);
  if ($("board-dest-type").value) params.set("destination_type", $("board-dest-type").value);
  if ($("board-window").value) params.set("departure_window", $("board-window").value);
  if ($("board-dest-filter").value.trim()) params.set("destination", $("board-dest-filter").value.trim());

  try {
    const board = await apiFetch(`/api/v1/term-break-board?${params.toString()}`);
    if (!board.groups || !board.groups.length) {
      $("board-container").innerHTML = '<div class="notice">No active travel posts found for the selected date and filters.</div>';
      return;
    }
    $("board-container").innerHTML = board.groups
      .map(
        (g) => `
      <section class="board-dest">
        <div class="panel-head" style="margin-bottom:8px">
          <div>
            <h2>${escapeHtml(g.destination_name)}</h2>
            <div class="muted">${escapeHtml(g.departure_date)} · ${g.total_posts} post(s)</div>
          </div>
          <span class="pill blue">${escapeHtml(g.destination_type.replace("_", " "))}</span>
        </div>
        ${g.time_buckets
          .map(
            (b) => `
          <div class="board-bucket">
            <h4>${escapeHtml(b.label)}</h4>
            ${b.slots
              .map(
                (s) => `
              <div class="board-slot">
                <strong>${escapeHtml(s.start)} – ${escapeHtml(s.end)}</strong> <span class="pill">${s.post_count} post(s)</span>
                <div class="board-posts">
                  ${s.posts
                    .map(
                      (p) => `
                    <div class="board-post-item">
                      <div><b>${escapeHtml(p.origin_area)}</b></div>
                      <div class="muted">Pickup pref: ${escapeHtml(p.preferred_pickup_area)} · ${p.approximate_number_of_travellers} traveller(s)</div>
                      <div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                        <span class="pill ${p.post_status === "GROUPED" ? "lime" : "green"}">${escapeHtml(p.post_status)}</span>
                        ${
                          p.active_group_id
                            ? `<button class="btn primary" style="padding:6px 10px;font-size:11px" onclick="requestJoinFromMatch('${escapeHtml(p.active_group_id)}', '')">Join Group</button>`
                            : `<button class="btn outline" style="padding:6px 10px;font-size:11px" onclick="inspectMatchesForBoardPost('${escapeHtml(p.post_id)}')">Check Match</button>`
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
      </section>`
      )
      .join("");
  } catch (err) {
    $("board-container").innerHTML = `<div class="notice warn">${escapeHtml(err.message)}</div>`;
  }
}

async function inspectMatchesForBoardPost(postId) {
  try {
    const res = await apiFetch(`/api/v1/travel-posts/${postId}/matches`);
    renderMatchResults(res, null);
    showView("home");
    toast(`Found ${res.matches.length} compatible route(s) for ${postId}.`);
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- GROUPS & PICKUPS -------------------- */

async function loadGroupsAndPosts() {
  if (!appState.user) return;
  try {
    const [postsPage, joinReqs, groups] = await Promise.all([
      apiFetch("/api/v1/travel-posts"),
      apiFetch("/api/v1/join-requests/my"),
      apiFetch("/api/v1/groups/my")
    ]);

    const posts = postsPage.items || [];
    $("my-posts-list").innerHTML = posts.length
      ? posts
          .map(
            (p) => `
          <div class="ride-card">
            <div class="avatar">📍</div>
            <div class="ride-info">
              <strong>${escapeHtml(p.origin_area)} → ${escapeHtml(p.destination_name)}</strong>
              <p>${escapeHtml(p.departure_date)} · ${escapeHtml(p.departure_window_start)}–${escapeHtml(p.departure_window_end)} · <span class="pill lime">${escapeHtml(p.post_status)}</span></p>
            </div>
            <div class="ride-actions">
              ${p.post_status === "PUBLISHED" ? `<button class="btn primary" onclick="createGroupFromPost('${escapeHtml(p.post_id)}', '')">Form Group</button>` : ""}
              ${p.post_status === "PUBLISHED" ? `<button class="btn danger" onclick="cancelPost('${escapeHtml(p.post_id)}')">Cancel</button>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="notice">No travel posts yet. Publish one from the Plan &amp; Match view.</div>';

    $("my-join-requests-list").innerHTML = joinReqs.length
      ? joinReqs
          .map(
            (r) => `
          <div class="ride-card">
            <div class="avatar">↗</div>
            <div class="ride-info">
              <strong>Group ${escapeHtml(r.group_id)}</strong>
              <p>Request ${escapeHtml(r.request_id)} · <span class="pill ${r.status === "ACCEPTED" ? "green" : r.status === "REJECTED" ? "red" : "lime"}">${escapeHtml(r.status)}</span></p>
            </div>
          </div>`
          )
          .join("")
      : '<div class="notice">No outgoing join requests yet.</div>';

    $("my-groups-list").innerHTML = groups.length
      ? groups
          .map(
            (g) => `
          <div class="ride-card">
            <div class="avatar">👥</div>
            <div class="ride-info">
              <strong>${escapeHtml(g.destination_name)} · ${escapeHtml(g.departure_date)} (${escapeHtml(g.departure_window.start)}–${escapeHtml(g.departure_window.end)})</strong>
              <p>Group <code>${escapeHtml(g.group_id)}</code> · ${g.member_count}/${g.preferred_group_size} members · <span class="pill ${g.group_status === "CONFIRMED" ? "green" : "lime"}">${escapeHtml(g.group_status)}</span></p>
              ${g.confirmed_pickup_point ? `<p style="color:var(--green)"><b>Confirmed Pickup:</b> ${escapeHtml(g.confirmed_pickup_point.name)}</p>` : ""}
            </div>
            <div class="ride-actions">
              <button class="btn outline" onclick="openGroupWorkspace('${escapeHtml(g.group_id)}')">Manage / Pickup</button>
              ${g.group_status !== "CANCELLED" && g.group_status !== "COMPLETED" ? `<button class="btn danger" onclick="leaveOrCancelGroup('${escapeHtml(g.group_id)}', ${g.organiser_id === appState.user.user_id})">${g.organiser_id === appState.user.user_id ? "Cancel Group" : "Leave"}</button>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="notice">No active shared ride groups yet.</div>';
  } catch (err) {
    toast(err.message);
  }
}

async function cancelPost(postId) {
  try {
    await apiFetch(`/api/v1/travel-posts/${postId}`, { method: "DELETE" });
    toast("Travel post cancelled.");
    loadGroupsAndPosts();
  } catch (err) {
    toast(err.message);
  }
}

async function leaveOrCancelGroup(groupId, isOrganiser) {
  try {
    await apiFetch(`/api/v1/groups/${groupId}/${isOrganiser ? "cancel" : "leave"}`, { method: "POST" });
    toast(isOrganiser ? "Group cancelled." : "Left group.");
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
    let joinReqs = [];
    if (isOrganiser) {
      joinReqs = await apiFetch(`/api/v1/groups/${groupId}/requests`);
    }

    const stages = ["FORMING", "AWAITING_PICKUP_CONFIRMATION", "CONFIRMED", "COMPLETED"];
    const stepIdx = stages.indexOf(group.group_status);

    const pickupOpts = appState.approvedPickups
      .map((p) => `<option value="${escapeHtml(p.point_id)}">${escapeHtml(p.name)} (${escapeHtml(p.approximate_address)})</option>`)
      .join("");

    const approvedProposal = proposals.find((p) => p.approval_status === "APPROVED");

    openModal(
      `Group ${group.group_id}`,
      `
      <div class="status-track">
        ${["Forming", "Pickup Vote", "Confirmed", "Completed"]
          .map((lbl, idx) => `<div class="step ${stepIdx >= idx ? "done" : ""}">${lbl}</div>`)
          .join("")}
      </div>
      <p><b>Destination:</b> ${escapeHtml(group.destination_name)} · <b>Date:</b> ${escapeHtml(group.departure_date)} (${escapeHtml(group.departure_window.start)}–${escapeHtml(group.departure_window.end)})</p>
      <p><b>Members (${members.length}/${group.preferred_group_size}):</b> ${members.map((m) => `${escapeHtml(m.full_name)} (${escapeHtml(m.role)})`).join(", ")}</p>

      ${
        isOrganiser && joinReqs.some((r) => r.status === "PENDING")
          ? `<div style="margin-top:12px"><h4 style="margin:0 0 8px">Pending Join Requests</h4>
          ${joinReqs
            .filter((r) => r.status === "PENDING")
            .map(
              (r) => `
            <div class="board-slot" style="display:flex;justify-content:space-between;align-items:center;gap:8px">
              <span>User <code>${escapeHtml(r.requester_id)}</code>${r.message ? ` — "${escapeHtml(r.message)}"` : ""}</span>
              <span class="btn-row">
                <button class="btn primary" style="padding:6px 10px;font-size:11px" onclick="handleJoinDecision('${escapeHtml(r.request_id)}','accept','${escapeHtml(groupId)}')">Accept</button>
                <button class="btn danger" style="padding:6px 10px;font-size:11px" onclick="handleJoinDecision('${escapeHtml(r.request_id)}','reject','${escapeHtml(groupId)}')">Reject</button>
              </span>
            </div>`
            )
            .join("")}</div>`
          : ""
      }

      <div style="margin-top:14px">
        <h4 style="margin:0 0 8px">Pickup Point Proposals</h4>
        ${
          proposals.length
            ? proposals
                .map(
                  (p) => `
              <div class="board-slot">
                <div><b>${escapeHtml(p.location_name)}</b> <span class="pill ${p.approval_status === "APPROVED" ? "green" : p.approval_status === "REJECTED" ? "red" : "lime"}">${escapeHtml(p.approval_status)}</span></div>
                <div class="muted">${escapeHtml(p.approximate_address)} · Approvals: ${p.approvals.length}/${group.member_count} · Rejections: ${p.rejections.length}</div>
                ${
                  group.group_status !== "CONFIRMED" && group.group_status !== "CANCELLED"
                    ? `<div class="btn-row" style="margin-top:8px">
                        <button class="btn primary" style="padding:6px 10px;font-size:11px" onclick="voteProposal('${escapeHtml(groupId)}','${escapeHtml(p.pickup_proposal_id)}','APPROVE')">Approve</button>
                        <button class="btn danger" style="padding:6px 10px;font-size:11px" onclick="voteProposal('${escapeHtml(groupId)}','${escapeHtml(p.pickup_proposal_id)}','REJECT')">Reject</button>
                       </div>`
                    : ""
                }
              </div>`
                )
                .join("")
            : '<div class="notice">No pickup proposals yet. Propose an approved campus pickup location below.</div>'
        }
      </div>

      ${
        group.group_status !== "CONFIRMED" && group.group_status !== "CANCELLED"
          ? `<div class="field" style="margin-top:14px">
              <label>Propose Approved Public Pickup Point</label>
              <div class="btn-row">
                <select id="modal-pickup-select" style="flex:1">${pickupOpts}</select>
                <button class="btn dark" onclick="proposePickup('${escapeHtml(groupId)}')">Propose</button>
              </div>
             </div>`
          : ""
      }

      ${
        isOrganiser && approvedProposal && group.group_status !== "CONFIRMED"
          ? `<button class="btn primary full" style="margin-top:10px" onclick="confirmGroupPickup('${escapeHtml(groupId)}','${escapeHtml(approvedProposal.pickup_proposal_id)}')">Finalise Pickup &amp; Create Trip Record →</button>`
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
    toast(`Join request ${action}ed.`);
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
    toast("Pickup location proposed!");
    openGroupWorkspace(groupId);
    loadGroupsAndPosts();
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
    toast(`Group confirmed! Trip ${res.trip.trip_id} created.`);
    closeModal();
    loadGroupsAndPosts();
    showView("trips");
  } catch (err) {
    toast(err.message);
  }
}

/* -------------------- TRIPS & REPORTING -------------------- */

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
          <div class="ride-card">
            <div class="avatar">🎫</div>
            <div class="ride-info">
              <strong>${escapeHtml(t.destination.destination_name)}</strong>
              <p>${escapeHtml(t.scheduled_departure)} · Pickup: ${escapeHtml(t.confirmed_pickup_point.name)}</p>
              <p>Trip <code>${escapeHtml(t.trip_id)}</code> · <span class="pill ${t.trip_status === "COMPLETED" ? "green" : t.trip_status === "CANCELLED" ? "red" : "lime"}">${escapeHtml(t.trip_status)}</span></p>
            </div>
            <div class="ride-actions">
              ${t.trip_status === "CONFIRMED" ? `<button class="btn outline" onclick="tripAction('${escapeHtml(t.trip_id)}','confirm-departure')">Depart</button>` : ""}
              ${t.trip_status === "CONFIRMED" || t.trip_status === "DEPARTED" ? `<button class="btn primary" onclick="tripAction('${escapeHtml(t.trip_id)}','complete')">Complete</button>` : ""}
              ${t.trip_status === "CONFIRMED" || t.trip_status === "SCHEDULED" ? `<button class="btn danger" onclick="tripAction('${escapeHtml(t.trip_id)}','cancel')">Cancel</button>` : ""}
            </div>
          </div>`
          )
          .join("")
      : '<div class="notice">No digital trip records yet. Finalise a group pickup to generate one.</div>';

    $("my-reports-list").innerHTML = reports.length
      ? reports
          .map(
            (r) => `
          <div class="board-slot">
            <strong>${escapeHtml(r.category)}</strong> <span class="pill lime">${escapeHtml(r.report_status)}</span>
            <p class="muted" style="margin:4px 0 0">${escapeHtml(r.description)}</p>
            ${r.resolution_summary ? `<p style="margin:4px 0 0;color:var(--green);font-size:12px"><b>Resolution:</b> ${escapeHtml(r.resolution_summary)}</p>` : ""}
          </div>`
          )
          .join("")
      : '<div class="notice">No reports submitted.</div>';
  } catch (err) {
    toast(err.message);
  }
}

async function tripAction(tripId, action) {
  try {
    await apiFetch(`/api/v1/trips/${tripId}/${action}`, { method: "POST" });
    toast(`Trip updated (${action}).`);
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
    toast("Please provide at least 10 characters describing the issue.");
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
    toast("Confidential safety report submitted.");
    loadTripsAndReports();
  } catch (err) {
    toast(err.message);
  }
}

function showEmergencyModal() {
  openModal(
    "Emergency Assistance",
    `<div class="notice warn">If you feel unsafe or face an emergency during coordination or travel, call <b>112</b> (National Emergency Number in India) or contact University Campus Security immediately.</div>
     <p class="muted">You can also file a confidential safety report from the Trips &amp; Safety tab so campus administrators can review the incident.</p>`
  );
}

/* -------------------- ADMIN CONSOLE -------------------- */

function setAdminTab(tab, btn) {
  appState.adminTab = tab;
  document.querySelectorAll("#view-admin .tabs button").forEach((b) => b.classList.remove("active"));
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
      $("admin-tab-body").innerHTML = `
        <table>
          <thead><tr><th>ID</th><th>Category</th><th>Description</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${
              reports.length
                ? reports
                    .map(
                      (r) => `
                  <tr>
                    <td><code>${escapeHtml(r.report_id)}</code></td>
                    <td>${escapeHtml(r.category)}</td>
                    <td>${escapeHtml(r.description)}</td>
                    <td><span class="pill lime">${escapeHtml(r.report_status)}</span></td>
                    <td><button class="btn primary" style="padding:6px 10px;font-size:11px" onclick="openAdminReportModal('${escapeHtml(r.report_id)}')">Review</button></td>
                  </tr>`
                    )
                    .join("")
                : '<tr><td colspan="5" class="muted">No reports found.</td></tr>'
            }
          </tbody>
        </table>`;
    } else if (appState.adminTab === "users") {
      const users = await apiFetch("/api/v1/admin/users");
      $("admin-tab-body").innerHTML = `
        <table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${users
              .map(
                (u) => `
              <tr>
                <td>${escapeHtml(u.full_name)}</td>
                <td>${escapeHtml(u.university_email)}</td>
                <td>${escapeHtml(u.role)}</td>
                <td><span class="pill ${u.verification_status === "VERIFIED" ? "green" : u.verification_status === "SUSPENDED" ? "red" : "lime"}">${escapeHtml(u.verification_status)}</span></td>
                <td class="btn-row">
                  ${u.verification_status !== "VERIFIED" ? `<button class="btn primary" style="padding:6px 10px;font-size:11px" onclick="adminVerifyUser('${escapeHtml(u.user_id)}')">Verify</button>` : ""}
                  ${u.verification_status !== "SUSPENDED" && u.user_id !== appState.user.user_id ? `<button class="btn danger" style="padding:6px 10px;font-size:11px" onclick="adminSuspendUser('${escapeHtml(u.user_id)}')">Suspend</button>` : ""}
                </td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>`;
    } else {
      const pts = await apiFetch("/api/v1/pickup-points");
      $("admin-tab-body").innerHTML = `
        <div class="btn-row" style="margin-bottom:12px">
          <button class="btn primary" onclick="openAddPickupModal()">+ Add Approved Pickup Point</button>
        </div>
        <table>
          <thead><tr><th>Name</th><th>Address</th><th>Category</th><th>Coordinates</th></tr></thead>
          <tbody>
            ${pts
              .map(
                (p) => `
              <tr>
                <td>${escapeHtml(p.name)}</td>
                <td>${escapeHtml(p.approximate_address)}</td>
                <td>${escapeHtml(p.category)}</td>
                <td>${p.coordinates.latitude.toFixed(4)}, ${p.coordinates.longitude.toFixed(4)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>`;
    }
  } catch (err) {
    toast(err.message);
  }
}

function openAdminReportModal(reportId) {
  openModal(
    `Review Report ${reportId}`,
    `
    <div class="field"><label>New Status</label>
      <select id="adm-rep-status">
        <option value="UNDER_REVIEW">UNDER_REVIEW</option>
        <option value="RESOLVED">RESOLVED</option>
        <option value="DISMISSED">DISMISSED</option>
      </select>
    </div>
    <div class="field"><label>Admin Notes (internal)</label><textarea id="adm-rep-notes" rows="2"></textarea></div>
    <div class="field"><label>Resolution Summary</label><textarea id="adm-rep-summary" rows="2"></textarea></div>
    <button class="btn primary full" onclick="submitAdminReportUpdate('${escapeHtml(reportId)}')">Save Decision</button>
    `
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
    toast("Report updated.");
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
    toast("User verified.");
    loadAdminDashboard();
  } catch (err) {
    toast(err.message);
  }
}

async function adminSuspendUser(userId) {
  try {
    await apiFetch(`/api/v1/admin/users/${userId}/suspend`, {
      method: "POST",
      body: JSON.stringify({ reason: "Suspended by campus administrator" })
    });
    toast("User suspended.");
    loadAdminDashboard();
  } catch (err) {
    toast(err.message);
  }
}

function openAddPickupModal() {
  openModal(
    "Add Approved Public Pickup Point",
    `
    <div class="field"><label>Name</label><input id="new-pkp-name" placeholder="e.g. Campus Library Plaza"></div>
    <div class="field"><label>Approximate Public Address</label><input id="new-pkp-addr" placeholder="Central Academic Zone"></div>
    <div class="field-grid">
      <div class="field"><label>Latitude</label><input id="new-pkp-lat" type="number" step="0.0001" value="20.1490"></div>
      <div class="field"><label>Longitude</label><input id="new-pkp-lon" type="number" step="0.0001" value="85.6720"></div>
    </div>
    <div class="field"><label>Category</label>
      <select id="new-pkp-cat">
        <option value="CAMPUS_GATE">CAMPUS_GATE</option>
        <option value="HOSTEL_HUB">HOSTEL_HUB</option>
        <option value="TRANSIT_HUB">TRANSIT_HUB</option>
        <option value="PUBLIC_LANDMARK">PUBLIC_LANDMARK</option>
      </select>
    </div>
    <button class="btn primary full" onclick="submitNewPickup()">Save Pickup Point</button>
    `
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
    toast("Approved pickup point created.");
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
