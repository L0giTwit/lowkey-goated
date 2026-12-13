/* Screen 6 (Shared Group Details) & Screen 7 (Pickup Point Confirmation) */

import { api } from "../api/client.js";
import { SaathRideMap } from "../components/mapView.js";
import { showToast, skeletonCards } from "../components/shell.js";
import { state } from "../store/state.js";
import {
  escapeHtml,
  formatReadableDate,
  formatTime12h,
  icon,
  initials,
  statusPill
} from "../utils/format.js";

/* ---------------- SCREEN 6A: MY GROUPS LIST ---------------- */

export async function renderGroupsList(container) {
  let activeTab = "groups";

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Shared ride groups</h1>
        <p class="page-subtitle">Coordinate group membership, manage join requests, and confirm your common pickup point.</p>
      </div>
      <a href="#/create-plan" class="btn btn-accent">${icon("plus", 16)}<span>Create travel plan</span></a>
    </div>

    <div class="tabs" style="margin-bottom:var(--sp-4)">
      <button type="button" class="active" data-gtab="groups">Active groups</button>
      <button type="button" data-gtab="posts">My travel posts</button>
      <button type="button" data-gtab="requests">Join requests</button>
    </div>

    <div id="groups-tab-body" class="stack">${skeletonCards(3)}</div>
  `;

  const bodyEl = container.querySelector("#groups-tab-body");

  const loadAndDraw = async () => {
    bodyEl.innerHTML = skeletonCards(2);
    try {
      const [groups, postsPage, joinReqs] = await Promise.all([
        api.groups.listMy(),
        api.posts.list(),
        api.groups.myRequests()
      ]);
      state.myGroups = groups;
      state.myPosts = postsPage.items || [];
      state.myJoinRequests = joinReqs;

      if (activeTab === "groups") {
        if (!groups.length) {
          bodyEl.innerHTML = `
            <div class="empty-state">
              <strong>No shared groups yet</strong>
              <p>Search for compatible travellers or browse the term-break board to form or join a group.</p>
              <a href="#/matches" class="btn btn-dark">Explore matches</a>
            </div>`;
          return;
        }
        bodyEl.innerHTML = groups
          .map(
            (g) => `
            <div class="card card-interactive" style="display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap">
              <div style="display:grid;gap:4px">
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                  <strong style="font-size:16px">${escapeHtml(g.destination_name)}</strong>
                  ${statusPill(g.group_status)}
                </div>
                <div class="label-sm tabular">
                  ${escapeHtml(formatReadableDate(g.departure_date))} · ${escapeHtml(formatTime12h(g.departure_window.start))} – ${escapeHtml(formatTime12h(g.departure_window.end))} · ${g.member_count}/${g.preferred_group_size} travellers
                </div>
                ${
                  g.confirmed_pickup_point
                    ? `<div class="label-sm" style="color:var(--success);font-weight:600">Confirmed pickup: ${escapeHtml(g.confirmed_pickup_point.name)}</div>`
                    : ""
                }
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <a href="#/groups/${escapeHtml(g.group_id)}/pickup" class="btn btn-outline btn-sm">Pickup confirmation</a>
                <a href="#/groups/${escapeHtml(g.group_id)}" class="btn btn-dark btn-sm">Open group</a>
              </div>
            </div>`
          )
          .join("");
      } else if (activeTab === "posts") {
        const posts = state.myPosts;
        if (!posts.length) {
          bodyEl.innerHTML = `<div class="empty-state"><strong>No travel posts yet</strong><p>Create your first travel plan to start matching.</p><a href="#/create-plan" class="btn btn-accent">Create travel plan</a></div>`;
          return;
        }
        bodyEl.innerHTML = posts
          .map(
            (p) => `
            <div class="card" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap">
              <div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                  <strong>${escapeHtml(p.origin_area)} → ${escapeHtml(p.destination_name)}</strong>
                  ${statusPill(p.post_status)}
                </div>
                <div class="label-sm tabular">${escapeHtml(formatReadableDate(p.departure_date))} · ${escapeHtml(formatTime12h(p.departure_window_start))} – ${escapeHtml(formatTime12h(p.departure_window_end))} · ${p.approximate_number_of_travellers} seat(s)</div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                ${p.post_status === "PUBLISHED" ? `<button type="button" class="btn btn-accent btn-sm" data-create-grp="${escapeHtml(p.post_id)}">Form group</button>` : ""}
                ${p.post_status === "PUBLISHED" ? `<button type="button" class="btn btn-danger btn-sm" data-cancel-post="${escapeHtml(p.post_id)}">Cancel post</button>` : ""}
              </div>
            </div>`
          )
          .join("");

        bodyEl.querySelectorAll("[data-create-grp]").forEach((b) => {
          b.onclick = async () => {
            b.disabled = true;
            try {
              const g = await api.groups.create({ post_id: b.dataset.createGrp, preferred_group_size: 4 });
              showToast(`Group ${g.group_id} created`);
              window.location.hash = `#/groups/${g.group_id}`;
            } catch (err) {
              showToast(err.message, true);
            } finally {
              b.disabled = false;
            }
          };
        });
        bodyEl.querySelectorAll("[data-cancel-post]").forEach((b) => {
          b.onclick = async () => {
            b.disabled = true;
            try {
              await api.posts.cancel(b.dataset.cancelPost);
              showToast("Travel post cancelled");
              loadAndDraw();
            } catch (err) {
              showToast(err.message, true);
            } finally {
              b.disabled = false;
            }
          };
        });
      } else {
        if (!joinReqs.length) {
          bodyEl.innerHTML = `<div class="empty-state"><strong>No outgoing join requests</strong><p>Requests you send to join existing shared groups appear here.</p></div>`;
          return;
        }
        bodyEl.innerHTML = joinReqs
          .map(
            (r) => `
            <div class="card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
              <div>
                <strong>Group ${escapeHtml(r.group_id)}</strong>
                <div class="label-sm">Request ${escapeHtml(r.request_id)}${r.message ? ` · "${escapeHtml(r.message)}"` : ""}</div>
              </div>
              <div style="display:flex;align-items:center;gap:8px">
                ${statusPill(r.status)}
                <a href="#/groups/${escapeHtml(r.group_id)}" class="btn btn-outline btn-sm">View group</a>
              </div>
            </div>`
          )
          .join("");
      }
    } catch (err) {
      bodyEl.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  container.querySelectorAll("[data-gtab]").forEach((btn) => {
    btn.onclick = () => {
      container.querySelectorAll("[data-gtab]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeTab = btn.dataset.gtab;
      loadAndDraw();
    };
  });

  loadAndDraw();
}

/* ---------------- SCREEN 6B: SHARED GROUP DETAILS ---------------- */

export async function renderGroupDetail(container, groupId) {
  container.innerHTML = `<div class="stack">${skeletonCards(3)}</div>`;

  const load = async () => {
    try {
      const group = await api.groups.get(groupId);
      const isMember = group.member_ids.includes(state.user.user_id);
      const isOrganiser = group.organiser_id === state.user.user_id;

      const [members, proposals, requests] = await Promise.all([
        isMember ? api.groups.members(groupId).catch(() => []) : Promise.resolve([]),
        isMember ? api.pickups.proposals(groupId).catch(() => []) : Promise.resolve([]),
        isOrganiser ? api.groups.groupRequests(groupId).catch(() => []) : Promise.resolve([])
      ]);

      const pendingReqs = requests.filter((r) => r.status === "PENDING");
      const activeProposal = proposals[proposals.length - 1];

      container.innerHTML = `
        <div class="page-header">
          <div>
            <a href="#/groups" class="label-sm" style="display:inline-flex;align-items:center;gap:4px;margin-bottom:6px">${icon("arrowLeft", 14)} Back to groups</a>
            <h1 class="page-title">${escapeHtml(group.destination_name)}</h1>
            <p class="page-subtitle tabular">${escapeHtml(formatReadableDate(group.departure_date))} · ${escapeHtml(formatTime12h(group.departure_window.start))} – ${escapeHtml(formatTime12h(group.departure_window.end))} · Group ${escapeHtml(group.group_id)}</p>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            ${statusPill(group.group_status)}
            ${
              isMember
                ? `<a href="#/groups/${escapeHtml(group.group_id)}/pickup" class="btn btn-accent">Pickup point confirmation ${icon("arrowRight", 15)}</a>`
                : `<button type="button" class="btn btn-accent" id="btn-req-join">Request to join</button>`
            }
          </div>
        </div>

        <div class="grid-2">
          <div class="stack">
            <div class="card stack">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <h2 class="section-heading">Group members</h2>
                <span class="pill tabular">${group.member_count}/${group.preferred_group_size}</span>
              </div>
              ${
                isMember && members.length
                  ? `<div class="stack-sm">
                      ${members
                        .map(
                          (m) => `
                        <div style="display:flex;align-items:center;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--border)">
                          <div style="display:flex;align-items:center;gap:10px">
                            <span class="avatar-circle sm">${escapeHtml(initials(m.full_name))}</span>
                            <div>
                              <div style="font-size:14px;font-weight:600">${escapeHtml(m.full_name)}</div>
                              <div class="label-sm">${escapeHtml(m.campus_affiliation || "Verified campus member")}</div>
                            </div>
                          </div>
                          <span class="pill ${m.role === "ORGANISER" ? "pill-accent" : ""}">${escapeHtml(m.role)}</span>
                        </div>`
                        )
                        .join("")}
                    </div>`
                  : `<div class="banner">Member names and pickup consensus details are visible only to confirmed group members.</div>`
              }

              ${
                isMember && !["CANCELLED", "COMPLETED"].includes(group.group_status)
                  ? `<div style="display:flex;justify-content:flex-end;gap:8px;padding-top:8px">
                      ${
                        isOrganiser
                          ? `<button type="button" class="btn btn-danger btn-sm" id="btn-cancel-grp">Cancel group</button>`
                          : `<button type="button" class="btn btn-outline btn-sm" id="btn-leave-grp">Leave group</button>`
                      }
                    </div>`
                  : ""
              }
            </div>

            ${
              isOrganiser
                ? `<div class="card stack">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                      <h2 class="section-heading">Pending join requests</h2>
                      <span class="pill tabular">${pendingReqs.length}</span>
                    </div>
                    ${
                      pendingReqs.length
                        ? pendingReqs
                            .map(
                              (r) => `
                          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-bottom:1px solid var(--border);flex-wrap:wrap">
                            <div>
                              <div style="font-weight:600;font-size:14px">Campus member ${escapeHtml(r.requester_id)}</div>
                              ${r.message ? `<div class="label-sm">"${escapeHtml(r.message)}"</div>` : ""}
                            </div>
                            <div style="display:flex;gap:8px">
                              <button type="button" class="btn btn-accent btn-sm" data-acc-req="${escapeHtml(r.request_id)}">Accept</button>
                              <button type="button" class="btn btn-danger btn-sm" data-rej-req="${escapeHtml(r.request_id)}">Reject</button>
                            </div>
                          </div>`
                            )
                            .join("")
                        : `<p class="label-sm" style="margin:0">No pending membership requests.</p>`
                    }
                  </div>`
                : ""
            }
          </div>

          <div class="stack">
            <div class="card stack">
              <h2 class="section-heading">Pickup status</h2>
              ${
                group.confirmed_pickup_point
                  ? `<div class="banner banner-success">
                      ${icon("check", 16)}
                      <div>
                        <strong>Confirmed pickup: ${escapeHtml(group.confirmed_pickup_point.name)}</strong><br>
                        <span>${escapeHtml(group.confirmed_pickup_point.approximate_address)}</span>
                      </div>
                    </div>`
                  : activeProposal
                    ? `<div class="banner banner-info">
                        ${icon("mapPin", 16)}
                        <div>
                          <strong>Latest proposal: ${escapeHtml(activeProposal.location_name)}</strong><br>
                          <span>Status: ${escapeHtml(activeProposal.approval_status)} (${activeProposal.approvals.length}/${group.member_count} approved)</span>
                        </div>
                      </div>`
                    : `<p class="label-sm" style="margin:0">No pickup location proposed yet.</p>`
              }
              ${
                isMember
                  ? `<a href="#/groups/${escapeHtml(group.group_id)}/pickup" class="btn btn-dark btn-full">Manage pickup proposals &amp; votes</a>`
                  : ""
              }
            </div>

            <div class="card stack">
              <h2 class="section-heading">Group activity</h2>
              <div class="stack-sm">
                <div class="label-sm">• Group created on <span class="tabular">${escapeHtml(group.created_at.slice(0, 10))}</span></div>
                <div class="label-sm">• Current status: <b>${escapeHtml(group.group_status)}</b></div>
                <div class="label-sm">• Last updated: <span class="tabular">${escapeHtml(group.updated_at.slice(0, 16).replace("T", " "))} UTC</span></div>
              </div>
            </div>
          </div>
        </div>
      `;

      const joinBtn = container.querySelector("#btn-req-join");
      if (joinBtn) {
        joinBtn.onclick = async () => {
          joinBtn.disabled = true;
          try {
            await api.groups.join(groupId, { message: "Requesting to join shared ride group" });
            showToast("Join request submitted");
            load();
          } catch (err) {
            showToast(err.message, true);
          } finally {
            joinBtn.disabled = false;
          }
        };
      }

      const leaveBtn = container.querySelector("#btn-leave-grp");
      if (leaveBtn) {
        leaveBtn.onclick = async () => {
          leaveBtn.disabled = true;
          try {
            await api.groups.leave(groupId);
            showToast("Left group");
            window.location.hash = "#/groups";
          } catch (err) {
            showToast(err.message, true);
          } finally {
            leaveBtn.disabled = false;
          }
        };
      }

      const cancelBtn = container.querySelector("#btn-cancel-grp");
      if (cancelBtn) {
        cancelBtn.onclick = async () => {
          cancelBtn.disabled = true;
          try {
            await api.groups.cancel(groupId);
            showToast("Group cancelled");
            load();
          } catch (err) {
            showToast(err.message, true);
          } finally {
            cancelBtn.disabled = false;
          }
        };
      }

      container.querySelectorAll("[data-acc-req]").forEach((b) => {
        b.onclick = async () => {
          b.disabled = true;
          try {
            await api.groups.acceptRequest(b.dataset.accReq);
            showToast("Member added to group");
            load();
          } catch (err) {
            showToast(err.message, true);
          }
        };
      });

      container.querySelectorAll("[data-rej-req]").forEach((b) => {
        b.onclick = async () => {
          b.disabled = true;
          try {
            await api.groups.rejectRequest(b.dataset.rejReq);
            showToast("Join request rejected");
            load();
          } catch (err) {
            showToast(err.message, true);
          }
        };
      });
    } catch (err) {
      container.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  load();
}

/* ---------------- SCREEN 7: PICKUP POINT CONFIRMATION ---------------- */

export async function renderPickupConfirmation(container, groupId) {
  container.innerHTML = `<div class="stack">${skeletonCards(3)}</div>`;
  let mapView = null;

  const load = async () => {
    try {
      const [group, proposals, approvedPoints] = await Promise.all([
        api.groups.get(groupId),
        api.pickups.proposals(groupId),
        api.pickups.approved()
      ]);
      state.approvedPickups = approvedPoints;
      const isOrganiser = group.organiser_id === state.user.user_id;
      const isConfirmed = group.group_status === "CONFIRMED";

      container.innerHTML = `
        <div class="page-header">
          <div>
            <a href="#/groups/${escapeHtml(groupId)}" class="label-sm" style="display:inline-flex;align-items:center;gap:4px;margin-bottom:6px">${icon("arrowLeft", 14)} Back to group</a>
            <h1 class="page-title">Pickup point confirmation</h1>
            <p class="page-subtitle">Propose and vote on safe, approved public meeting points. Personal residential addresses are never shown.</p>
          </div>
          ${statusPill(group.group_status)}
        </div>

        ${
          isConfirmed && group.confirmed_pickup_point
            ? `<div class="banner banner-success page-enter" style="margin-bottom:var(--sp-4);padding:16px">
                <span style="width:28px;height:28px;border-radius:50%;background:var(--success);color:#fff;display:grid;place-items:center;flex-shrink:0">${icon("check", 16)}</span>
                <div style="flex:1">
                  <strong>Pickup confirmed: ${escapeHtml(group.confirmed_pickup_point.name)}</strong><br>
                  <span>${escapeHtml(group.confirmed_pickup_point.approximate_address)} · Digital trip record created.</span>
                </div>
                <a href="#/trips" class="btn btn-dark btn-sm">View trip</a>
              </div>`
            : ""
        }

        <div class="split-map-layout">
          <div class="stack">
            <div class="card stack">
              <h2 class="section-heading">Group proposals</h2>
              ${
                proposals.length
                  ? proposals
                      .map((p) => {
                        const pct = Math.min(100, Math.round((p.approvals.length / Math.max(1, group.member_count)) * 100));
                        const userApproved = p.approvals.includes(state.user.user_id);
                        const userRejected = p.rejections.includes(state.user.user_id);
                        return `
                          <div class="card" style="background:var(--bg);padding:14px">
                            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                              <div>
                                <strong style="font-size:15px">${escapeHtml(p.location_name)}</strong>
                                <div class="label-sm">${escapeHtml(p.approximate_address)}</div>
                              </div>
                              ${statusPill(p.approval_status)}
                            </div>

                            <div class="approval-bar"><div class="approval-bar-fill" style="width:${pct}%"></div></div>
                            <div class="label-sm tabular" style="display:flex;justify-content:space-between">
                              <span>${p.approvals.length} of ${group.member_count} member(s) approved</span>
                              <span>${p.rejections.length} rejected</span>
                            </div>

                            ${
                              !isConfirmed && group.group_status !== "CANCELLED"
                                ? `<div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">
                                    <button type="button" class="btn ${userApproved ? "btn-dark" : "btn-outline"} btn-sm" data-vote-id="${escapeHtml(p.pickup_proposal_id)}" data-vote="APPROVE">
                                      ${icon("check", 14)}<span>${userApproved ? "Approved" : "Approve"}</span>
                                    </button>
                                    <button type="button" class="btn ${userRejected ? "btn-danger" : "btn-outline"} btn-sm" data-vote-id="${escapeHtml(p.pickup_proposal_id)}" data-vote="REJECT">
                                      ${icon("x", 14)}<span>${userRejected ? "Rejected" : "Reject"}</span>
                                    </button>
                                    ${
                                      isOrganiser && p.approval_status === "APPROVED"
                                        ? `<button type="button" class="btn btn-accent btn-sm" style="margin-left:auto" data-confirm-prop="${escapeHtml(p.pickup_proposal_id)}">Confirm final pickup</button>`
                                        : ""
                                    }
                                  </div>`
                                : ""
                            }
                          </div>
                        `;
                      })
                      .join("")
                  : `<p class="label-sm" style="margin:0">No proposals yet. Select an approved campus meeting location below.</p>`
              }
            </div>

            ${
              !isConfirmed && group.group_status !== "CANCELLED"
                ? `<div class="card stack">
                    <h2 class="section-heading">Propose public pickup point</h2>
                    <div class="field">
                      <label for="pick-approved-select">Approved university / public hubs</label>
                      <select class="select" id="pick-approved-select">
                        ${approvedPoints
                          .map((pt) => `<option value="${escapeHtml(pt.point_id)}">${escapeHtml(pt.name)} — ${escapeHtml(pt.approximate_address)}</option>`)
                          .join("")}
                      </select>
                    </div>
                    <button type="button" class="btn btn-dark btn-full" id="btn-propose-approved">Propose selected location</button>
                  </div>`
                : ""
            }
          </div>

          <div id="pickup-map-mount"></div>
        </div>
      `;

      if (mapView) mapView.destroy();
      mapView = new SaathRideMap(container.querySelector("#pickup-map-mount"));
      const pickupMarkers = approvedPoints.map((pt) => ({
        point_id: pt.point_id,
        latitude: pt.coordinates.latitude,
        longitude: pt.coordinates.longitude,
        label: `${pt.name} (${pt.approximate_address})`
      }));
      const highlighted =
        group.confirmed_pickup_point?.point_id ||
        proposals.find((p) => p.approval_status === "APPROVED")?.pickup_point_id ||
        proposals[proposals.length - 1]?.pickup_point_id ||
        approvedPoints[0]?.point_id;

      mapView.renderData({
        caption: group.confirmed_pickup_point
          ? `Confirmed: ${group.confirmed_pickup_point.name}`
          : "Approved campus & public pickup locations",
        destination: group.destination_coordinates
          ? {
              latitude: group.destination_coordinates.latitude,
              longitude: group.destination_coordinates.longitude,
              label: group.destination_name
            }
          : null,
        pickups: pickupMarkers,
        selectedPickupId: highlighted
      });

      const proposeBtn = container.querySelector("#btn-propose-approved");
      if (proposeBtn) {
        proposeBtn.onclick = async () => {
          const pointId = container.querySelector("#pick-approved-select").value;
          if (!pointId) return;
          proposeBtn.disabled = true;
          try {
            await api.pickups.propose(groupId, { pickup_point_id: pointId });
            showToast("Pickup location proposed");
            load();
          } catch (err) {
            showToast(err.message, true);
          } finally {
            proposeBtn.disabled = false;
          }
        };
      }

      container.querySelectorAll("[data-vote-id]").forEach((btn) => {
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            await api.pickups.vote(groupId, btn.dataset.voteId, btn.dataset.vote);
            showToast(`Vote recorded: ${btn.dataset.vote}`);
            load();
          } catch (err) {
            showToast(err.message, true);
          }
        };
      });

      container.querySelectorAll("[data-confirm-prop]").forEach((btn) => {
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            const res = await api.pickups.confirm(groupId, btn.dataset.confirmProp);
            showToast(`Pickup confirmed · Trip ${res.trip.trip_id} created`);
            load();
          } catch (err) {
            showToast(err.message, true);
          }
        };
      });
    } catch (err) {
      container.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  };

  load();
  return () => {
    if (mapView) mapView.destroy();
  };
}
