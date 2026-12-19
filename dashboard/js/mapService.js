// CrashLink v2 Unified MapService
// Supports: MapLibre GL JS + MapTiler (free), Google Maps (optional), Leaflet/OSM fallback
const MapService = {
  mode: null, // 'google' | 'maplibre' | 'leaflet'
  containerId: null,
  userLocation: null,
  isDark: false,

  googleMapInstance: null,
  googleMarkers: [],
  googlePolylines: [],
  googleCircles: [],

  maplibreMapInstance: null,
  maplibreMarkers: [],
  leafletMapInstance: null,
  leafletMarkersLayer: null,
  leafletRouteLayer: null,
  leafletPrivacyLayer: null,
  leafletLiveLayer: null,

  _onSelectIncident: null,
  _onReady: null,

  getConfig() {
    return window.CRASHLINK_CONFIG || {
      googleMapsApiKey: "",
      mapTilerKey: "",
      mapTilerLightStyle: "",
      mapTilerDarkStyle: "",
      defaultCenter: { lat: 13.0067, lng: 80.2206 },
      defaultZoom: 14
    };
  },

  setUserLocation(lat, lng, accuracy) {
    this.userLocation = { lat, lng, accuracy: accuracy || 20 };
  },

  updateProviderBadge(text) {
    let badge = document.getElementById('mapProviderBadge');
    if (!badge) {
      const mapPanel = document.querySelector('.map-panel');
      if (mapPanel) {
        badge = document.createElement('div');
        badge.id = 'mapProviderBadge';
        badge.className = 'map-badge-status';
        badge.style.cssText = 'position:absolute;bottom:12px;right:12px;z-index:1000;background:var(--bg-card,#fff);color:var(--text-main,#0f172a);padding:5px 10px;border-radius:6px;border:1px solid var(--border-color,#cbd5e1);font-size:0.72rem;font-weight:700;box-shadow:0 2px 8px rgba(0,0,0,0.15);';
        mapPanel.appendChild(badge);
      }
    }
    if (badge) badge.textContent = text;
  },

  hasValidMapTiler() {
    const c = this.getConfig();
    return Boolean(c.mapTilerKey && c.mapTilerKey !== 'PASTE_MAPTILER_KEY_HERE' && c.mapTilerKey.trim().length > 5);
  },

  init(containerId, options = {}) {
    this.containerId = containerId;
    this._onSelectIncident = options.onSelectIncident || null;
    this._onReady = options.onReady || null;
    this.isDark = document.documentElement.getAttribute('data-theme') === 'dark';

    const cfg = this.getConfig();

    if (cfg.googleMapsApiKey && cfg.googleMapsApiKey.trim() !== '') {
      this.mode = 'google';
      this.initGoogle(containerId, options);
    } else if (this.hasValidMapTiler() && typeof maplibregl !== 'undefined') {
      this.mode = 'maplibre';
      this.initMapLibre(containerId, options);
    } else {
      this.mode = 'leaflet';
      this.initLeaflet(containerId, options);
    }
  },

  /* ================= MAPLIBRE + MAPTILER ================= */
  initMapLibre(containerId, options = {}) {
    const cfg = this.getConfig();
    const styleUrl = this.isDark ? cfg.mapTilerDarkStyle : cfg.mapTilerLightStyle;
    const center = [cfg.defaultCenter.lng, cfg.defaultCenter.lat];

    this.updateProviderBadge('MapLibre + MapTiler');

    this.maplibreMapInstance = new maplibregl.Map({
      container: containerId,
      style: styleUrl,
      center,
      zoom: cfg.defaultZoom || 14,
      attributionControl: true
    });

    this.maplibreMapInstance.addControl(new maplibregl.NavigationControl(), 'top-left');

    this.maplibreMapInstance.on('load', () => {
      if (typeof this._onReady === 'function') this._onReady();
      if (options.incidents) {
        this.render(options.incidents, options.volunteers, options.hospitals, options.selectedIncidentId);
      }
    });

    this.maplibreMapInstance.on('error', (e) => {
      console.warn('MapLibre error, falling back to Leaflet:', e?.error?.message || e);
      if (this.maplibreMapInstance) {
        try { this.maplibreMapInstance.remove(); } catch (_) {}
        this.maplibreMapInstance = null;
      }
      this.mode = 'leaflet';
      this.initLeaflet(containerId, options);
    });
  },

  clearMapLibreLayers() {
    if (!this.maplibreMapInstance) return;
    this.maplibreMarkers.forEach(m => { try { m.remove(); } catch (_) {} });
    this.maplibreMarkers = [];

    ['incidents-layer', 'hospitals-layer', 'volunteers-layer', 'route-layer', 'privacy-layer', 'live-layer'].forEach(id => {
      try {
        if (this.maplibreMapInstance.getLayer(id)) this.maplibreMapInstance.removeLayer(id);
        if (this.maplibreMapInstance.getSource(id)) this.maplibreMapInstance.removeSource(id);
      } catch (_) {}
    });
  },

  renderMapLibreData(incidents = [], volunteers = [], hospitals = [], selectedIncidentId = null) {
    if (!this.maplibreMapInstance) return;
    this.clearMapLibreLayers();

    const map = this.maplibreMapInstance;

    // Live user location
    if (this.userLocation) {
      const { lat, lng, accuracy } = this.userLocation;
      const acc = accuracy || 25;
      const metersPerDegLat = 111320;
      const delta = acc / metersPerDegLat;

      const liveCircle = {
        type: 'Feature',
        geometry: {
          type: 'Polygon',
          coordinates: [[
            [lng - delta * 1.4, lat],
            [lng, lat + delta],
            [lng + delta * 1.4, lat],
            [lng, lat - delta],
            [lng - delta * 1.4, lat]
          ]]
        },
        properties: {}
      };

      if (!map.getSource('live-layer')) {
        map.addSource('live-layer', { type: 'geojson', data: liveCircle });
        map.addLayer({
          id: 'live-layer',
          type: 'fill',
          source: 'live-layer',
          paint: { 'fill-color': '#2563eb', 'fill-opacity': 0.15 }
        });
      } else {
        map.getSource('live-layer').setData(liveCircle);
      }

      const liveMarkerEl = document.createElement('div');
      liveMarkerEl.style.cssText = 'width:18px;height:18px;border-radius:50%;background:#2563eb;border:3px solid #fff;box-shadow:0 0 0 4px rgba(37,99,235,0.35);';
      const liveMarker = new maplibregl.Marker({ element: liveMarkerEl })
        .setLngLat([lng, lat])
        .setPopup(new maplibregl.Popup().setHTML('<b>Your Live Location</b>'))
        .addTo(map);
      this.maplibreMarkers.push(liveMarker);
    }

    // Hospitals
    hospitals.forEach(h => {
      const el = document.createElement('div');
      el.textContent = '🏥';
      el.style.cssText = 'width:28px;height:28px;border-radius:50%;background:#0284c7;color:#fff;display:flex;align-items:center;justify-content:center;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,0.3);border:2px solid #fff;';
      const m = new maplibregl.Marker({ element: el })
        .setLngLat([h.lng, h.lat])
        .setPopup(new maplibregl.Popup().setHTML(`<b>Hospital:</b> ${h.name}`))
        .addTo(map);
      this.maplibreMarkers.push(m);
    });

    // Volunteers
    volunteers.forEach(v => {
      const el = document.createElement('div');
      el.textContent = '🤝';
      el.style.cssText = 'width:26px;height:26px;border-radius:50%;background:#7c3aed;color:#fff;display:flex;align-items:center;justify-content:center;font-size:13px;box-shadow:0 2px 8px rgba(0,0,0,0.3);border:2px solid #fff;';
      const m = new maplibregl.Marker({ element: el })
        .setLngLat([v.lng, v.lat])
        .setPopup(new maplibregl.Popup().setHTML(`<b>Volunteer:</b> ${v.name}`))
        .addTo(map);
      this.maplibreMarkers.push(m);
    });

    // Incidents
    incidents.forEach(inc => {
      const isSelected = inc.id === selectedIncidentId;
      let color = '#16a34a';
      if (inc.severity_level === 'CRITICAL') color = '#dc2626';
      else if (inc.severity_level === 'HIGH') color = '#ea580c';
      else if (inc.severity_level === 'MEDIUM') color = '#d97706';

      const el = document.createElement('div');
      el.textContent = '🚨';
      el.style.cssText = `width:${isSelected ? 34 : 28}px;height:${isSelected ? 34 : 28}px;border-radius:50%;background:${color};color:#fff;display:flex;align-items:center;justify-content:center;font-size:14px;border:3px solid #fff;box-shadow:0 2px 10px rgba(0,0,0,0.35);cursor:pointer;`;
      el.onclick = () => {
        if (typeof this._onSelectIncident === 'function') this._onSelectIncident(inc.id);
      };

      const m = new maplibregl.Marker({ element: el })
        .setLngLat([inc.lng, inc.lat])
        .setPopup(new maplibregl.Popup().setHTML(`<b>${inc.id}</b><br>${inc.location}<br>Severity: ${inc.severity_level}`))
        .addTo(map);
      this.maplibreMarkers.push(m);

      // Selected incident: 200m privacy circle + ambulance route
      if (isSelected) {
        const radiusMeters = 200;
        const dLat = radiusMeters / 111320;
        const dLng = radiusMeters / (111320 * Math.cos(inc.lat * Math.PI / 180));
        const circleGeo = {
          type: 'Feature',
          geometry: {
            type: 'Polygon',
            coordinates: [[
              [inc.lng - dLng, inc.lat],
              [inc.lng, inc.lat + dLat],
              [inc.lng + dLng, inc.lat],
              [inc.lng, inc.lat - dLat],
              [inc.lng - dLng, inc.lat]
            ]]
          },
          properties: {}
        };
        map.addSource('privacy-layer', { type: 'geojson', data: circleGeo });
        map.addLayer({
          id: 'privacy-layer',
          type: 'fill',
          source: 'privacy-layer',
          paint: { 'fill-color': '#7c3aed', 'fill-opacity': 0.18, 'fill-outline-color': '#7c3aed' }
        });

        if (inc.ambulance && Array.isArray(inc.ambulance.route) && inc.ambulance.route.length > 1) {
          const routeGeo = {
            type: 'Feature',
            geometry: {
              type: 'LineString',
              coordinates: inc.ambulance.route.map(pt => [pt[1], pt[0]])
            },
            properties: {}
          };
          map.addSource('route-layer', { type: 'geojson', data: routeGeo });
          map.addLayer({
            id: 'route-layer',
            type: 'line',
            source: 'route-layer',
            paint: { 'line-color': '#2563eb', 'line-width': 4, 'line-dasharray': [2, 2] }
          });
        }
      }
    });
  },

  /* ================= GOOGLE MAPS ================= */
  initGoogle(containerId, options = {}) {
    const cfg = this.getConfig();
    const loadGoogle = () => {
      this.updateProviderBadge('Google Maps');
      this.googleMapInstance = new google.maps.Map(document.getElementById(containerId), {
        center: cfg.defaultCenter,
        zoom: cfg.defaultZoom || 14,
        styles: this.isDark ? this.googleDarkStyle() : []
      });
      if (typeof this._onReady === 'function') this._onReady();
    };

    if (window.google && window.google.maps) {
      loadGoogle();
    } else {
      const script = document.createElement('script');
      script.src = `https://maps.googleapis.com/maps/api/js?key=${cfg.googleMapsApiKey}&libraries=places&callback=__crashlinkGoogleInit`;
      script.async = true;
      script.defer = true;
      window.__crashlinkGoogleInit = loadGoogle;
      script.onerror = () => {
        this.mode = 'leaflet';
        this.initLeaflet(containerId, options);
      };
      document.head.appendChild(script);
    }
  },

  googleDarkStyle() {
    return [
      { elementType: 'geometry', stylers: [{ color: '#1e293b' }] },
      { elementType: 'labels.text.fill', stylers: [{ color: '#94a3b8' }] },
      { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#334155' }] },
      { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#0f172a' }] }
    ];
  },

  renderGoogleData(incidents = [], volunteers = [], hospitals = [], selectedIncidentId = null) {
    if (!this.googleMapInstance) return;
    this.googleMarkers.forEach(m => m.setMap(null));
    this.googleMarkers = [];
    this.googlePolylines.forEach(p => p.setMap(null));
    this.googlePolylines = [];
    this.googleCircles.forEach(c => c.setMap(null));
    this.googleCircles = [];

    if (this.userLocation) {
      const { lat, lng, accuracy } = this.userLocation;
      const accCircle = new google.maps.Circle({
        map: this.googleMapInstance,
        center: { lat, lng },
        radius: accuracy || 25,
        fillColor: '#2563eb',
        fillOpacity: 0.15,
        strokeColor: '#2563eb',
        strokeWeight: 1
      });
      this.googleCircles.push(accCircle);

      const liveMarker = new google.maps.Marker({
        position: { lat, lng },
        map: this.googleMapInstance,
        title: 'Your Live Location',
        icon: {
          path: google.maps.SymbolPath.CIRCLE,
          scale: 9,
          fillColor: '#2563eb',
          fillOpacity: 1,
          strokeColor: '#ffffff',
          strokeWeight: 3
        }
      });
      this.googleMarkers.push(liveMarker);
    }

    hospitals.forEach(h => {
      this.googleMarkers.push(new google.maps.Marker({
        position: { lat: h.lat, lng: h.lng },
        map: this.googleMapInstance,
        title: h.name
      }));
    });

    volunteers.forEach(v => {
      this.googleMarkers.push(new google.maps.Marker({
        position: { lat: v.lat, lng: v.lng },
        map: this.googleMapInstance,
        title: v.name
      }));
    });

    incidents.forEach(inc => {
      const isSelected = inc.id === selectedIncidentId;
      let color = '#16a34a';
      if (inc.severity_level === 'CRITICAL') color = '#dc2626';
      else if (inc.severity_level === 'HIGH') color = '#ea580c';
      else if (inc.severity_level === 'MEDIUM') color = '#d97706';

      const marker = new google.maps.Marker({
        position: { lat: inc.lat, lng: inc.lng },
        map: this.googleMapInstance,
        title: `${inc.id}: ${inc.location}`,
        icon: {
          path: google.maps.SymbolPath.CIRCLE,
          scale: isSelected ? 12 : 9,
          fillColor: color,
          fillOpacity: 1,
          strokeColor: '#ffffff',
          strokeWeight: 3
        }
      });
      if (typeof this._onSelectIncident === 'function') {
        marker.addListener('click', () => this._onSelectIncident(inc.id));
      }
      this.googleMarkers.push(marker);

      if (isSelected) {
        this.googleCircles.push(new google.maps.Circle({
          map: this.googleMapInstance,
          center: { lat: inc.lat, lng: inc.lng },
          radius: 200,
          fillColor: '#7c3aed',
          fillOpacity: 0.2,
          strokeColor: '#7c3aed',
          strokeWeight: 2
        }));

        if (inc.ambulance && inc.ambulance.route && inc.ambulance.route.length > 1) {
          const poly = new google.maps.Polyline({
            path: inc.ambulance.route.map(pt => ({ lat: pt[0], lng: pt[1] })),
            geodesic: true,
            strokeColor: '#2563eb',
            strokeOpacity: 0.9,
            strokeWeight: 4
          });
          poly.setMap(this.googleMapInstance);
          this.googlePolylines.push(poly);
        }
      }
    });
  },

  /* ================= LEAFLET FALLBACK ================= */
  initLeaflet(containerId, options = {}) {
    const cfg = this.getConfig();
    this.updateProviderBadge('OpenStreetMap (Fallback)');

    this.leafletMapInstance = L.map(containerId, { zoomControl: true })
      .setView([cfg.defaultCenter.lat, cfg.defaultCenter.lng], cfg.defaultZoom || 14);

    const tileUrl = this.isDark
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

    L.tileLayer(tileUrl, {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors & CARTO'
    }).addTo(this.leafletMapInstance);

    this.leafletMarkersLayer = L.layerGroup().addTo(this.leafletMapInstance);
    this.leafletRouteLayer = L.layerGroup().addTo(this.leafletMapInstance);
    this.leafletPrivacyLayer = L.layerGroup().addTo(this.leafletMapInstance);
    this.leafletLiveLayer = L.layerGroup().addTo(this.leafletMapInstance);

    if (typeof this._onReady === 'function') this._onReady();
  },

  renderLeafletData(incidents = [], volunteers = [], hospitals = [], selectedIncidentId = null) {
    if (!this.leafletMapInstance || !L) return;
    this.leafletMarkersLayer.clearLayers();
    this.leafletRouteLayer.clearLayers();
    this.leafletPrivacyLayer.clearLayers();
    this.leafletLiveLayer.clearLayers();

    if (this.userLocation) {
      const { lat, lng, accuracy } = this.userLocation;
      L.circle([lat, lng], {
        radius: accuracy || 25,
        color: '#2563eb',
        fillColor: '#2563eb',
        fillOpacity: 0.15,
        weight: 1
      }).addTo(this.leafletLiveLayer);

      const liveIcon = L.divIcon({
        className: 'live-location-pin',
        html: '<div style="background:#2563eb;color:#fff;width:28px;height:28px;border-radius:50%;border:3px solid #fff;display:flex;align-items:center;justify-content:center;box-shadow:0 0 10px rgba(37,99,235,0.6);">📍</div>',
        iconSize: [28, 28]
      });
      L.marker([lat, lng], { icon: liveIcon }).addTo(this.leafletLiveLayer).bindPopup('<b>Your Live Location</b>');
    }

    hospitals.forEach(h => {
      const icon = L.divIcon({
        className: 'hospital-pin',
        html: '<div style="background:#0284c7;color:#fff;width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:2px solid #fff;font-size:14px;">🏥</div>',
        iconSize: [28, 28]
      });
      L.marker([h.lat, h.lng], { icon }).addTo(this.leafletMarkersLayer)
        .bindPopup(`<b>Hospital:</b> ${h.name}`);
    });

    volunteers.forEach(v => {
      const icon = L.divIcon({
        className: 'volunteer-pin',
        html: '<div style="background:#7c3aed;color:#fff;width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:2px solid #fff;font-size:13px;">🤝</div>',
        iconSize: [26, 26]
      });
      L.marker([v.lat, v.lng], { icon }).addTo(this.leafletMarkersLayer)
        .bindPopup(`<b>Volunteer:</b> ${v.name}`);
    });

    incidents.forEach(inc => {
      const isSelected = inc.id === selectedIncidentId;
      let color = '#16a34a';
      if (inc.severity_level === 'CRITICAL') color = '#dc2626';
      else if (inc.severity_level === 'HIGH') color = '#ea580c';
      else if (inc.severity_level === 'MEDIUM') color = '#d97706';

      const icon = L.divIcon({
        className: 'incident-pin',
        html: `<div style="background:${color};color:#fff;width:${isSelected ? 34 : 28}px;height:${isSelected ? 34 : 28}px;border-radius:50%;border:3px solid #fff;display:flex;align-items:center;justify-content:center;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,0.3);">🚨</div>`,
        iconSize: [isSelected ? 34 : 28, isSelected ? 34 : 28]
      });

      const marker = L.marker([inc.lat, inc.lng], { icon }).addTo(this.leafletMarkersLayer)
        .bindPopup(`<b>${inc.id}</b><br>${inc.location}<br>Severity: ${inc.severity_level}`);

      marker.on('click', () => {
        if (typeof this._onSelectIncident === 'function') this._onSelectIncident(inc.id);
      });

      if (isSelected) {
        L.circle([inc.lat, inc.lng], {
          radius: 200,
          color: '#7c3aed',
          fillColor: '#7c3aed',
          fillOpacity: 0.2,
          weight: 2
        }).addTo(this.leafletPrivacyLayer);

        if (inc.ambulance && inc.ambulance.route && inc.ambulance.route.length > 1) {
          L.polyline(inc.ambulance.route, {
            color: '#2563eb',
            weight: 4,
            dashArray: '8, 8'
          }).addTo(this.leafletRouteLayer);
        }
      }
    });
  },

  // Unified render function compatible with app.js
  render(incidents = [], volunteers = [], hospitals = [], selectedIncidentId = null) {
    if (this.mode === 'maplibre') {
      this.renderMapLibreData(incidents, volunteers, hospitals, selectedIncidentId);
    } else if (this.mode === 'google') {
      this.renderGoogleData(incidents, volunteers, hospitals, selectedIncidentId);
    } else {
      this.renderLeafletData(incidents, volunteers, hospitals, selectedIncidentId);
    }
  },

  renderPins(incidents, volunteers, hospitals, selectedIncidentId) {
    this.render(incidents, volunteers, hospitals, selectedIncidentId);
  },

  renderMapPins(incidents, volunteers, hospitals, selectedIncidentId) {
    this.render(incidents, volunteers, hospitals, selectedIncidentId);
  },

  // Bystander map rendering for MapLibre/Google/Leaflet
  renderBystander(incident, privacyStage = 'BLURRED') {
    if (!incident) return;
    const { lat, lng } = incident;

    if (this.mode === 'maplibre' && this.maplibreMapInstance) {
      const map = this.maplibreMapInstance;
      this.clearMapLibreLayers();

      if (this.userLocation) {
        const { lat: uLat, lng: uLng } = this.userLocation;
        const el = document.createElement('div');
        el.style.cssText = 'width:18px;height:18px;border-radius:50%;background:#2563eb;border:3px solid #fff;';
        this.maplibreMarkers.push(
          new maplibregl.Marker({ element: el }).setLngLat([uLng, uLat]).addTo(map)
        );
      }

      const incEl = document.createElement('div');
      incEl.textContent = privacyStage === 'BLURRED' ? '🔒' : '🚨';
      incEl.style.cssText = 'width:30px;height:30px;border-radius:50%;background:#dc2626;color:#fff;display:flex;align-items:center;justify-content:center;border:3px solid #fff;';
      this.maplibreMarkers.push(
        new maplibregl.Marker({ element: incEl }).setLngLat([lng, lat]).addTo(map)
      );

      const radiusMeters = 200;
      const dLat = radiusMeters / 111320;
      const dLng = radiusMeters / (111320 * Math.cos(lat * Math.PI / 180));
      const circleGeo = {
        type: 'Feature',
        geometry: {
          type: 'Polygon',
          coordinates: [[
            [lng - dLng, lat], [lng, lat + dLat], [lng + dLng, lat],
            [lng, lat - dLat], [lng - dLng, lat]
          ]]
        },
        properties: {}
      };
      map.addSource('privacy-layer', { type: 'geojson', data: circleGeo });
      map.addLayer({
        id: 'privacy-layer',
        type: 'fill',
        source: 'privacy-layer',
        paint: {
          'fill-color': privacyStage === 'BLURRED' ? '#7c3aed' : '#dc2626',
          'fill-opacity': 0.22
        }
      });
    } else if (this.mode === 'google' && this.googleMapInstance) {
      this.renderGoogleData([incident], [], [], incident.id);
    } else if (this.mode === 'leaflet' && this.leafletMapInstance) {
      this.renderLeafletData([incident], [], [], incident.id);
    }
  },

  updateTheme(isDark) {
    this.isDark = Boolean(isDark);
    const cfg = this.getConfig();

    if (this.mode === 'maplibre' && this.maplibreMapInstance) {
      const styleUrl = this.isDark ? cfg.mapTilerDarkStyle : cfg.mapTilerLightStyle;
      this.maplibreMapInstance.setStyle(styleUrl);
    } else if (this.mode === 'leaflet' && this.leafletMapInstance) {
      const tileUrl = this.isDark
        ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
        : 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

      this.leafletMapInstance.eachLayer(layer => {
        if (layer instanceof L.TileLayer) this.leafletMapInstance.removeLayer(layer);
      });
      L.tileLayer(tileUrl, { maxZoom: 19, attribution: '&copy; OpenStreetMap & CARTO' })
        .addTo(this.leafletMapInstance);
    } else if (this.mode === 'google' && this.googleMapInstance) {
      this.googleMapInstance.setOptions({
        styles: this.isDark ? this.googleDarkStyle() : []
      });
    }
  },

  recenterOnUser() {
    const cfg = this.getConfig();
    const lat = this.userLocation ? this.userLocation.lat : cfg.defaultCenter.lat;
    const lng = this.userLocation ? this.userLocation.lng : cfg.defaultCenter.lng;

    if (this.mode === 'maplibre' && this.maplibreMapInstance) {
      this.maplibreMapInstance.flyTo({ center: [lng, lat], zoom: cfg.defaultZoom || 14 });
    } else if (this.mode === 'google' && this.googleMapInstance) {
      this.googleMapInstance.panTo({ lat, lng });
      this.googleMapInstance.setZoom(cfg.defaultZoom || 14);
    } else if (this.mode === 'leaflet' && this.leafletMapInstance) {
      this.leafletMapInstance.setView([lat, lng], cfg.defaultZoom || 14);
    }
  },

  fitAll(incidents = [], volunteers = [], hospitals = []) {
    const points = [];
    if (this.userLocation) points.push([this.userLocation.lat, this.userLocation.lng]);
    incidents.forEach(i => points.push([i.lat, i.lng]));
    volunteers.forEach(v => points.push([v.lat, v.lng]));
    hospitals.forEach(h => points.push([h.lat, h.lng]));

    if (!points.length) return;

    if (this.mode === 'maplibre' && this.maplibreMapInstance) {
      const bounds = points.reduce((b, p) => b.extend([p[1], p[0]]),
        new maplibregl.LngLatBounds([points[0][1], points[0][0]], [points[0][1], points[0][0]]));
      this.maplibreMapInstance.fitBounds(bounds, { padding: 50, maxZoom: 15 });
    } else if (this.mode === 'google' && this.googleMapInstance) {
      const bounds = new google.maps.LatLngBounds();
      points.forEach(p => bounds.extend({ lat: p[0], lng: p[1] }));
      this.googleMapInstance.fitBounds(bounds);
    } else if (this.mode === 'leaflet' && this.leafletMapInstance) {
      this.leafletMapInstance.fitBounds(points, { padding: [40, 40], maxZoom: 15 });
    }
  }
};

window.MapService = MapService;