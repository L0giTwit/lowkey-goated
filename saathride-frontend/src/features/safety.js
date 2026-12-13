/* Screen 9: Report and Safety (Calm, Confidential Incident Reporting) */

import { api } from "../api/client.js";
import { showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, icon, statusPill } from "../utils/format.js";

export async function renderSafety(container, queryParams = new URLSearchParams()) {
  const preTrip = queryParams.get("trip") || "";
  const preGroup = queryParams.get("group") || "";

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Safety &amp; reporting</h1>
        <p class="page-subtitle">Reports are confidential and reviewed by authorised university administrators. Submissions never accuse or penalise automatically.</p>
      </div>
    </div>

    <div class="grid-2">
      <div class="stack">
        <div class="card-lg stack">
          <h2 class="section-heading">Submit a safety report</h2>
          <div id="safety-confirm-banner" class="banner banner-success hidden"></div>

          <form id="safety-report-form" class="stack">
            <div class="field">
              <label for="rep-cat">Category</label>
              <select class="select" id="rep-cat">
                <option value="UNSAFE_PICKUP_POINT">Unsafe pickup point</option>
                <option value="INAPPROPRIATE_BEHAVIOUR">Inappropriate behaviour</option>
                <option value="HARASSMENT">Harassment</option>
                <option value="SUSPICIOUS_TRAVEL_POST">Suspicious travel post</option>
                <option value="FAKE_IDENTITY">Fake identity</option>
                <option value="MISCONDUCT">Misconduct</option>
                <option value="OTHER_SAFETY_CONCERN">Other safety concern</option>
              </select>
            </div>

            <div class="grid-2">
              <div class="field">
                <label for="rep-group">Group reference (optional)</label>
                <input class="input" id="rep-group" value="${escapeHtml(preGroup)}" placeholder="grp-...">
              </div>
              <div class="field">
                <label for="rep-trip">Trip reference (optional)</label>
                <input class="input" id="rep-trip" value="${escapeHtml(preTrip)}" placeholder="trip-...">
              </div>
            </div>

            <div class="field">
              <label for="rep-desc">Description</label>
              <textarea class="textarea" id="rep-desc" required minlength="10" placeholder="Share relevant details calmly and clearly for administrative review (minimum 10 characters)."></textarea>
            </div>

            <button type="submit" class="btn btn-dark btn-full" id="rep-submit-btn">Submit confidential report</button>
          </form>
        </div>

        <div class="banner">
          ${icon("shield", 16)}
          <span>For an immediate physical emergency on or off campus, call national emergency services (<b>112</b>) or your university campus security desk directly.</span>
        </div>
      </div>

      <div class="stack">
        <h2 class="section-heading">Your report history</h2>
        <div id="safety-history-list" class="stack">${skeletonCards(2)}</div>
      </div>
    </div>
  `;

  const listEl = container.querySelector("#safety-history-list");

  const loadHistory = async () => {
    listEl.innerHTML = skeletonCards(2);
    try {
      const reports = await api.reports.listMy();
      state.myReports = reports;
      if (!reports.length) {
        listEl.innerHTML = `<div class="empty-state"><strong>No reports submitted</strong><p>Your submitted safety reports and their review statuses appear here privately.</p></div>`;
        return;
      }
      listEl.innerHTML = reports
        .map(
          (r) => `
          <div class="card stack-sm">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
              <strong style="font-size:14px">${escapeHtml(r.category.replaceAll("_", " "))}</strong>
              ${statusPill(r.report_status)}
            </div>
            <p style="margin:0;font-size:13px;color:var(--text-secondary)">${escapeHtml(r.description)}</p>
            ${r.resolution_summary ? `<div class="banner banner-success" style="padding:8px 10px"><span><strong>Resolution:</strong> ${escapeHtml(r.resolution_summary)}</span></div>` : ""}
            <div class="label-sm tabular">Submitted ${escapeHtml(r.submitted_at.slice(0, 16).replace("T", " "))} · ID ${escapeHtml(r.report_id)}</div>
          </div>`
        )
        .join("");
    } catch (err) {
      listEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  container.querySelector("#safety-report-form").onsubmit = async (e) => {
    e.preventDefault();
    const btn = container.querySelector("#rep-submit-btn");
    btn.disabled = true;
    try {
      const created = await api.reports.submit({
        category: container.querySelector("#rep-cat").value,
        group_id: container.querySelector("#rep-group").value.trim() || null,
        trip_id: container.querySelector("#rep-trip").value.trim() || null,
        description: container.querySelector("#rep-desc").value.trim()
      });
      container.querySelector("#rep-desc").value = "";
      const banner = container.querySelector("#safety-confirm-banner");
      banner.textContent = `Report ${created.report_id} received and queued for confidential administrative review.`;
      banner.classList.remove("hidden");
      showToast("Safety report submitted");
      loadHistory();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  };

  loadHistory();
}
