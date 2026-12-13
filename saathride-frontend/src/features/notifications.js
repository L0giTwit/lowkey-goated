/* Screen 10: Notifications Center */

import { api } from "../api/client.js";
import { skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, icon } from "../utils/format.js";

export async function renderNotifications(container) {
  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Notifications</h1>
        <p class="page-subtitle">Join requests, pickup approvals, departure reminders, and report acknowledgements.</p>
      </div>
      <button type="button" class="btn btn-outline btn-sm" id="btn-mark-all-read">Mark all read</button>
    </div>

    <div id="notif-list" class="stack">${skeletonCards(3)}</div>
  `;

  const listEl = container.querySelector("#notif-list");

  const draw = () => {
    const items = state.deriveNotifications();
    if (!items.length) {
      listEl.innerHTML = `
        <div class="empty-state">
          <strong>You are caught up</strong>
          <p>Updates on shared groups, pickup consensus votes, departure reminders, and report acknowledgements appear here.</p>
        </div>`;
      return;
    }

    listEl.innerHTML = items
      .map(
        (n) => `
        <div class="card" style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;border-left:${n.unread ? "3px solid var(--dark-surface)" : "1px solid var(--border)"}">
          <div style="display:grid;gap:4px">
            <div style="display:flex;align-items:center;gap:8px">
              <span class="pill ${n.unread ? "pill-accent" : ""}">${escapeHtml(n.category)}</span>
              ${n.unread ? '<span class="label-sm" style="font-weight:600;color:var(--text-primary)">Unread</span>' : ""}
            </div>
            <strong style="font-size:15px">${escapeHtml(n.title)}</strong>
            <span class="label-sm">${escapeHtml(n.detail)}</span>
          </div>
          <div style="display:flex;gap:8px;flex-shrink:0">
            <a href="${escapeHtml(n.route)}" class="btn btn-outline btn-sm" data-open-notif="${escapeHtml(n.id)}">Open ${icon("arrowRight", 14)}</a>
          </div>
        </div>`
      )
      .join("");

    listEl.querySelectorAll("[data-open-notif]").forEach((a) => {
      a.onclick = () => state.markNotificationRead(a.dataset.openNotif);
    });
  };

  try {
    const [groups, joinReqs, trips, reports] = await Promise.all([
      api.groups.listMy().catch(() => []),
      api.groups.myRequests().catch(() => []),
      api.trips.listMy().catch(() => []),
      api.reports.listMy().catch(() => [])
    ]);
    state.myGroups = groups;
    state.myJoinRequests = joinReqs;
    state.myTrips = trips;
    state.myReports = reports;
    draw();
  } catch (err) {
    listEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
  }

  container.querySelector("#btn-mark-all-read").onclick = () => {
    const ids = state.deriveNotifications().map((n) => n.id);
    state.markAllNotificationsRead(ids);
    draw();
  };
}
