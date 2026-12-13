/* Screen 3: Term-Break Travel Board */

import { api } from "../api/client.js";
import { showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import {
  defaultTermBreakDate,
  escapeHtml,
  formatReadableDate,
  formatTime12h,
  icon,
  statusPill
} from "../utils/format.js";

export async function renderBoard(container) {
  let filters = {
    departure_date: defaultTermBreakDate(),
    destination_type: "",
    departure_window: "",
    destination: ""
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Term-break travel board</h1>
        <p class="page-subtitle">Public university departures grouped by destination and departure window. Personal addresses are never shown.</p>
      </div>
      <a href="#/create-plan" class="btn btn-accent">
        ${icon("plus", 16)}
        <span>Post travel plan</span>
      </a>
    </div>

    <div class="card stack" style="margin-bottom:var(--sp-4)">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
        <div class="chip-group" id="board-dest-chips">
          <button type="button" class="chip active" data-type="">All hubs</button>
          <button type="button" class="chip" data-type="RAILWAY_STATION">Railway stations</button>
          <button type="button" class="chip" data-type="AIRPORT">Airports</button>
        </div>
        <button type="button" class="btn btn-outline btn-sm" id="board-refresh-btn">Refresh</button>
      </div>

      <div class="grid-3">
        <div class="field">
          <label for="board-date">Departure date</label>
          <input class="input tabular" id="board-date" type="date" value="${filters.departure_date}">
        </div>
        <div class="field">
          <label for="board-window">Departure window</label>
          <select class="select" id="board-window">
            <option value="">All windows</option>
            <option value="EARLY_MORNING">Early morning (00:00 – 07:00)</option>
            <option value="MORNING">Morning (07:00 – 12:00)</option>
            <option value="AFTERNOON">Afternoon (12:00 – 17:00)</option>
            <option value="EVENING">Evening (17:00 – 21:00)</option>
            <option value="NIGHT">Night (21:00 – 24:00)</option>
          </select>
        </div>
        <div class="field">
          <label for="board-search">Filter destination</label>
          <input class="input" id="board-search" placeholder="e.g. Bhubaneswar or Airport">
        </div>
      </div>
    </div>

    <div id="board-results" class="stack">${skeletonCards(3)}</div>
  `;

  const resultsEl = container.querySelector("#board-results");

  const load = async () => {
    resultsEl.innerHTML = skeletonCards(2);
    try {
      const res = await api.board.get(filters);
      if (!res.groups || !res.groups.length) {
        resultsEl.innerHTML = `
          <div class="empty-state">
            <strong>No departures posted for ${escapeHtml(formatReadableDate(filters.departure_date))}</strong>
            <p>Be the first from campus to publish a travel plan for this date, or try another date.</p>
            <a href="#/create-plan" class="btn btn-accent">Create travel plan</a>
          </div>
        `;
        return;
      }

      resultsEl.innerHTML = res.groups
        .map(
          (destGroup) => `
          <section class="card-lg stack page-enter">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
              <div>
                <div class="label-sm" style="text-transform:uppercase;letter-spacing:0.06em">
                  ${escapeHtml(destGroup.destination_type.replaceAll("_", " "))} · ${escapeHtml(formatReadableDate(destGroup.departure_date))}
                </div>
                <h2 style="margin:4px 0 0;font-size:22px;font-weight:700;letter-spacing:-0.02em">${escapeHtml(destGroup.destination_name)}</h2>
              </div>
              <span class="pill tabular">${destGroup.total_posts} travel plan(s)</span>
            </div>

            ${destGroup.time_buckets
              .map(
                (bucket) => `
                <div style="border-top:1px solid var(--border);padding-top:16px">
                  <div class="label-sm" style="font-weight:600;color:var(--text-primary);margin-bottom:12px">${escapeHtml(bucket.label)}</div>
                  <div class="stack-sm">
                    ${bucket.slots
                      .map((slot) => {
                        const totalTravellers = slot.posts.reduce(
                          (acc, p) => acc + (p.approximate_number_of_travellers || 1),
                          0
                        );
                        return `
                          <div style="background:var(--bg);border:1px solid var(--border);border-radius:var(--r-card);padding:16px">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;flex-wrap:wrap">
                              <strong class="tabular" style="font-size:15px">${escapeHtml(formatTime12h(slot.start))} – ${escapeHtml(formatTime12h(slot.end))}</strong>
                              <span class="pill pill-accent tabular">${totalTravellers} traveller(s)</span>
                            </div>

                            <div class="grid-2">
                              ${slot.posts
                                .map(
                                  (p) => `
                                  <div class="card stack-sm" style="padding:14px">
                                    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                                      <strong style="font-size:14px">${escapeHtml(p.origin_area)}</strong>
                                      ${statusPill(p.post_status)}
                                    </div>
                                    <div class="label-sm">Preferred pickup: ${escapeHtml(p.preferred_pickup_area)} · <span class="tabular">${p.approximate_number_of_travellers}</span> seat(s)</div>
                                    <div style="display:flex;gap:8px;margin-top:4px;flex-wrap:wrap">
                                      <button type="button" class="btn btn-outline btn-sm" data-match-post="${escapeHtml(p.post_id)}">Check compatibility</button>
                                      ${
                                        p.active_group_id
                                          ? `<button type="button" class="btn btn-dark btn-sm" data-join-group="${escapeHtml(p.active_group_id)}">Request to join</button>`
                                          : ""
                                      }
                                    </div>
                                  </div>`
                                )
                                .join("")}
                            </div>
                          </div>
                        `;
                      })
                      .join("")}
                  </div>
                </div>`
              )
              .join("")}
          </section>`
        )
        .join("");

      resultsEl.querySelectorAll("[data-match-post]").forEach((btn) => {
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            const matchRes = await api.matches.forPost(btn.dataset.matchPost);
            state.matchContext = {
              sourcePostId: btn.dataset.matchPost,
              origin: null,
              destination: null,
              date: filters.departure_date,
              results: matchRes
            };
            window.location.hash = "#/matches";
          } catch (err) {
            showToast(err.message, true);
          } finally {
            btn.disabled = false;
          }
        };
      });

      resultsEl.querySelectorAll("[data-join-group]").forEach((btn) => {
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            await api.groups.join(btn.dataset.joinGroup, { message: "Joined from Term-Break Board" });
            showToast("Join request sent to group organiser");
            window.location.hash = `#/groups/${btn.dataset.joinGroup}`;
          } catch (err) {
            showToast(err.message, true);
          } finally {
            btn.disabled = false;
          }
        };
      });
    } catch (err) {
      resultsEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  container.querySelectorAll("#board-dest-chips .chip").forEach((chip) => {
    chip.onclick = () => {
      container.querySelectorAll("#board-dest-chips .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      filters.destination_type = chip.dataset.type;
      load();
    };
  });

  container.querySelector("#board-date").onchange = (e) => {
    filters.departure_date = e.target.value;
    load();
  };
  container.querySelector("#board-window").onchange = (e) => {
    filters.departure_window = e.target.value;
    load();
  };
  let timer;
  container.querySelector("#board-search").oninput = (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      filters.destination = e.target.value.trim();
      load();
    }, 280);
  };
  container.querySelector("#board-refresh-btn").onclick = load;

  load();
}
