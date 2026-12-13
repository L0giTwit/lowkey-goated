/* Screen 4: Create Travel Plan (7-Step Progressive Disclosure Wizard) */

import { api } from "../api/client.js";
import { showToast } from "../components/shell.js";
import { state } from "../store/state.js";
import {
  CAMPUS_ORIGINS,
  DESTINATIONS,
  defaultTermBreakDate,
  escapeHtml,
  formatReadableDate,
  formatTime12h,
  icon
} from "../utils/format.js";

const STEPS = [
  "Select destination",
  "Select origin area",
  "Travel date",
  "Departure window",
  "Number of travellers",
  "Preferred pickup area",
  "Review and publish"
];

export function renderCreatePlan(container) {
  let step = 0;
  const draft = {
    destination_type: "RAILWAY_STATION",
    destIndex: 0,
    originIndex: 0,
    departure_date: defaultTermBreakDate(),
    departure_window_start: "06:00",
    departure_window_end: "07:30",
    approximate_number_of_travellers: 1,
    preferred_pickup_area: "University Main Gate",
    optional_notes: ""
  };

  const renderStepBody = () => {
    const dest = DESTINATIONS[draft.destination_type][draft.destIndex] || DESTINATIONS[draft.destination_type][0];
    const origin = CAMPUS_ORIGINS[draft.originIndex] || CAMPUS_ORIGINS[0];

    if (step === 0) {
      return `
        <div class="stack">
          <div class="tabs full">
            <button type="button" class="${draft.destination_type === "RAILWAY_STATION" ? "active" : ""}" id="wiz-type-rly">Railway Station</button>
            <button type="button" class="${draft.destination_type === "AIRPORT" ? "active" : ""}" id="wiz-type-air">Airport</button>
          </div>
          <div class="stack-sm">
            ${DESTINATIONS[draft.destination_type]
              .map(
                (d, idx) => `
              <button type="button" class="card card-interactive ${draft.destIndex === idx ? "selected" : ""}" data-pick-dest="${idx}" style="text-align:left;display:flex;justify-content:space-between;align-items:center">
                <span>
                  <strong style="display:block;font-size:15px">${escapeHtml(d.name)}</strong>
                  <span class="label-sm">Hub code: ${escapeHtml(d.code)}</span>
                </span>
                ${icon(draft.destination_type === "AIRPORT" ? "plane" : "train", 18)}
              </button>`
              )
              .join("")}
          </div>
        </div>
      `;
    }

    if (step === 1) {
      return `
        <div class="stack-sm">
          <p class="label-sm" style="margin:0 0 4px">Select your approximate campus area (residential door numbers are never collected).</p>
          <div class="grid-2">
            ${CAMPUS_ORIGINS.map(
              (o, idx) => `
              <button type="button" class="card card-interactive ${draft.originIndex === idx ? "selected" : ""}" data-pick-orig="${idx}" style="text-align:left">
                <strong style="display:block;font-size:14px">${escapeHtml(o.label)}</strong>
                <span class="label-sm">${escapeHtml(o.area)}</span>
              </button>`
            ).join("")}
          </div>
        </div>
      `;
    }

    if (step === 2) {
      return `
        <div class="field">
          <label for="wiz-date">Departure date</label>
          <input class="input tabular" id="wiz-date" type="date" min="${new Date().toISOString().slice(0, 10)}" value="${draft.departure_date}">
        </div>
      `;
    }

    if (step === 3) {
      return `
        <div class="stack">
          <div class="grid-2">
            <div class="field">
              <label for="wiz-start">Window start</label>
              <input class="input tabular" id="wiz-start" type="time" value="${draft.departure_window_start}">
            </div>
            <div class="field">
              <label for="wiz-end">Window end</label>
              <input class="input tabular" id="wiz-end" type="time" value="${draft.departure_window_end}">
            </div>
          </div>
          <div class="banner">Choose a realistic departure window (e.g. 60–90 minutes) to improve route matching.</div>
        </div>
      `;
    }

    if (step === 4) {
      return `
        <div class="stack-sm">
          <p class="label-sm" style="margin:0">Approximate number of travellers in your party (1–4):</p>
          <div class="grid-4">
            ${[1, 2, 3, 4]
              .map(
                (n) => `
              <button type="button" class="card card-interactive tabular ${draft.approximate_number_of_travellers === n ? "selected" : ""}" data-pick-cnt="${n}" style="text-align:center;font-weight:700;font-size:18px">
                ${n}
              </button>`
              )
              .join("")}
          </div>
        </div>
      `;
    }

    if (step === 5) {
      const approvedNames = (state.approvedPickups || []).map((p) => p.name);
      return `
        <div class="stack">
          <div class="field">
            <label for="wiz-pickup">Preferred public pickup area</label>
            <input class="input" id="wiz-pickup" value="${escapeHtml(draft.preferred_pickup_area)}" placeholder="e.g. University Main Gate">
          </div>
          ${
            approvedNames.length
              ? `<div class="chip-group">
                  ${approvedNames
                    .map((n) => `<button type="button" class="chip" data-fill-pickup="${escapeHtml(n)}">${escapeHtml(n)}</button>`)
                    .join("")}
                </div>`
              : ""
          }
          <div class="field">
            <label for="wiz-notes">Optional notes (luggage, train/flight timing flexibility)</label>
            <textarea class="textarea" id="wiz-notes" placeholder="e.g. Carrying 1 medium trolley">${escapeHtml(draft.optional_notes)}</textarea>
          </div>
        </div>
      `;
    }

    return `
      <div class="stack">
        <div class="card" style="background:var(--bg)">
          <div class="stack-sm">
            <div><span class="label-sm">Destination</span><div style="font-weight:600">${escapeHtml(dest.name)} (${escapeHtml(draft.destination_type.replaceAll("_", " "))})</div></div>
            <div><span class="label-sm">Origin area</span><div style="font-weight:600">${escapeHtml(origin.label)}</div></div>
            <div class="grid-2">
              <div><span class="label-sm">Date</span><div class="tabular" style="font-weight:600">${escapeHtml(formatReadableDate(draft.departure_date))}</div></div>
              <div><span class="label-sm">Departure window</span><div class="tabular" style="font-weight:600">${escapeHtml(formatTime12h(draft.departure_window_start))} – ${escapeHtml(formatTime12h(draft.departure_window_end))}</div></div>
            </div>
            <div class="grid-2">
              <div><span class="label-sm">Travellers</span><div class="tabular" style="font-weight:600">${draft.approximate_number_of_travellers}</div></div>
              <div><span class="label-sm">Preferred pickup</span><div style="font-weight:600">${escapeHtml(draft.preferred_pickup_area)}</div></div>
            </div>
            ${draft.optional_notes ? `<div><span class="label-sm">Notes</span><div>${escapeHtml(draft.optional_notes)}</div></div>` : ""}
          </div>
        </div>
        <div class="banner banner-info">Publishing makes your coarse area, destination, and window visible to verified members of your university so compatible co-travellers can match with you.</div>
      </div>
    `;
  };

  const draw = () => {
    container.innerHTML = `
      <div style="max-width:660px;margin:0 auto">
        <div class="page-header">
          <div>
            <div class="label-sm tabular">Step ${step + 1} of ${STEPS.length}</div>
            <h1 class="page-title">${STEPS[step]}</h1>
          </div>
          <a href="#/dashboard" class="btn btn-ghost btn-sm">Cancel</a>
        </div>

        <div class="wizard-progress" aria-label="Wizard progress">
          ${STEPS.map((_, i) => `<span class="wizard-step-bar ${i < step ? "done" : i === step ? "active" : ""}"></span>`).join("")}
        </div>

        <div class="card-lg stack page-enter">
          <div id="wiz-body">${renderStepBody()}</div>
          <div style="display:flex;justify-content:space-between;gap:12px;padding-top:12px;border-top:1px solid var(--border)">
            <button type="button" class="btn btn-outline" id="wiz-prev" ${step === 0 ? "disabled" : ""}>
              ${icon("arrowLeft", 16)}
              <span>Back</span>
            </button>
            ${
              step < STEPS.length - 1
                ? `<button type="button" class="btn btn-dark" id="wiz-next"><span>Continue</span>${icon("arrowRight", 16)}</button>`
                : `<button type="button" class="btn btn-accent" id="wiz-publish"><span>Publish &amp; find matches</span>${icon("check", 16)}</button>`
            }
          </div>
        </div>
      </div>
    `;

    // Wire step controls
    const rlyBtn = container.querySelector("#wiz-type-rly");
    const airBtn = container.querySelector("#wiz-type-air");
    if (rlyBtn) rlyBtn.onclick = () => { draft.destination_type = "RAILWAY_STATION"; draft.destIndex = 0; draw(); };
    if (airBtn) airBtn.onclick = () => { draft.destination_type = "AIRPORT"; draft.destIndex = 0; draw(); };

    container.querySelectorAll("[data-pick-dest]").forEach((b) => {
      b.onclick = () => { draft.destIndex = Number(b.dataset.pickDest); draw(); };
    });
    container.querySelectorAll("[data-pick-orig]").forEach((b) => {
      b.onclick = () => { draft.originIndex = Number(b.dataset.pickOrig); draw(); };
    });
    container.querySelectorAll("[data-pick-cnt]").forEach((b) => {
      b.onclick = () => { draft.approximate_number_of_travellers = Number(b.dataset.pickCnt); draw(); };
    });
    container.querySelectorAll("[data-fill-pickup]").forEach((b) => {
      b.onclick = () => {
        draft.preferred_pickup_area = b.dataset.fillPickup;
        const inp = container.querySelector("#wiz-pickup");
        if (inp) inp.value = draft.preferred_pickup_area;
      };
    });

    const persistInputs = () => {
      const d = container.querySelector("#wiz-date");
      if (d) draft.departure_date = d.value;
      const ws = container.querySelector("#wiz-start");
      const we = container.querySelector("#wiz-end");
      if (ws) draft.departure_window_start = ws.value;
      if (we) draft.departure_window_end = we.value;
      const pk = container.querySelector("#wiz-pickup");
      if (pk) draft.preferred_pickup_area = pk.value.trim();
      const nt = container.querySelector("#wiz-notes");
      if (nt) draft.optional_notes = nt.value.trim();
    };

    container.querySelector("#wiz-prev").onclick = () => {
      persistInputs();
      step = Math.max(0, step - 1);
      draw();
    };

    const nextBtn = container.querySelector("#wiz-next");
    if (nextBtn) {
      nextBtn.onclick = () => {
        persistInputs();
        if (step === 2 && !draft.departure_date) {
          showToast("Select a departure date", true);
          return;
        }
        if (step === 3 && draft.departure_window_end <= draft.departure_window_start) {
          showToast("Departure window end must be after start", true);
          return;
        }
        if (step === 5 && draft.preferred_pickup_area.length < 2) {
          showToast("Enter a preferred public pickup area", true);
          return;
        }
        step = Math.min(STEPS.length - 1, step + 1);
        draw();
      };
    }

    const pubBtn = container.querySelector("#wiz-publish");
    if (pubBtn) {
      pubBtn.onclick = async () => {
        pubBtn.disabled = true;
        const dest = DESTINATIONS[draft.destination_type][draft.destIndex];
        const orig = CAMPUS_ORIGINS[draft.originIndex];
        try {
          const post = await api.posts.create({
            origin_area: orig.label,
            origin_coordinates: { latitude: orig.lat, longitude: orig.lon },
            destination_type: draft.destination_type,
            destination_name: dest.name,
            destination_id: dest.id,
            destination_coordinates: { latitude: dest.lat, longitude: dest.lon },
            departure_date: draft.departure_date,
            departure_window_start: draft.departure_window_start,
            departure_window_end: draft.departure_window_end,
            approximate_number_of_travellers: draft.approximate_number_of_travellers,
            preferred_pickup_area: draft.preferred_pickup_area,
            optional_notes: draft.optional_notes || null,
            publish_immediately: true
          });
          showToast("Travel plan published");
          const matchRes = await api.matches.forPost(post.post_id);
          state.matchContext = {
            sourcePostId: post.post_id,
            origin: orig,
            destination: { ...dest, type: draft.destination_type },
            date: draft.departure_date,
            windowStart: draft.departure_window_start,
            windowEnd: draft.departure_window_end,
            results: matchRes
          };
          window.location.hash = "#/matches";
        } catch (err) {
          showToast(err.message, true);
        } finally {
          pubBtn.disabled = false;
        }
      };
    }
  };

  draw();
}
