/* SaathRide Frontend Application Router & Bootstrap */

import { api } from "./api/client.js";
import { renderShell } from "./components/shell.js";
import { renderAdmin } from "./features/admin.js";
import { renderAuth } from "./features/auth.js";
import { renderBoard } from "./features/board.js";
import { renderCreatePlan } from "./features/createPlan.js";
import { renderDashboard } from "./features/dashboard.js";
import { renderGroupDetail, renderGroupsList, renderPickupConfirmation } from "./features/groups.js";
import { renderMatches } from "./features/matches.js";
import { renderNotifications } from "./features/notifications.js";
import { renderProfile } from "./features/profile.js";
import { renderSafety } from "./features/safety.js";
import { renderTrips } from "./features/trips.js";
import { state } from "./store/state.js";

const rootEl = document.getElementById("app");
let cleanupActiveView = null;

function parseHash() {
  const raw = (window.location.hash || "#/dashboard").slice(1);
  const [pathPart, queryPart] = raw.split("?");
  const path = pathPart.startsWith("/") ? pathPart : `/${pathPart}`;
  return { path, params: new URLSearchParams(queryPart || "") };
}

async function route() {
  if (cleanupActiveView) {
    cleanupActiveView();
    cleanupActiveView = null;
  }

  const { path, params } = parseHash();

  if (!state.user && path !== "/auth") {
    window.location.hash = "#/auth";
    return;
  }

  if (state.user && path === "/auth") {
    window.location.hash = "#/dashboard";
    return;
  }

  if (path === "/auth") {
    renderAuth(rootEl);
    return;
  }

  // Render authenticated shell, then mount screen into #page-content
  rootEl.innerHTML = renderShell(path, '<div id="view-mount"></div>');
  const mount = document.getElementById("view-mount");

  if (path === "/dashboard" || path === "/") {
    cleanupActiveView = await renderDashboard(mount);
  } else if (path === "/board") {
    await renderBoard(mount);
  } else if (path === "/create-plan") {
    renderCreatePlan(mount);
  } else if (path === "/matches") {
    cleanupActiveView = await renderMatches(mount);
  } else if (path === "/groups") {
    await renderGroupsList(mount);
  } else if (path.startsWith("/groups/") && path.endsWith("/pickup")) {
    const groupId = path.split("/")[2];
    cleanupActiveView = await renderPickupConfirmation(mount, groupId);
  } else if (path.startsWith("/groups/")) {
    const groupId = path.split("/")[2];
    await renderGroupDetail(mount, groupId);
  } else if (path === "/trips") {
    await renderTrips(mount);
  } else if (path === "/safety") {
    await renderSafety(mount, params);
  } else if (path === "/notifications") {
    await renderNotifications(mount);
  } else if (path === "/profile") {
    renderProfile(mount);
  } else if (path === "/admin") {
    await renderAdmin(mount);
  } else {
    window.location.hash = "#/dashboard";
  }
}

async function bootstrap() {
  try {
    state.backendHealth = await api.health();
  } catch {
    state.backendHealth = null;
  }

  if (state.token) {
    try {
      state.user = await api.auth.me();
      state.approvedPickups = await api.pickups.approved().catch(() => []);
    } catch {
      state.clearSession();
    }
  }

  window.addEventListener("hashchange", route);
  await route();
}

bootstrap();
