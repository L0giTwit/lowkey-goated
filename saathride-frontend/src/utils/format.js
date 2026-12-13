/* Formatting utilities, static campus reference data, and Lucide-style SVG icons */

export const CAMPUS_ORIGINS = [
  { id: "orig-hostel-a", label: "Hostel Block A", area: "North Student Residences", lat: 20.1462, lon: 85.6688 },
  { id: "orig-hostel-b", label: "Hostel Block B", area: "Central Student Residences", lat: 20.1478, lon: 85.6704 },
  { id: "orig-hostel-c", label: "Hostel Block C", area: "West Hostel Circle", lat: 20.1455, lon: 85.6675 },
  { id: "orig-hostel-d", label: "Hostel Block D", area: "East Hostel Wing", lat: 20.1470, lon: 85.6695 },
  { id: "orig-faculty-east", label: "Faculty Quarters East", area: "Staff Residential Zone", lat: 20.1515, lon: 85.6750 },
  { id: "orig-admin-block", label: "Campus Administrative Block", area: "Academic Spine", lat: 20.1495, lon: 85.6725 },
  { id: "orig-argul", label: "Argul Enclave", area: "Adjacent Campus Corridor", lat: 20.1610, lon: 85.6875 },
  { id: "orig-cuttack-north", label: "Cuttack North Off-Campus", area: "Off-Campus North", lat: 20.4625, lon: 85.8830 }
];

export const DESTINATIONS = {
  RAILWAY_STATION: [
    { id: "dest-rly-bbs", name: "Bhubaneswar Railway Station", code: "BBS", lat: 20.2669, lon: 85.8435 },
    { id: "dest-rly-khordha", name: "Khordha Road Junction", code: "KUR", lat: 20.1544, lon: 85.7027 }
  ],
  AIRPORT: [
    { id: "dest-air-bbi", name: "Biju Patnaik International Airport", code: "BBI", lat: 20.2444, lon: 85.8178 }
  ]
};

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function initials(name) {
  const parts = String(name || "U").trim().split(/\s+/);
  return parts.slice(0, 2).map((p) => p[0]?.toUpperCase() || "").join("") || "U";
}

export function formatTime12h(hhmm) {
  if (!hhmm || !hhmm.includes(":")) return hhmm || "";
  const [hStr, mStr] = hhmm.split(":");
  const h = Number(hStr);
  const suffix = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 || 12;
  return `${h12}:${mStr} ${suffix}`;
}

export function formatReadableDate(isoDate) {
  if (!isoDate) return "";
  const d = new Date(`${isoDate.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(d.getTime())) return isoDate;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function defaultTermBreakDate() {
  return new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
}

export function statusPill(status) {
  const val = String(status || "");
  let cls = "pill";
  if (["VERIFIED", "CONFIRMED", "COMPLETED", "APPROVED", "ACCEPTED", "RESOLVED"].includes(val)) {
    cls = "pill pill-success";
  } else if (["AWAITING_PICKUP_CONFIRMATION", "PENDING", "PENDING_ADMIN_APPROVAL", "UNDER_REVIEW", "GROUPED", "DEPARTED"].includes(val)) {
    cls = "pill pill-warning";
  } else if (["CANCELLED", "SUSPENDED", "REJECTED", "EXPIRED"].includes(val)) {
    cls = "pill pill-error";
  } else if (["PUBLISHED", "FORMING", "OPEN", "ACKNOWLEDGED"].includes(val)) {
    cls = "pill pill-info";
  }
  return `<span class="${cls}">${escapeHtml(val.replaceAll("_", " "))}</span>`;
}

const ICONS = {
  compass: '<circle cx="12" cy="12" r="9"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  route: '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>',
  mapPin: '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 3.6-6 8-6s8 2 8 6"/>',
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  arrowRight: '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
  arrowLeft: '<line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>',
  train: '<rect x="4" y="3" width="16" height="16" rx="2"/><path d="M4 11h16"/><path d="M12 3v8"/><path d="m8 19-2 3"/><path d="m18 22-2-3"/><path d="M8 15h.01"/><path d="M16 15h.01"/>',
  plane: '<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  clock: '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 14"/>',
  sliders: '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>',
  maximize: '<polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>',
  home: '<path d="M3 9.5L12 3l9 6.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>'
};

export function icon(name, size = 18) {
  const path = ICONS[name] || "";
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}
