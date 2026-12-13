/* Reactive Client State Store & Notification Aggregator */

function defaultApiBase() {
  if (window.SAATHRIDE_API_BASE) return window.SAATHRIDE_API_BASE;
  if (["localhost", "127.0.0.1"].includes(window.location.hostname)) {
    return "http://localhost:8080";
  }
  if (window.location.protocol.startsWith("http")) {
    return window.location.origin;
  }
  return "https://saathride-api.onrender.com";
}

const READ_NOTIFS_KEY = "saathride_read_notifs_v1";

class AppStore {
  constructor() {
    this.apiBase = localStorage.getItem("saathride_api_base") || defaultApiBase();
    this.token = localStorage.getItem("saathride_token") || "";
    this.useOfflineMock = localStorage.getItem("saathride_offline_mock") === "true";
    this.user = null;
    this.backendHealth = null;
    this.approvedPickups = [];
    this.myGroups = [];
    this.myTrips = [];
    this.myReports = [];
    this.myPosts = [];
    this.myJoinRequests = [];
    this.matchContext = {
      sourcePostId: null,
      origin: null,
      destination: null,
      date: null,
      windowStart: "06:00",
      windowEnd: "07:30",
      results: null
    };
    this.readNotifications = new Set(JSON.parse(localStorage.getItem(READ_NOTIFS_KEY) || "[]"));
    this.listeners = new Set();
  }

  subscribe(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  notify() {
    this.listeners.forEach((fn) => fn(this));
  }

  setSession(token, user) {
    this.token = token;
    this.user = user;
    localStorage.setItem("saathride_token", token);
    this.notify();
  }

  clearSession() {
    this.token = "";
    this.user = null;
    this.myGroups = [];
    this.myTrips = [];
    this.myReports = [];
    this.myPosts = [];
    this.myJoinRequests = [];
    localStorage.removeItem("saathride_token");
    this.notify();
  }

  setApiBase(url) {
    this.apiBase = url.trim();
    localStorage.setItem("saathride_api_base", this.apiBase);
    this.notify();
  }

  setOfflineMock(enabled) {
    this.useOfflineMock = Boolean(enabled);
    localStorage.setItem("saathride_offline_mock", String(this.useOfflineMock));
    this.notify();
  }

  markNotificationRead(id) {
    this.readNotifications.add(id);
    localStorage.setItem(READ_NOTIFS_KEY, JSON.stringify([...this.readNotifications]));
    this.notify();
  }

  markAllNotificationsRead(ids) {
    ids.forEach((id) => this.readNotifications.add(id));
    localStorage.setItem(READ_NOTIFS_KEY, JSON.stringify([...this.readNotifications]));
    this.notify();
  }

  deriveNotifications() {
    const items = [];
    for (const g of this.myGroups) {
      if (g.group_status === "AWAITING_PICKUP_CONFIRMATION") {
        items.push({
          id: `notif-pickup-${g.group_id}`,
          category: "Pickup approval",
          title: `Pickup vote needed for ${g.destination_name}`,
          detail: `Group ${g.group_id} (${g.departure_date}) is awaiting pickup confirmation.`,
          route: `#/groups/${g.group_id}/pickup`,
          time: g.updated_at
        });
      } else if (g.group_status === "CONFIRMED") {
        items.push({
          id: `notif-grp-conf-${g.group_id}`,
          category: "Group confirmation",
          title: `Shared group confirmed · ${g.destination_name}`,
          detail: g.confirmed_pickup_point
            ? `Pickup at ${g.confirmed_pickup_point.name} on ${g.departure_date}.`
            : `Confirmed for ${g.departure_date}.`,
          route: `#/groups/${g.group_id}`,
          time: g.updated_at
        });
      }
    }

    for (const r of this.myJoinRequests) {
      if (r.status === "ACCEPTED" || r.status === "REJECTED") {
        items.push({
          id: `notif-req-${r.request_id}-${r.status}`,
          category: "Join request",
          title: `Join request ${r.status.toLowerCase()}`,
          detail: `Your request for group ${r.group_id} was ${r.status.toLowerCase()}.`,
          route: `#/groups/${r.group_id}`,
          time: r.updated_at
        });
      }
    }

    for (const t of this.myTrips) {
      if (t.trip_status === "CONFIRMED") {
        items.push({
          id: `notif-trip-${t.trip_id}`,
          category: "Departure reminder",
          title: `Upcoming trip to ${t.destination.destination_name}`,
          detail: `Scheduled ${t.scheduled_departure} · Pickup: ${t.confirmed_pickup_point.name}.`,
          route: "#/trips",
          time: t.created_at
        });
      }
    }

    for (const rep of this.myReports) {
      items.push({
        id: `notif-rep-${rep.report_id}-${rep.report_status}`,
        category: "Report acknowledgement",
        title: `Safety report ${rep.report_status.toLowerCase().replaceAll("_", " ")}`,
        detail: rep.resolution_summary || `Report ${rep.report_id} is currently ${rep.report_status}.`,
        route: "#/safety",
        time: rep.updated_at
      });
    }

    items.sort((a, b) => String(b.time || "").localeCompare(String(a.time || "")));
    return items.map((item) => ({
      ...item,
      unread: !this.readNotifications.has(item.id)
    }));
  }
}

export const state = new AppStore();
