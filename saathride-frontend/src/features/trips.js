/* Screen 8: My Trips (Timeline-based Trip History & Actions) */

import { api } from "../api/client.js";
import { openSheet, showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, icon, statusPill } from "../utils/format.js";

export async function renderTrips(container) {
  let segment = "upcoming"; // upcoming | completed | cancelled

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">My trips</h1>
        <p class="page-subtitle">Digital trip records generated once your shared group confirms its pickup point.</p>
      </div>
      <a href="#/safety" class="btn btn-outline btn-sm">${icon("shield", 15)}<span>Safety &amp; reports</span></a>
    </div>

    <div class="tabs" style="margin-bottom:var(--sp-4)">
      <button type="button" class="active" data-tseg="upcoming">Upcoming</button>
      <button type="button" data-tseg="completed">Completed</button>
      <button type="button" data-tseg="cancelled">Cancelled</button>
    </div>

    <div id="trips-body" class="stack">${skeletonCards(3)}</div>
  `;

  const bodyEl = container.querySelector("#trips-body");

  const openTripDetail = (t) => {
    openSheet(
      `Trip ${t.trip_id}`,
      `
      <div class="stack">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong style="font-size:17px">${escapeHtml(t.destination.destination_name)}</strong>
          ${statusPill(t.trip_status)}
        </div>
        <div class="card stack-sm" style="background:var(--bg)">
          <div><span class="label-sm">Scheduled departure</span><div class="tabular" style="font-weight:600">${escapeHtml(t.scheduled_departure.replace("T", " "))}</div></div>
          <div><span class="label-sm">Confirmed pickup</span><div style="font-weight:600">${escapeHtml(t.confirmed_pickup_point.name)} (${escapeHtml(t.confirmed_pickup_point.approximate_address)})</div></div>
          <div><span class="label-sm">Participants</span><div class="tabular" style="font-weight:600">${t.participant_ids.length} campus member(s)</div></div>
          ${t.completed_at ? `<div><span class="label-sm">Completed at</span><div class="tabular">${escapeHtml(t.completed_at.slice(0, 16).replace("T", " "))}</div></div>` : ""}
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          ${t.trip_status === "CONFIRMED" ? `<button type="button" class="btn btn-outline btn-sm" id="sh-dep">Confirm departure</button>` : ""}
          ${["CONFIRMED", "DEPARTED"].includes(t.trip_status) ? `<button type="button" class="btn btn-accent btn-sm" id="sh-comp">Mark completed</button>` : ""}
          ${["CONFIRMED", "SCHEDULED"].includes(t.trip_status) ? `<button type="button" class="btn btn-danger btn-sm" id="sh-canc">Cancel trip</button>` : ""}
          <a href="#/safety?trip=${encodeURIComponent(t.trip_id)}&group=${encodeURIComponent(t.group_id)}" class="btn btn-ghost btn-sm" style="margin-left:auto">Report issue</a>
        </div>
      </div>
      `,
      (sheetEl) => {
        const run = async (fn, msg) => {
          try {
            await fn();
            showToast(msg);
            document.getElementById("sheet-close-btn")?.click();
            load();
          } catch (err) {
            showToast(err.message, true);
          }
        };
        const dBtn = sheetEl.querySelector("#sh-dep");
        if (dBtn) dBtn.onclick = () => run(() => api.trips.confirmDeparture(t.trip_id), "Departure confirmed");
        const cBtn = sheetEl.querySelector("#sh-comp");
        if (cBtn) cBtn.onclick = () => run(() => api.trips.complete(t.trip_id), "Trip marked completed");
        const xBtn = sheetEl.querySelector("#sh-canc");
        if (xBtn) xBtn.onclick = () => run(() => api.trips.cancel(t.trip_id), "Trip cancelled");
      }
    );
  };

  const drawList = () => {
    const all = state.myTrips || [];
    const filtered = all.filter((t) => {
      if (segment === "upcoming") return ["SCHEDULED", "CONFIRMED", "DEPARTED"].includes(t.trip_status);
      if (segment === "completed") return t.trip_status === "COMPLETED";
      return t.trip_status === "CANCELLED";
    });

    if (!filtered.length) {
      bodyEl.innerHTML = `
        <div class="empty-state">
          <strong>No ${segment} trips</strong>
          <p>${segment === "upcoming" ? "Confirmed shared groups automatically create an upcoming digital trip record." : "Nothing recorded in this category yet."}</p>
        </div>`;
      return;
    }

    bodyEl.innerHTML = filtered
      .map(
        (t) => `
        <article class="card card-interactive" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap">
          <div style="display:flex;align-items:flex-start;gap:12px">
            <span style="width:10px;height:10px;border-radius:50%;background:${t.trip_status === "COMPLETED" ? "var(--success)" : t.trip_status === "CANCELLED" ? "var(--error)" : "var(--accent)"};margin-top:6px;flex-shrink:0"></span>
            <div style="display:grid;gap:4px">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <strong style="font-size:16px">${escapeHtml(t.destination.destination_name)}</strong>
                ${statusPill(t.trip_status)}
              </div>
              <div class="label-sm tabular">${escapeHtml(t.scheduled_departure.replace("T", " "))} · Pickup: ${escapeHtml(t.confirmed_pickup_point.name)}</div>
              <div class="label-sm tabular">${t.participant_ids.length} participant(s) · Trip ${escapeHtml(t.trip_id)}</div>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-outline btn-sm" data-trip-detail="${escapeHtml(t.trip_id)}">Details</button>
            ${["CONFIRMED", "DEPARTED"].includes(t.trip_status) ? `<button type="button" class="btn btn-accent btn-sm" data-trip-complete="${escapeHtml(t.trip_id)}">Complete</button>` : ""}
          </div>
        </article>`
      )
      .join("");

    bodyEl.querySelectorAll("[data-trip-detail]").forEach((b) => {
      b.onclick = () => {
        const trip = filtered.find((x) => x.trip_id === b.dataset.tripDetail);
        if (trip) openTripDetail(trip);
      };
    });
    bodyEl.querySelectorAll("[data-trip-complete]").forEach((b) => {
      b.onclick = async () => {
        b.disabled = true;
        try {
          await api.trips.complete(b.dataset.tripComplete);
          showToast("Trip completed");
          load();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    });
  };

  const load = async () => {
    bodyEl.innerHTML = skeletonCards(2);
    try {
      state.myTrips = await api.trips.listMy();
      drawList();
    } catch (err) {
      bodyEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  container.querySelectorAll("[data-tseg]").forEach((btn) => {
    btn.onclick = () => {
      container.querySelectorAll("[data-tseg]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      segment = btn.dataset.tseg;
      drawList();
    };
  });

  load();
}
