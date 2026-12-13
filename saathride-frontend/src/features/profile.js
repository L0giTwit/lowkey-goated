/* Screen 11: User Profile & Privacy Controls */

import { api } from "../api/client.js";
import { showToast } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, initials, statusPill } from "../utils/format.js";

const PREFS_KEY = "saathride_notif_prefs_v1";

export function renderProfile(container) {
  const user = state.user;
  const prefs = JSON.parse(localStorage.getItem(PREFS_KEY) || '{"emailReminders":true,"groupUpdates":true}');

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Profile &amp; privacy</h1>
        <p class="page-subtitle">Manage your campus display details, notification preferences, and session.</p>
      </div>
      <button type="button" class="btn btn-danger btn-sm" id="btn-sign-out">Sign out</button>
    </div>

    <div class="grid-2">
      <div class="card-lg stack">
        <div style="display:flex;align-items:center;gap:14px">
          <span class="avatar-circle" style="width:52px;height:52px;font-size:18px">${escapeHtml(initials(user.full_name))}</span>
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <strong style="font-size:18px">${escapeHtml(user.full_name)}</strong>
              ${statusPill(user.verification_status)}
            </div>
            <div class="label-sm">${escapeHtml(user.university_email)}</div>
          </div>
        </div>

        <div class="card stack-sm" style="background:var(--bg)">
          <div style="display:flex;justify-content:space-between"><span class="label-sm">Campus role</span><strong style="font-size:13px">${escapeHtml(user.role)}</strong></div>
          <div style="display:flex;justify-content:space-between"><span class="label-sm">University scope</span><strong style="font-size:13px">${escapeHtml(user.university_id)}</strong></div>
          <div style="display:flex;justify-content:space-between"><span class="label-sm">Email verified</span><strong style="font-size:13px">${user.email_verified ? "Yes" : "Pending"}</strong></div>
        </div>

        <form id="profile-update-form" class="stack">
          <div class="field">
            <label for="prof-name">Display name</label>
            <input class="input" id="prof-name" required minlength="2" value="${escapeHtml(user.full_name)}">
          </div>
          <div class="field">
            <label for="prof-affil">Hostel / department</label>
            <input class="input" id="prof-affil" value="${escapeHtml(user.campus_affiliation || "")}" placeholder="e.g. Hostel Block A">
          </div>
          <button type="submit" class="btn btn-dark" id="prof-save-btn">Save profile</button>
        </form>
      </div>

      <div class="stack">
        <div class="card-lg stack">
          <h2 class="section-heading">Privacy guarantees</h2>
          <div class="banner banner-success">
            Personal residential addresses are never collected or displayed on the Term-Break Board. Public views use coarsened area coordinates (~110m), and safety reports remain strictly confidential.
          </div>
          <h3 style="margin:8px 0 0;font-size:15px">Notification preferences</h3>
          <label style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border);cursor:pointer">
            <span style="font-size:14px">24h &amp; 2h departure reminders</span>
            <input type="checkbox" id="pref-rem" ${prefs.emailReminders ? "checked" : ""}>
          </label>
          <label style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;cursor:pointer">
            <span style="font-size:14px">Group &amp; pickup consensus updates</span>
            <input type="checkbox" id="pref-grp" ${prefs.groupUpdates ? "checked" : ""}>
          </label>
        </div>

        <div class="card stack-sm">
          <h2 class="section-heading">Backend connection</h2>
          <div class="label-sm">Endpoint: <code>${escapeHtml(state.apiBase)}</code></div>
          <div class="label-sm">Mode: ${state.useOfflineMock ? "Offline Simulator" : "Live REST API"}</div>
        </div>
      </div>
    </div>
  `;

  container.querySelector("#profile-update-form").onsubmit = async (e) => {
    e.preventDefault();
    const btn = container.querySelector("#prof-save-btn");
    btn.disabled = true;
    try {
      const updated = await api.auth.updateMe({
        full_name: container.querySelector("#prof-name").value.trim(),
        campus_affiliation: container.querySelector("#prof-affil").value.trim() || null
      });
      state.setSession(state.token, updated);
      showToast("Profile updated");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  };

  const savePrefs = () => {
    localStorage.setItem(
      PREFS_KEY,
      JSON.stringify({
        emailReminders: container.querySelector("#pref-rem").checked,
        groupUpdates: container.querySelector("#pref-grp").checked
      })
    );
    showToast("Preferences saved");
  };
  container.querySelector("#pref-rem").onchange = savePrefs;
  container.querySelector("#pref-grp").onchange = savePrefs;

  container.querySelector("#btn-sign-out").onclick = () => {
    state.clearSession();
    window.location.hash = "#/auth";
  };
}
