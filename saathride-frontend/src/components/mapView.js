/* Interactive MapLibre GL JS component with clean fallback corridor rendering */

import { icon } from "../utils/format.js";

const POSITRON_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

export class SaathRideMap {
  constructor(containerEl, { compact = false } = {}) {
    this.container = containerEl;
    this.compact = compact;
    this.map = null;
    this.markers = [];
    this.fallbackMode = false;
    this._lastPayload = null;
    this._initDom();
  }

  _initDom() {
    this.container.className = `map-frame ${this.compact ? "compact" : ""}`;
    this.container.innerHTML = `
      <div class="map-canvas"></div>
      <div class="map-controls">
        <button type="button" class="map-ctrl-btn" data-act="zoom-in" title="Zoom in" aria-label="Zoom in">+</button>
        <button type="button" class="map-ctrl-btn" data-act="zoom-out" title="Zoom out" aria-label="Zoom out">−</button>
        <button type="button" class="map-ctrl-btn" data-act="fit" title="Fit route" aria-label="Fit route">${icon("maximize", 15)}</button>
      </div>
      <div class="map-caption">
        <span class="map-badge" data-role="caption">Campus transit corridor</span>
        <span class="map-badge hidden" data-role="fallback-tag">Corridor schematic (map tiles offline)</span>
      </div>
    `;
    this.canvasEl = this.container.querySelector(".map-canvas");
    this.captionEl = this.container.querySelector('[data-role="caption"]');
    this.fallbackTagEl = this.container.querySelector('[data-role="fallback-tag"]');

    this.container.querySelector('[data-act="zoom-in"]').onclick = () => {
      if (this.map) this.map.zoomIn({ duration: 220 });
    };
    this.container.querySelector('[data-act="zoom-out"]').onclick = () => {
      if (this.map) this.map.zoomOut({ duration: 220 });
    };
    this.container.querySelector('[data-act="fit"]').onclick = () => {
      if (this._lastPayload) this.renderData(this._lastPayload);
    };

    this._tryInitMapLibre();
  }

  _tryInitMapLibre() {
    if (typeof window.maplibregl === "undefined") {
      this.fallbackMode = true;
      return;
    }
    try {
      this.map = new window.maplibregl.Map({
        container: this.canvasEl,
        style: POSITRON_STYLE,
        center: [85.75, 20.20],
        zoom: 11,
        attributionControl: false
      });
      this.map.on("error", () => {
        if (!this.fallbackMode) {
          this.fallbackMode = true;
          this.fallbackTagEl.classList.remove("hidden");
          if (this._lastPayload) this._renderSvgFallback(this._lastPayload);
        }
      });
      this.map.on("load", () => {
        if (this._lastPayload) this._renderOnMapLibre(this._lastPayload);
      });
    } catch {
      this.fallbackMode = true;
      this.fallbackTagEl.classList.remove("hidden");
    }
  }

  renderData(payload) {
    this._lastPayload = payload;
    if (payload.caption) {
      this.captionEl.textContent = payload.caption;
    }
    if (this.fallbackMode || !this.map) {
      this.fallbackTagEl.classList.remove("hidden");
      this._renderSvgFallback(payload);
      return;
    }
    if (this.map.isStyleLoaded()) {
      this._renderOnMapLibre(payload);
    } else {
      this._renderSvgFallback(payload);
    }
  }

  _clearMarkers() {
    this.markers.forEach((m) => m.remove());
    this.markers = [];
  }

  _makeDotMarker(color, border = "#FFFFFF", size = 14) {
    const el = document.createElement("div");
    el.style.width = `${size}px`;
    el.style.height = `${size}px`;
    el.style.borderRadius = "50%";
    el.style.background = color;
    el.style.border = `2.5px solid ${border}`;
    el.style.boxShadow = "0 2px 8px rgba(0,0,0,0.22)";
    return el;
  }

  _renderOnMapLibre({ origins = [], destination = null, pickups = [], selectedPickupId = null }) {
    if (!this.map) return;
    this._clearMarkers();

    const bounds = new window.maplibregl.LngLatBounds();
    let hasPoint = false;

    origins.forEach((o) => {
      const m = new window.maplibregl.Marker({ element: this._makeDotMarker("#111111", "#FFFFFF", 14) })
        .setLngLat([o.longitude, o.latitude])
        .setPopup(new window.maplibregl.Popup({ offset: 14 }).setText(o.label || "Origin"))
        .addTo(this.map);
      this.markers.push(m);
      bounds.extend([o.longitude, o.latitude]);
      hasPoint = true;
    });

    if (destination) {
      const destEl = document.createElement("div");
      destEl.style.width = "14px";
      destEl.style.height = "14px";
      destEl.style.borderRadius = "3px";
      destEl.style.background = "#111111";
      destEl.style.border = "2.5px solid #B7E45B";
      const m = new window.maplibregl.Marker({ element: destEl })
        .setLngLat([destination.longitude, destination.latitude])
        .setPopup(new window.maplibregl.Popup({ offset: 14 }).setText(destination.label || "Destination"))
        .addTo(this.map);
      this.markers.push(m);
      bounds.extend([destination.longitude, destination.latitude]);
      hasPoint = true;
    }

    pickups.forEach((p) => {
      const isSelected = p.point_id && p.point_id === selectedPickupId;
      const m = new window.maplibregl.Marker({
        element: this._makeDotMarker(isSelected ? "#B7E45B" : "#137345", "#111111", isSelected ? 18 : 13)
      })
        .setLngLat([p.longitude, p.latitude])
        .setPopup(new window.maplibregl.Popup({ offset: 14 }).setText(p.label || "Pickup point"))
        .addTo(this.map);
      this.markers.push(m);
      bounds.extend([p.longitude, p.latitude]);
      hasPoint = true;
    });

    // Corridor line from primary origin -> destination
    if (origins.length && destination && this.map.getSource("saathride-corridor")) {
      this.map.getSource("saathride-corridor").setData({
        type: "Feature",
        geometry: {
          type: "LineString",
          coordinates: [
            [origins[0].longitude, origins[0].latitude],
            [destination.longitude, destination.latitude]
          ]
        }
      });
    } else if (origins.length && destination) {
      this.map.addSource("saathride-corridor", {
        type: "geojson",
        data: {
          type: "Feature",
          geometry: {
            type: "LineString",
            coordinates: [
              [origins[0].longitude, origins[0].latitude],
              [destination.longitude, destination.latitude]
            ]
          }
        }
      });
      this.map.addLayer({
        id: "saathride-corridor-line",
        type: "line",
        source: "saathride-corridor",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#111111", "line-width": 3.5, "line-dasharray": [2, 1.5] }
      });
    }

    if (hasPoint) {
      this.map.fitBounds(bounds, { padding: 54, maxZoom: 13.5, duration: 450 });
    }
  }

  _renderSvgFallback({ origins = [], destination = null, pickups = [], selectedPickupId = null }) {
    const allPts = [...origins, ...(destination ? [destination] : []), ...pickups];
    if (!allPts.length) {
      this.canvasEl.innerHTML = `<svg viewBox="0 0 600 320" width="100%" height="100%" preserveAspectRatio="xMidYMid slice"><rect width="600" height="320" fill="#ECECE8"/></svg>`;
      return;
    }

    const lats = allPts.map((p) => p.latitude);
    const lons = allPts.map((p) => p.longitude);
    const minLat = Math.min(...lats) - 0.02;
    const maxLat = Math.max(...lats) + 0.02;
    const minLon = Math.min(...lons) - 0.02;
    const maxLon = Math.max(...lons) + 0.02;

    const px = (lon) => 70 + ((lon - minLon) / Math.max(0.002, maxLon - minLon)) * 460;
    const py = (lat) => 255 - ((lat - minLat) / Math.max(0.002, maxLat - minLat)) * 185;

    const grid = [];
    for (let x = 40; x < 600; x += 55) grid.push(`<line x1="${x}" y1="0" x2="${x}" y2="320" stroke="#E0E0DA" stroke-width="1"/>`);
    for (let y = 30; y < 320; y += 50) grid.push(`<line x1="0" y1="${y}" x2="600" y2="${y}" stroke="#E0E0DA" stroke-width="1"/>`);

    let lines = "";
    if (destination) {
      const dx = px(destination.longitude);
      const dy = py(destination.latitude);
      origins.forEach((o, idx) => {
        const ox = px(o.longitude);
        const oy = py(o.latitude);
        const cx = (ox + dx) / 2;
        const cy = Math.min(oy, dy) - (26 + idx * 14);
        lines += `<path d="M ${ox} ${oy} Q ${cx} ${cy} ${dx} ${dy}" fill="none" stroke="${idx === 0 ? "#111111" : "#696969"}" stroke-width="${idx === 0 ? 3 : 2}" stroke-dasharray="${idx === 0 ? "none" : "5 5"}"/>`;
      });
    }

    const originDots = origins
      .map((o, idx) => `<circle cx="${px(o.longitude)}" cy="${py(o.latitude)}" r="${idx === 0 ? 7 : 5.5}" fill="#FFFFFF" stroke="#111111" stroke-width="2.8"/>`)
      .join("");

    const destDot = destination
      ? `<rect x="${px(destination.longitude) - 7}" y="${py(destination.latitude) - 7}" width="14" height="14" rx="3" fill="#111111" stroke="#B7E45B" stroke-width="2.5"/>`
      : "";

    const pickupDots = pickups
      .map((p) => {
        const sel = p.point_id && p.point_id === selectedPickupId;
        return `<circle cx="${px(p.longitude)}" cy="${py(p.latitude)}" r="${sel ? 9 : 6}" fill="${sel ? "#B7E45B" : "#137345"}" stroke="#111111" stroke-width="2"/>`;
      })
      .join("");

    this.canvasEl.innerHTML = `
      <svg viewBox="0 0 600 320" width="100%" height="100%" preserveAspectRatio="xMidYMid slice">
        <rect width="600" height="320" fill="#ECECE8"/>
        ${grid.join("")}
        ${lines}
        ${originDots}
        ${pickupDots}
        ${destDot}
      </svg>
    `;
  }

  destroy() {
    this._clearMarkers();
    if (this.map) {
      this.map.remove();
      this.map = null;
    }
  }
}
