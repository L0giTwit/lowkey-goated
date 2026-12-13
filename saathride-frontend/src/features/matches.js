/* Screen 5: Map-Centric Intelligent Matches */

import { api } from "../api/client.js";
import { SaathRideMap } from "../components/mapView.js";
import { showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, formatReadableDate, formatTime12h, icon } from "../utils/format.js";

export async function renderMatches(container) {
  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Intelligent route matches</h1>
        <p class="page-subtitle">Compatible campus travellers ranked by road corridor similarity, timing overlap, and pickup walkability.</p>
      </div>
      <a href="#/create-plan" class="btn btn-outline btn-sm">New travel plan</a>
    </div>

    <div class="card" id="match-post-selector" style="margin-bottom:var(--sp-3);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
      <div class="label-sm" id="match-summary-text">Loading your travel plans…</div>
      <select class="select" id="match-source-select" style="max-width:340px" aria-label="Select travel post to match"></select>
    </div>

    <div class="split-map-layout">
      <div id="matches-list-col" class="stack">
        ${skeletonCards(3)}
      </div>
      <div id="matches-map-mount"></div>
    </div>
  `;

  const mapView = new SaathRideMap(container.querySelector("#matches-map-mount"));
  const listEl = container.querySelector("#matches-list-col");
  const selectEl = container.querySelector("#match-source-select");
  const summaryEl = container.querySelector("#match-summary-text");

  let selectedMatchId = null;
  let activeMatches = [];

  const focusMapOn = (match) => {
    const ctxOrigin = state.matchContext.origin;
    const ctxDest = state.matchContext.destination;
    const origins = [];
    if (ctxOrigin) {
      origins.push({ latitude: ctxOrigin.lat, longitude: ctxOrigin.lon, label: `Your origin: ${ctxOrigin.label}` });
    }
    const pickups = [];
    if (match?.suggested_pickup_point) {
      pickups.push({
        point_id: match.suggested_pickup_point.point_id,
        latitude: match.suggested_pickup_point.latitude,
        longitude: match.suggested_pickup_point.longitude,
        label: `Suggested pickup: ${match.suggested_pickup_point.name}`
      });
    }
    if (match?.alternative_pickup_points) {
      match.alternative_pickup_points.forEach((alt) => {
        pickups.push({
          point_id: alt.point_id,
          latitude: alt.latitude,
          longitude: alt.longitude,
          label: alt.name
        });
      });
    }
    const destination = ctxDest
      ? { latitude: ctxDest.lat, longitude: ctxDest.lon, label: ctxDest.name }
      : pickups[0]
        ? { latitude: pickups[0].latitude, longitude: pickups[0].longitude, label: match?.destination || "Destination" }
        : null;

    mapView.renderData({
      caption: match
        ? `${match.origin_area} → ${match.destination} · ${match.match_score}% match`
        : "Select a match to inspect pickup & route",
      origins,
      destination,
      pickups,
      selectedPickupId: match?.suggested_pickup_point?.point_id || null
    });
  };

  const renderMatchCards = (res, sourcePostId) => {
    activeMatches = res?.matches || [];
    if (!activeMatches.length) {
      summaryEl.textContent = `Evaluated ${res?.total_candidates_evaluated || 0} candidate post(s) · 0 compatible matches`;
      listEl.innerHTML = `
        <div class="empty-state">
          <strong>No compatible route matches found</strong>
          <p>No active university posts currently match your corridor and time window. Try browsing the term-break board.</p>
          <a href="#/board" class="btn btn-dark">Browse term-break board</a>
        </div>
      `;
      focusMapOn(null);
      return;
    }

    summaryEl.textContent = `Evaluated ${res.total_candidates_evaluated} candidate(s) · ${activeMatches.length} compatible route(s)`;
    if (!selectedMatchId || !activeMatches.some((m) => m.post_id === selectedMatchId)) {
      selectedMatchId = activeMatches[0].post_id;
    }
    focusMapOn(activeMatches.find((m) => m.post_id === selectedMatchId) || activeMatches[0]);

    listEl.innerHTML = activeMatches
      .map((m) => {
        const sb = m.score_breakdown;
        const pkp = m.suggested_pickup_point;
        const isSel = m.post_id === selectedMatchId;
        const methodLabel =
          sb.route_similarity_method === "MEASURED_GEOMETRY_CORRIDOR"
            ? "Measured road corridor"
            : "Heuristic corridor estimate";

        return `
          <article class="card card-interactive stack-sm ${isSel ? "selected" : ""}" data-select-match="${escapeHtml(m.post_id)}" tabindex="0">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
              <div>
                <div style="font-weight:700;font-size:16px">${escapeHtml(m.origin_area)} → ${escapeHtml(m.destination)}</div>
                <div class="label-sm tabular">${escapeHtml(formatReadableDate(m.departure_date))} · ${escapeHtml(formatTime12h(m.departure_window.start))} – ${escapeHtml(formatTime12h(m.departure_window.end))}</div>
              </div>
              <span class="pill pill-accent tabular" style="font-weight:700">${m.match_score}% match</span>
            </div>

            <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--text-secondary)" class="tabular">
              <span>Route: <b>${Math.round(sb.route_compatibility_score)}%</b></span>
              <span>Timing: <b>${Math.round(sb.departure_window_score)}%</b> (${sb.time_overlap_minutes}m overlap)</span>
              <span>Pickup: <b>${Math.round(sb.pickup_accessibility_score)}%</b></span>
              <span>Travellers: <b>${m.approximate_number_of_travellers}</b></span>
            </div>

            ${
              pkp
                ? `<div class="banner banner-success" style="justify-content:space-between;align-items:center">
                    <span><strong>Common pickup:</strong> ${escapeHtml(pkp.name)}</span>
                    <span class="tabular" style="white-space:nowrap">~${pkp.estimated_walk_minutes_requester}m / ~${pkp.estimated_walk_minutes_candidate}m walk</span>
                  </div>`
                : ""
            }

            <ul style="margin:0;padding-left:18px;font-size:13px;color:var(--text-secondary)">
              ${(m.match_reasons || []).map((r) => `<li>${escapeHtml(r)}</li>`).join("")}
            </ul>

            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding-top:4px;flex-wrap:wrap">
              <span class="pill">${escapeHtml(methodLabel)}</span>
              ${
                m.active_group_id
                  ? `<button type="button" class="btn btn-dark btn-sm" data-join-grp="${escapeHtml(m.active_group_id)}" data-src-post="${escapeHtml(sourcePostId || "")}">Request to join group</button>`
                  : sourcePostId
                    ? `<button type="button" class="btn btn-accent btn-sm" data-form-grp="${escapeHtml(sourcePostId)}" data-pkp-id="${escapeHtml(pkp?.point_id || "")}">Form shared group</button>`
                    : `<a href="#/create-plan" class="btn btn-outline btn-sm">Publish plan to connect</a>`
              }
            </div>
          </article>
        `;
      })
      .join("");

    listEl.querySelectorAll("[data-select-match]").forEach((card) => {
      const select = (e) => {
        if (e.target.closest("button, a")) return;
        selectedMatchId = card.dataset.selectMatch;
        renderMatchCards(res, sourcePostId);
      };
      card.onclick = select;
      card.onkeydown = (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          select(e);
        }
      };
    });

    listEl.querySelectorAll("[data-form-grp]").forEach((btn) => {
      btn.onclick = async () => {
        btn.disabled = true;
        try {
          const grp = await api.groups.create({
            post_id: btn.dataset.formGrp,
            preferred_group_size: 4,
            proposed_pickup_point_ids: btn.dataset.pkpId ? [btn.dataset.pkpId] : []
          });
          showToast(`Group ${grp.group_id} formed`);
          window.location.hash = `#/groups/${grp.group_id}`;
        } catch (err) {
          showToast(err.message, true);
        } finally {
          btn.disabled = false;
        }
      };
    });

    listEl.querySelectorAll("[data-join-grp]").forEach((btn) => {
      btn.onclick = async () => {
        btn.disabled = true;
        try {
          await api.groups.join(btn.dataset.joinGrp, {
            post_id: btn.dataset.srcPost || null,
            message: "Matched via intelligent route search"
          });
          showToast("Join request sent");
          window.location.hash = `#/groups/${btn.dataset.joinGrp}`;
        } catch (err) {
          showToast(err.message, true);
        } finally {
          btn.disabled = false;
        }
      };
    });
  };

  try {
    const postsRes = await api.posts.list();
    const myActivePosts = (postsRes.items || []).filter((p) => ["PUBLISHED", "GROUPED"].includes(p.post_status));
    state.myPosts = postsRes.items || [];

    if (myActivePosts.length) {
      selectEl.innerHTML =
        (state.matchContext.results && !state.matchContext.sourcePostId
          ? '<option value="__adhoc__">Current ad-hoc search</option>'
          : "") +
        myActivePosts
          .map(
            (p) =>
              `<option value="${escapeHtml(p.post_id)}" ${state.matchContext.sourcePostId === p.post_id ? "selected" : ""}>${escapeHtml(p.origin_area)} → ${escapeHtml(p.destination_name)} (${escapeHtml(p.departure_date)})</option>`
          )
          .join("");
    } else {
      selectEl.innerHTML = '<option value="__adhoc__">Ad-hoc search results</option>';
    }

    selectEl.onchange = async () => {
      const val = selectEl.value;
      if (val === "__adhoc__" && state.matchContext.results) {
        renderMatchCards(state.matchContext.results, null);
        return;
      }
      const chosen = myActivePosts.find((p) => p.post_id === val);
      if (!chosen) return;
      listEl.innerHTML = skeletonCards(2);
      try {
        const res = await api.matches.forPost(chosen.post_id);
        state.matchContext = {
          sourcePostId: chosen.post_id,
          origin: {
            lat: chosen.origin_coordinates.latitude,
            lon: chosen.origin_coordinates.longitude,
            label: chosen.origin_area
          },
          destination: {
            lat: chosen.destination_coordinates.latitude,
            lon: chosen.destination_coordinates.longitude,
            name: chosen.destination_name
          },
          date: chosen.departure_date,
          results: res
        };
        renderMatchCards(res, chosen.post_id);
      } catch (err) {
        showToast(err.message, true);
      }
    };

    if (state.matchContext.results) {
      renderMatchCards(state.matchContext.results, state.matchContext.sourcePostId);
    } else if (myActivePosts.length) {
      const first = myActivePosts[0];
      state.matchContext.sourcePostId = first.post_id;
      state.matchContext.origin = {
        lat: first.origin_coordinates.latitude,
        lon: first.origin_coordinates.longitude,
        label: first.origin_area
      };
      state.matchContext.destination = {
        lat: first.destination_coordinates.latitude,
        lon: first.destination_coordinates.longitude,
        name: first.destination_name
      };
      const res = await api.matches.forPost(first.post_id);
      state.matchContext.results = res;
      renderMatchCards(res, first.post_id);
    } else {
      summaryEl.textContent = "No active travel plans yet";
      listEl.innerHTML = `
        <div class="empty-state">
          <strong>Publish a travel plan to see matches</strong>
          <p>Create your departure plan first or run a quick search from the Home screen.</p>
          <a href="#/create-plan" class="btn btn-accent">Create travel plan</a>
        </div>
      `;
      focusMapOn(null);
    }
  } catch (err) {
    listEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
  }

  return () => mapView.destroy();
}
