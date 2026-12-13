/* Screen 12: Role-Protected Campus Administration Dashboard */

import { api } from "../api/client.js";
import { openSheet, showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, statusPill } from "../utils/format.js";

export async function renderAdmin(container) {
  if (state.user?.role !== "ADMIN") {
    container.innerHTML = `
      <div class="banner banner-error">
        Access denied. The administration console is restricted strictly to verified university ADMIN accounts.
      </div>
    `;
    return;
  }

  let activeTab = "reports"; // reports | users | pickups

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Campus administration</h1>
        <p class="page-subtitle">Role-protected operational tools for report resolution, account verification, and approved pickup locations.</p>
      </div>
      <button type="button" class="btn btn-outline btn-sm" id="adm-refresh">Refresh</button>
    </div>

    <div class="grid-4" id="adm-stats-grid" style="margin-bottom:var(--sp-4)">
      ${skeletonCards(4)}
    </div>

    <div class="tabs" style="margin-bottom:var(--sp-3)">
      <button type="button" class="active" data-atab="reports">Safety reports</button>
      <button type="button" data-atab="users">Campus users</button>
      <button type="button" data-atab="pickups">Approved pickups</button>
    </div>

    <div class="card" id="adm-table-body">${skeletonCards(2)}</div>
  `;

  const statsEl = container.querySelector("#adm-stats-grid");
  const tableEl = container.querySelector("#adm-table-body");

  const load = async () => {
    try {
      const dash = await api.admin.dashboard();
      statsEl.innerHTML = `
        <div class="card"><span class="label-sm">Verified &amp; total users</span><div class="tabular" style="font-size:26px;font-weight:700;margin-top:4px">${dash.total_users}</div></div>
        <div class="card"><span class="label-sm">Active travel posts</span><div class="tabular" style="font-size:26px;font-weight:700;margin-top:4px">${dash.active_travel_posts}</div></div>
        <div class="card"><span class="label-sm">Active groups / trips</span><div class="tabular" style="font-size:26px;font-weight:700;margin-top:4px">${dash.active_groups} / ${dash.confirmed_trips}</div></div>
        <div class="card"><span class="label-sm">Pending reports</span><div class="tabular" style="font-size:26px;font-weight:700;margin-top:4px">${dash.open_reports + dash.under_review_reports}</div></div>
      `;

      if (activeTab === "reports") {
        const reports = await api.admin.reports();
        tableEl.innerHTML = `
          <div class="table-wrap">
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
                          <td>${escapeHtml(r.category.replaceAll("_", " "))}</td>
                          <td>${escapeHtml(r.description)}</td>
                          <td>${statusPill(r.report_status)}</td>
                          <td><button type="button" class="btn btn-dark btn-sm" data-review-rep="${escapeHtml(r.report_id)}">Review</button></td>
                        </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="5" class="label-sm">No safety reports found.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        `;
        tableEl.querySelectorAll("[data-review-rep]").forEach((btn) => {
          btn.onclick = () => {
            const rep = reports.find((x) => x.report_id === btn.dataset.reviewRep);
            if (!rep) return;
            openSheet(
              `Review report ${rep.report_id}`,
              `
              <form id="adm-rep-form" class="stack">
                <div class="banner">${escapeHtml(rep.description)}</div>
                <div class="field">
                  <label for="adm-rep-st">Status</label>
                  <select class="select" id="adm-rep-st">
                    <option value="UNDER_REVIEW" ${rep.report_status === "UNDER_REVIEW" ? "selected" : ""}>UNDER_REVIEW</option>
                    <option value="RESOLVED" ${rep.report_status === "RESOLVED" ? "selected" : ""}>RESOLVED</option>
                    <option value="DISMISSED" ${rep.report_status === "DISMISSED" ? "selected" : ""}>DISMISSED</option>
                  </select>
                </div>
                <div class="field">
                  <label for="adm-rep-notes">Internal admin notes</label>
                  <textarea class="textarea" id="adm-rep-notes">${escapeHtml(rep.admin_notes || "")}</textarea>
                </div>
                <div class="field">
                  <label for="adm-rep-res">Resolution summary (visible to reporter)</label>
                  <textarea class="textarea" id="adm-rep-res">${escapeHtml(rep.resolution_summary || "")}</textarea>
                </div>
                <button type="submit" class="btn btn-accent btn-full">Save decision</button>
              </form>
              `,
              (bodyEl) => {
                bodyEl.querySelector("#adm-rep-form").onsubmit = async (e) => {
                  e.preventDefault();
                  try {
                    await api.admin.updateReport(rep.report_id, {
                      report_status: bodyEl.querySelector("#adm-rep-st").value,
                      admin_notes: bodyEl.querySelector("#adm-rep-notes").value.trim() || null,
                      resolution_summary: bodyEl.querySelector("#adm-rep-res").value.trim() || null
                    });
                    showToast("Report updated");
                    document.getElementById("sheet-close-btn")?.click();
                    load();
                  } catch (err) {
                    showToast(err.message, true);
                  }
                };
              }
            );
          };
        });
      } else if (activeTab === "users") {
        const users = await api.admin.users();
        tableEl.innerHTML = `
          <div class="table-wrap">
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
                    <td>${statusPill(u.verification_status)}</td>
                    <td style="display:flex;gap:6px">
                      ${u.verification_status !== "VERIFIED" ? `<button type="button" class="btn btn-accent btn-sm" data-verify-u="${escapeHtml(u.user_id)}">Verify</button>` : ""}
                      ${u.verification_status !== "SUSPENDED" && u.user_id !== state.user.user_id ? `<button type="button" class="btn btn-danger btn-sm" data-susp-u="${escapeHtml(u.user_id)}">Suspend</button>` : ""}
                    </td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
        tableEl.querySelectorAll("[data-verify-u]").forEach((b) => {
          b.onclick = async () => {
            try {
              await api.admin.verifyUser(b.dataset.verifyU, "Verified by campus admin");
              showToast("User verified");
              load();
            } catch (err) {
              showToast(err.message, true);
            }
          };
        });
        tableEl.querySelectorAll("[data-susp-u]").forEach((b) => {
          b.onclick = async () => {
            try {
              await api.admin.suspendUser(b.dataset.suspU, "Suspended by campus admin");
              showToast("User suspended");
              load();
            } catch (err) {
              showToast(err.message, true);
            }
          };
        });
      } else {
        const pts = await api.pickups.approved();
        tableEl.innerHTML = `
          <div style="display:flex;justify-content:flex-end;margin-bottom:12px">
            <button type="button" class="btn btn-accent btn-sm" id="adm-add-pkp">Add approved pickup point</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Approximate address</th><th>Category</th><th>Coordinates</th></tr></thead>
              <tbody>
                ${pts
                  .map(
                    (p) => `
                  <tr>
                    <td>${escapeHtml(p.name)}</td>
                    <td>${escapeHtml(p.approximate_address)}</td>
                    <td>${escapeHtml(p.category)}</td>
                    <td class="tabular">${p.coordinates.latitude.toFixed(4)}, ${p.coordinates.longitude.toFixed(4)}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
        tableEl.querySelector("#adm-add-pkp").onclick = () => {
          openSheet(
            "Add approved public pickup point",
            `
            <form id="adm-pkp-form" class="stack">
              <div class="field"><label for="pkp-name">Public landmark name</label><input class="input" id="pkp-name" required placeholder="e.g. Campus Library Plaza"></div>
              <div class="field"><label for="pkp-addr">Approximate public address</label><input class="input" id="pkp-addr" required placeholder="Central Academic Road"></div>
              <div class="grid-2">
                <div class="field"><label for="pkp-lat">Latitude</label><input class="input tabular" id="pkp-lat" type="number" step="0.0001" value="20.1490" required></div>
                <div class="field"><label for="pkp-lon">Longitude</label><input class="input tabular" id="pkp-lon" type="number" step="0.0001" value="85.6720" required></div>
              </div>
              <div class="field">
                <label for="pkp-cat">Category</label>
                <select class="select" id="pkp-cat">
                  <option value="CAMPUS_GATE">CAMPUS_GATE</option>
                  <option value="HOSTEL_HUB">HOSTEL_HUB</option>
                  <option value="TRANSIT_HUB">TRANSIT_HUB</option>
                  <option value="PUBLIC_LANDMARK">PUBLIC_LANDMARK</option>
                </select>
              </div>
              <button type="submit" class="btn btn-accent btn-full">Save pickup point</button>
            </form>
            `,
            (bodyEl) => {
              bodyEl.querySelector("#adm-pkp-form").onsubmit = async (e) => {
                e.preventDefault();
                try {
                  await api.admin.createPickup({
                    name: bodyEl.querySelector("#pkp-name").value.trim(),
                    approximate_address: bodyEl.querySelector("#pkp-addr").value.trim(),
                    coordinates: {
                      latitude: Number(bodyEl.querySelector("#pkp-lat").value),
                      longitude: Number(bodyEl.querySelector("#pkp-lon").value)
                    },
                    category: bodyEl.querySelector("#pkp-cat").value
                  });
                  showToast("Pickup point added");
                  document.getElementById("sheet-close-btn")?.click();
                  load();
                } catch (err) {
                  showToast(err.message, true);
                }
              };
            }
          );
        };
      }
    } catch (err) {
      tableEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  container.querySelectorAll("[data-atab]").forEach((btn) => {
    btn.onclick = () => {
      container.querySelectorAll("[data-atab]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeTab = btn.dataset.atab;
      load();
    };
  });

  container.querySelector("#adm-refresh").onclick = load;
  load();
}
