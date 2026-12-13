/* Screen 2: Main Dashboard / Home ("Where are you heading?") */

import { api } from "../api/client.js";
import { SaathRideMap } from "../components/mapView.js";
import { showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import {
  CAMPUS_ORIGINS,
  DESTINATIONS,
  defaultTermBreakDate,
  escapeHtml,
  formatReadableDate,
  formatTime12h,
  icon,
  statusPill
} from "../utils/format.js";

export async function renderDashboard(container) {
  let destType = "RAILWAY_STATION";
  const defaultDate = defaultTermBreakDate();

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Where are you heading?</h1>
        <p class="page-subtitle">Search route-compatible university travellers or publish your term-break plan.</p>
      </div>
      <a href="#/create-plan" class="btn btn-accent">
        ${icon("plus", 16)}
        <span>Create travel plan</span>
      </a>
    </div>

    <div class="split-map-layout" style="margin-bottom:var(--sp-5)">
      <div class="card-lg stack">
        <div class="tabs full" role="tablist" aria-label="Destination category">
          <button type="button" class="active" id="dash-tab-rly">Railway Station</button>
          <button type="button" id="dash-tab-air">Airport</button>
        </div>

        <form id="dash-search-form" class="stack">
          <div class="route-connector">
            <div class="connector-rail" aria-hidden="true">
              <span class="dot-origin"></span>
              <span class="rail-stem"></span>
              <span class="dot-dest"></span>
            </div>
            <div class="connector-fields">
              <div>
                <label for="dash-origin">Campus origin area</label>
                <select id="dash-origin">
                  ${CAMPUS_ORIGINS.map((o, i) => `<option value="${i}">${escapeHtml(o.label)}</option>`).join("")}
                </select>
              </div>
              <div class="connector-divider"></div>
              <div>
                <label for="dash-dest">Destination hub</label>
                <select id="dash-dest"></select>
              </div>
            </div>
          </div>

          <div class="grid-3">
            <div class="field">
              <label for="dash-date">Departure date</label>
              <input class="input tabular" id="dash-date" type="date" value="${defaultDate}" required>
            </div>
            <div class="field">
              <label for="dash-start">Window start</label>
              <input class="input tabular" id="dash-start" type="time" value="06:00" required>
            </div>
            <div class="field">
              <label for="dash-end">Window end</label>
              <input class="input tabular" id="dash-end" type="time" value="07:30" required>
            </div>
          </div>

          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button type="submit" class="btn btn-dark" style="flex:1" id="dash-search-btn">
              ${icon("compass", 16)}
              <span>Search compatible journeys</span>
            </button>
            <a href="#/board" class="btn btn-outline">Browse board</a>
          </div>
        </form>
      </div>

      <div id="dash-map-mount"></div>
    </div>

    <div class="grid-2" id="dash-overview-sections">
      ${skeletonCards(2)}
    </div>
  `;

  const mapMount = container.querySelector("#dash-map-mount");
  const mapView = new SaathRideMap(mapMount, { compact: true });

  const originSelect = container.querySelector("#dash-origin");
  const destSelect = container.querySelector("#dash-dest");

  const syncDestOptions = () => {
    destSelect.innerHTML = DESTINATIONS[destType]
      .map((d, i) => `<option value="${i}">${escapeHtml(d.name)}</option>`)
      .join("");
  };

  const syncMap = () => {
    const orig = CAMPUS_ORIGINS[Number(originSelect.value) || 0];
    const dest = DESTINATIONS[destType][Number(destSelect.value) || 0];
    mapView.renderData({
      caption: `${orig.label} → ${dest.name}`,
      origins: [{ latitude: orig.lat, longitude: orig.lon, label: orig.label }],
      destination: { latitude: dest.lat, longitude: dest.lon, label: dest.name },
      pickups: (state.approvedPickups || []).map((p) => ({
        point_id: p.point_id,
        latitude: p.coordinates.latitude,
        longitude: p.coordinates.longitude,
        label: p.name
      }))
    });
  };

  syncDestOptions();
  syncMap();

  container.querySelector("#dash-tab-rly").onclick = () => {
    destType = "RAILWAY_STATION";
    container.querySelector("#dash-tab-rly").classList.add("active");
    container.querySelector("#dash-tab-air").classList.remove("active");
    syncDestOptions();
    syncMap();
  };
  container.querySelector("#dash-tab-air").onclick = () => {
    destType = "AIRPORT";
    container.querySelector("#dash-tab-air").classList.add("active");
    container.querySelector("#dash-tab-rly").classList.remove("active");
    syncDestOptions();
    syncMap();
  };
  originSelect.onchange = syncMap;
  destSelect.onchange = syncMap;

  container.querySelector("#dash-search-form").onsubmit = async (e) => {
    e.preventDefault();
    const orig = CAMPUS_ORIGINS[Number(originSelect.value) || 0];
    const dest = DESTINATIONS[destType][Number(destSelect.value) || 0];
    const depDate = container.querySelector("#dash-date").value;
    const wStart = container.querySelector("#dash-start").value;
    const wEnd = container.querySelector("#dash-end").value;
    if (wEnd <= wStart) {
      showToast("Window end must be after window start", true);
      return;
    }

    const btn = container.querySelector("#dash-search-btn");
    btn.disabled = true;
    try {
      const results = await api.matches.search({
        origin_area: orig.label,
        origin_coordinates: { latitude: orig.lat, longitude: orig.lon },
        destination_type: destType,
        destination_id: dest.id,
        destination_name: dest.name,
        destination_coordinates: { latitude: dest.lat, longitude: dest.lon },
        departure_date: depDate,
        departure_window_start: wStart,
        departure_window_end: wEnd
      });
      state.matchContext = {
        sourcePostId: null,
        origin: orig,
        destination: { ...dest, type: destType },
        date: depDate,
        windowStart: wStart,
        windowEnd: wEnd,
        results
      };
      window.location.hash = "#/matches";
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  };

  // Load overview widgets asynchronously
  const overviewEl = container.querySelector("#dash-overview-sections");
  try {
    const [trips, groups, board] = await Promise.all([
      api.trips.listMy().catch(() => []),
      api.groups.listMy().catch(() => []),
      api.board.get({ departure_date: defaultDate }).catch(() => ({ groups: [] }))
    ]);
    state.myTrips = trips;
    state.myGroups = groups;

    const upcomingTrip = trips.find((t) => ["CONFIRMED", "SCHEDULED", "DEPARTED"].includes(t.trip_status));
    const activeGroups = groups.filter((g) => ["FORMING", "AWAITING_PICKUP_CONFIRMATION"].includes(g.group_status));
    const notifs = state.deriveNotifications().slice(0, 3);
    const boardPreview = (board.groups || []).slice(0, 2);

    overviewEl.innerHTML = `
      <div class="stack">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <h2 class="section-heading">Upcoming confirmed trip</h2>
            <a href="#/trips" class="label-sm">View all</a>
          </div>
          ${
            upcomingTrip
              ? `
            <div style="display:grid;gap:6px">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                <strong>${escapeHtml(upcomingTrip.destination.destination_name)}</strong>
                ${statusPill(upcomingTrip.trip_status)}
              </div>
              <span class="label-sm tabular">${escapeHtml(upcomingTrip.scheduled_departure)}</span>
              <span class="label-sm">Pickup: ${escapeHtml(upcomingTrip.confirmed_pickup_point.name)}</span>
            </div>`
              : `<p class="label-sm" style="margin:0">No confirmed trips yet. Form or join a group and confirm a pickup point.</p>`
          }
        </div>

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <h2 class="section-heading">Active shared groups</h2>
            <a href="#/groups" class="label-sm">Manage</a>
          </div>
          ${
            activeGroups.length
              ? activeGroups
                  .slice(0, 2)
                  .map(
                    (g) => `
                  <a href="#/groups/${escapeHtml(g.group_id)}" style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border)">
                    <div>
                      <div style="font-weight:600;font-size:14px">${escapeHtml(g.destination_name)}</div>
                      <div class="label-sm tabular">${formatReadableDate(g.departure_date)} · ${formatTime12h(g.departure_window.start)}</div>
                    </div>
                    ${statusPill(g.group_status)}
                  </a>`
                  )
                  .join("")
              : `<p class="label-sm" style="margin:0">No active forming groups. Search matches above to start one.</p>`
          }
        </div>
      </div>

      <div class="stack">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <h2 class="section-heading">Term-break board preview</h2>
            <a href="#/board" class="label-sm">Open board</a>
          </div>
          ${
            boardPreview.length
              ? boardPreview
                  .map(
                    (bg) => `
                  <div style="padding:10px 0;border-bottom:1px solid var(--border)">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                      <strong style="font-size:14px">${escapeHtml(bg.destination_name)}</strong>
                      <span class="pill tabular">${bg.total_posts} post(s)</span>
                    </div>
                    <div class="label-sm">${formatReadableDate(bg.departure_date)} · ${bg.time_buckets.length} window group(s)</div>
                  </div>`
                  )
                  .join("")
              : `<p class="label-sm" style="margin:0">No departures posted for ${formatReadableDate(defaultDate)} yet.</p>`
          }
        </div>

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <h2 class="section-heading">Recent updates</h2>
            <a href="#/notifications" class="label-sm">All updates</a>
          </div>
          ${
            notifs.length
              ? notifs
                  .map(
                    (n) => `
                  <a href="${escapeHtml(n.route)}" style="display:block;padding:8px 0;border-bottom:1px solid var(--border)">
                    <div style="font-size:13px;font-weight:600">${escapeHtml(n.title)}</div>
                    <div class="label-sm">${escapeHtml(n.detail)}</div>
                  </a>`
                  )
                  .join("")
              : `<p class="label-sm" style="margin:0">You are all caught up.</p>`
          }
        </div>
      </div>
    `;
  } catch {
    overviewEl.innerHTML = "";
  }

  return () => mapView.destroy();
}
