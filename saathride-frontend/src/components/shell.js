/* Application Shell, Toast Notifications, Bottom-Sheet Modal, and Skeleton Helpers */

import { state } from "../store/state.js";
import { escapeHtml, icon, initials } from "../utils/format.js";

export function showToast(message, isError = false) {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const item = document.createElement("div");
  item.className = `toast-item ${isError ? "error" : ""}`;
  item.innerHTML = `${icon(isError ? "x" : "check", 16)}<span>${escapeHtml(message)}</span>`;
  root.appendChild(item);
  setTimeout(() => {
    item.style.opacity = "0";
    setTimeout(() => item.remove(), 220);
  }, 3200);
}

export function openSheet(title, bodyHtml, onMount = null) {
  const root = document.getElementById("modal-root");
  if (!root) return;
  root.innerHTML = `
    <div class="sheet-backdrop" id="active-sheet-backdrop">
      <div class="sheet-panel" role="dialog" aria-modal="true" aria-labelledby="sheet-title">
        <div class="sheet-grabber" aria-hidden="true"></div>
        <div class="sheet-header">
          <h2 id="sheet-title">${escapeHtml(title)}</h2>
          <button type="button" class="btn btn-ghost btn-sm" id="sheet-close-btn" aria-label="Close">${icon("x", 18)}</button>
        </div>
        <div id="sheet-body">${bodyHtml}</div>
      </div>
    </div>
  `;
  const backdrop = document.getElementById("active-sheet-backdrop");
  const closeBtn = document.getElementById("sheet-close-btn");
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) closeSheet();
  });
  closeBtn.addEventListener("click", closeSheet);
  if (onMount) onMount(document.getElementById("sheet-body"));
}

export function closeSheet() {
  const root = document.getElementById("modal-root");
  if (root) root.innerHTML = "";
}

export function skeletonCards(count = 3) {
  return Array.from({ length: count })
    .map(
      () => `
      <div class="card stack-sm" aria-hidden="true">
        <div class="skeleton" style="height:18px;width:58%"></div>
        <div class="skeleton" style="height:14px;width:82%"></div>
        <div class="skeleton" style="height:12px;width:40%"></div>
      </div>`
    )
    .join("");
}

export function renderShell(activeRoute, contentHtml) {
  const user = state.user;
  const unreadNotifs = state.deriveNotifications().filter((n) => n.unread).length;
  const isAdmin = user?.role === "ADMIN";

  const desktopLinks = [
    { route: "/dashboard", label: "Explore", iconName: "home" },
    { route: "/board", label: "Term-break board", iconName: "calendar" },
    { route: "/matches", label: "Matches", iconName: "compass" },
    { route: "/groups", label: "My groups", iconName: "users" },
    { route: "/trips", label: "My trips", iconName: "route" },
    { route: "/notifications", label: "Notifications", iconName: "bell", badge: unreadNotifs },
    { route: "/safety", label: "Safety", iconName: "shield" },
    { route: "/profile", label: "Profile", iconName: "user" }
  ];
  if (isAdmin) {
    desktopLinks.push({ route: "/admin", label: "Admin", iconName: "settings" });
  }

  const mobileLinks = [
    { route: "/dashboard", label: "Home", iconName: "home" },
    { route: "/board", label: "Explore", iconName: "calendar" },
    { route: "/groups", label: "Groups", iconName: "users" },
    { route: "/trips", label: "Trips", iconName: "route" },
    { route: isAdmin ? "/admin" : "/profile", label: isAdmin ? "Admin" : "Profile", iconName: isAdmin ? "settings" : "user" }
  ];

  const isRouteActive = (r) => activeRoute === r || (r !== "/dashboard" && activeRoute.startsWith(r));

  return `
    <div class="app-shell">
      <aside class="side-rail" aria-label="Primary navigation">
        <div>
          <a href="#/dashboard" class="brand-lockup">
            <span class="brand-mark">${icon("route", 16)}</span>
            <span>
              <span class="brand-name">SaathRide</span>
              <span class="brand-tag">Same route. Shared journey.</span>
            </span>
          </a>

          <a href="#/create-plan" class="btn btn-accent rail-cta">
            ${icon("plus", 16)}
            <span>Create travel plan</span>
          </a>

          <nav class="rail-nav">
            ${desktopLinks
              .map(
                (l) => `
              <a href="#${l.route}" class="nav-item ${isRouteActive(l.route) ? "active" : ""}">
                ${icon(l.iconName, 17)}
                <span>${l.label}</span>
                ${l.badge ? `<span class="nav-badge tabular">${l.badge}</span>` : ""}
              </a>`
              )
              .join("")}
          </nav>
        </div>

        <div class="rail-footer">
          ${state.useOfflineMock ? '<span class="pill pill-warning">Simulated local mode</span>' : ""}
          <a href="#/profile" class="user-chip">
            <span class="avatar-circle">${escapeHtml(initials(user?.full_name))}</span>
            <span class="user-chip-meta">
              <strong>${escapeHtml(user?.full_name || "Campus User")}</strong>
              <span>${escapeHtml(user?.role || "STUDENT")} · ${escapeHtml(user?.verification_status || "")}</span>
            </span>
          </a>
        </div>
      </aside>

      <div class="main-col">
        <header class="mobile-topbar">
          <a href="#/dashboard" style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:17px;letter-spacing:-0.02em">
            <span class="brand-mark" style="width:28px;height:28px">${icon("route", 15)}</span>
            <span>SaathRide</span>
          </a>
          <div style="display:flex;align-items:center;gap:8px">
            <a href="#/notifications" class="btn btn-ghost btn-sm" aria-label="Notifications" style="position:relative;padding:6px 8px">
              ${icon("bell", 18)}
              ${unreadNotifs ? `<span class="pill pill-accent tabular" style="padding:1px 6px;font-size:10px">${unreadNotifs}</span>` : ""}
            </a>
            <a href="#/create-plan" class="btn btn-accent btn-sm">${icon("plus", 15)}<span>Plan</span></a>
          </div>
        </header>

        <main class="page-canvas page-enter" id="page-content">
          ${contentHtml}
        </main>

        <nav class="mobile-bottom-nav" aria-label="Mobile navigation">
          ${mobileLinks
            .map(
              (l) => `
            <a href="#${l.route}" class="mobile-nav-btn ${isRouteActive(l.route) ? "active" : ""}">
              ${icon(l.iconName, 20)}
              <span>${l.label}</span>
            </a>`
            )
            .join("")}
        </nav>
      </div>
    </div>
  `;
}
