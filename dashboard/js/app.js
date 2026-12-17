// CrashLink Dashboard Core Application Logic (Vanilla JS + Leaflet + Mock Backend)

document.addEventListener('DOMContentLoaded', () => {
  // 1. Enforce Authentication Guard
  const user = AuthService.requireAuth();
  if (!user) return;

  AuthService.initHeaderProfile();
  VoiceService.initUI();

  // State
  let currentFilter = 'active';
  let selectedIncidentId = null;
  let map = null;
  let markersLayer = null;
  let routePolyline = null;

  // Initialize Map
  function initMap() {
    map = L.map('map', { zoomControl: true }).setView([13.0067, 80.2206], 13);

    // Add CartoDB Positron / OpenStreetMap tiles adapted for dark/light themes
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const tileUrl = isDark 
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

    L.tileLayer(tileUrl, {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors & CARTO'
    }).addTo(map);

    markersLayer = L.layerGroup().addTo(map);
    renderMapPins();
  }

  // Render Map Pins (Incidents, Volunteers, Hospitals)
  function renderMapPins() {
    if (!markersLayer) return;
    markersLayer.clearLayers();
    if (routePolyline) {
      map.removeLayer(routePolyline);
      routePolyline = null;
    }

    const incidents = window.MOCK_DATA.incidents || [];
    const volunteers = window.MOCK_DATA.volunteerPool || [];
    const hospitals = window.MOCK_DATA.hospitals || [];

    // 1. Hospitals (Blue markers)
    hospitals.forEach(h => {
      const icon = L.divIcon({
        className: 'custom-map-pin hospital-pin',
        html: '<div style="background:#0284c7;color:#fff;width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(0,0,0,0.3);font-size:14px;">🏥</div>',
        iconSize: [28, 28]
      });
      L.marker([h.lat, h.lng], { icon }).addTo(markersLayer).bindPopup(`<b>Hospital:</b> ${h.name}`);
    });

    // 2. Volunteers (Purple markers)
    volunteers.forEach(v => {
      const icon = L.divIcon({
        className: 'custom-map-pin volunteer-pin',
        html: '<div style="background:#7c3aed;color:#fff;width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(0,0,0,0.3);font-size:13px;">🤝</div>',
        iconSize: [26, 26]
      });
      L.marker([v.lat, v.lng], { icon }).addTo(markersLayer).bindPopup(`<b>Volunteer:</b> ${v.name}`);
    });

    // 3. Incidents
    incidents.forEach(inc => {
      const isSelected = inc.id === selectedIncidentId;
      let color = '#16a34a'; // low
      if (inc.severity_level === 'CRITICAL') color = '#dc2626';
      else if (inc.severity_level === 'HIGH') color = '#ea580c';
      else if (inc.severity_level === 'MEDIUM') color = '#d97706';

      const size = isSelected ? 36 : 30;
      const icon = L.divIcon({
        className: 'custom-map-pin incident-pin',
        html: `<div style="background:${color};color:#fff;width:${size}px;height:${size}px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:3px solid #fff;box-shadow:0 4px 12px rgba(0,0,0,0.4);font-weight:bold;font-size:12px;">🚨</div>`,
        iconSize: [size, size]
      });

      const marker = L.marker([inc.lat, inc.lng], { icon }).addTo(markersLayer);
      marker.on('click', () => {
        selectIncident(inc.id);
      });
      marker.bindPopup(`<b>${inc.id}</b><br>${inc.location}<br>Severity: ${inc.severity_level}`);

      // If selected, draw ambulance route polyline
      if (isSelected && inc.ambulance && inc.ambulance.route) {
        routePolyline = L.polyline(inc.ambulance.route, {
          color: '#2563eb',
          weight: 4,
          dashArray: '6, 6'
        }).addTo(map);
      }
    });
  }

  // Render Incident List in Sidebar
  function renderIncidentList() {
    const listEl = document.getElementById('incidentList');
    if (!listEl) return;

    const incidents = window.MOCK_DATA.incidents || [];
    const filtered = incidents.filter(inc => {
      if (currentFilter === 'active') return inc.status === 'active';
      if (currentFilter === 'resolved') return inc.status === 'resolved';
      return true;
    });

    if (filtered.length === 0) {
      listEl.innerHTML = `<div class="empty-list">No incidents found for filter "${currentFilter}".</div>`;
      return;
    }

    listEl.innerHTML = filtered.map(inc => {
      const isSelected = inc.id === selectedIncidentId;
      return `
        <div class="incident-card sev-${inc.severity_level} ${isSelected ? 'selected' : ''}" data-id="${inc.id}">
          <div class="card-top">
            <span class="sev-badge ${inc.severity_level}">${inc.severity_level} (${inc.severity_score})</span>
            <span class="card-time">${inc.time}</span>
          </div>
          <div class="card-loc">${inc.location}</div>
          <div class="card-meta">
            <span>ID: ${inc.id}</span>
            <span>Status: <strong>${inc.status}</strong></span>
          </div>
        </div>
      `;
    }).join('');

    // Attach click events
    listEl.querySelectorAll('.incident-card').forEach(card => {
      card.addEventListener('click', () => {
        const id = card.getAttribute('data-id');
        selectIncident(id);
      });
    });
  }

  // Select an Incident and Render Details
  function selectIncident(id) {
    selectedIncidentId = id;
    renderIncidentList();
    renderMapPins();
    renderDetailPanel();

    // On mobile, switch to detail tab automatically when selected
    if (window.innerWidth < 768) {
      switchMobileTab('detailPanel');
    }
  }

  // Render Detail Panel
  function renderDetailPanel() {
    const detailEl = document.getElementById('detailPanel');
    if (!detailEl) return;

    const incidents = window.MOCK_DATA.incidents || [];
    const inc = incidents.find(i => i.id === selectedIncidentId);

    if (!inc) {
      detailEl.innerHTML = `
        <div class="empty-detail">
          <i data-lucide="map-pin"></i>
          <p>Select an incident to view live telemetry, sensors & emergency dispatch</p>
        </div>
      `;
      if (typeof lucide !== 'undefined') lucide.createIcons();
      return;
    }

    const isResolved = inc.status === 'resolved';

    detailEl.innerHTML = `
      <div class="detail-header-row">
        <div>
          <span class="sev-badge ${inc.severity_level}">${inc.severity_level} (${inc.severity_score}/100)</span>
          <h2 class="detail-title">${inc.id} — ${inc.location}</h2>
          <p class="card-time">Reported: ${inc.time} | Status: <strong>${inc.status.toUpperCase()}</strong></p>
        </div>
        <div>
          <button id="toggleStatusBtn" class="btn ${isResolved ? 'btn-primary' : 'btn-success'} btn-sm">
            ${isResolved ? 'Reopen Incident' : 'Mark Resolved'}
          </button>
        </div>
      </div>

      <!-- Victim Info -->
      <div class="detail-section">
        <h3><i data-lucide="user"></i> Victim / Driver Profile</h3>
        <p><strong>Name:</strong> ${inc.user.name}</p>
        <p><strong>Blood Group:</strong> ${inc.user.blood_group}</p>
        <p><strong>Emergency Contacts:</strong> ${inc.user.contacts.join(', ')}</p>
      </div>

      <!-- Sensor Summary -->
      <div class="detail-section">
        <h3><i data-lucide="activity"></i> Telemetry & Sensor Summary</h3>
        <div class="sensor-grid">
          <div class="sensor-box">Peak G-Force <strong>${inc.sensor_summary.peak_g} G</strong></div>
          <div class="sensor-box">Gyro Peak <strong>${inc.sensor_summary.gyro_peak}°/s</strong></div>
          <div class="sensor-box">Speed Before <strong>${inc.sensor_summary.speed_before} km/h</strong></div>
          <div class="sensor-box">Speed After <strong>${inc.sensor_summary.speed_after} km/h</strong></div>
          <div class="sensor-box" style="grid-column: span 2">Post-Impact Stillness <strong>${inc.sensor_summary.stillness}</strong></div>
        </div>
      </div>

      <!-- Severity Reasons -->
      <div class="detail-section">
        <h3><i data-lucide="alert-circle"></i> Severity Assessment</h3>
        <ul class="reason-list">
          ${inc.reasons.map(r => `<li><i data-lucide="check"></i> ${r}</li>`).join('')}
        </ul>
      </div>

      <!-- Alert Log -->
      <div class="detail-section">
        <h3><i data-lucide="send"></i> Automated Dispatch & Alert Log</h3>
        ${inc.alerts.map(a => `
          <div class="log-item">
            <strong>[${a.channel}]</strong> Sent to ${a.recipient} — <span style="color:#16a34a;font-weight:600;">${a.status}</span>
          </div>
        `).join('')}
      </div>

      <!-- Bystander Beacon -->
      <div class="detail-section">
        <h3><i data-lucide="users"></i> Bystander Beacon (Within 1km)</h3>
        ${inc.responders.map(res => `
          <div class="volunteer-item">
            <div>
              <strong>${res.name}</strong>
              <div style="font-size:0.72rem;color:var(--muted);">ETA: ${res.eta}</div>
            </div>
            <span class="badge-status">${res.status}</span>
          </div>
        `).join('')}
      </div>

      <!-- Hospital Pre-Alert -->
      <div class="detail-section">
        <h3><i data-lucide="hospital"></i> Hospital Emergency Pre-Alert</h3>
        <div class="prealert-card">
          <p><strong>Assigned Hospital:</strong> ${inc.hospital.name}</p>
          <p><strong>Ambulance Unit:</strong> ${inc.ambulance.unit} (ETA: ${inc.ambulance.eta})</p>
          <p><strong>Pre-Alert Status:</strong> <span id="prealertStatusText" style="color:${inc.hospital.prealertSent ? '#16a34a' : '#d97706'}; font-weight:700;">${inc.hospital.prealertSent ? 'SENT & ACKNOWLEDGED BY ER' : 'PENDING DISPATCH'}</span></p>
        </div>
        <button id="sendPrealertBtn" class="btn btn-primary btn-full" ${inc.hospital.prealertSent ? 'disabled style="opacity:0.7;"' : ''}>
          <i data-lucide="radio"></i> ${inc.hospital.prealertSent ? 'Hospital Pre-Alert Already Sent' : 'Send Hospital Emergency Pre-Alert'}
        </button>
      </div>

      <!-- Audit Trail -->
      <div class="detail-section">
        <h3><i data-lucide="shield-check"></i> Blockchain / Audit Trail</h3>
        <div class="audit-list">
          ${inc.audit.map(au => `<div class="audit-item">• ${au}</div>`).join('')}
        </div>
      </div>
    `;

    if (typeof lucide !== 'undefined') lucide.createIcons();

    // Attach detail event listeners
    const toggleStatusBtn = document.getElementById('toggleStatusBtn');
    if (toggleStatusBtn) {
      toggleStatusBtn.addEventListener('click', () => {
        inc.status = inc.status === 'active' ? 'resolved' : 'active';
        inc.audit.push(`Status changed to ${inc.status} by ${user.name}`);
        VoiceService.speak(`Incident ${inc.id} marked as ${inc.status}.`);
        renderIncidentList();
        renderDetailPanel();
        renderMapPins();
      });
    }

    const sendPrealertBtn = document.getElementById('sendPrealertBtn');
    if (sendPrealertBtn && !inc.hospital.prealertSent) {
      sendPrealertBtn.addEventListener('click', () => {
        // TODO (Backend API): POST /api/v1/incidents/${inc.id}/hospital-prealert
        inc.hospital.prealertSent = true;
        inc.audit.push(`Hospital emergency pre-alert sent to ${inc.hospital.name} by ${user.name}`);
        VoiceService.speak(`Hospital pre-alert transmitted to ${inc.hospital.name}. Trauma team activated.`);
        SosService.showToast(`Hospital Pre-Alert successfully transmitted to ${inc.hospital.name}!`, 'success');
        renderDetailPanel();
      });
    }
  }

  // Initialize Filters
  document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      currentFilter = tab.getAttribute('data-filter');
      renderIncidentList();
    });
  });

  // Simulate New Crash Button
  const simulateBtn = document.getElementById('simulateBtn');
  if (simulateBtn) {
    simulateBtn.addEventListener('click', () => {
      SosService.triggerEmergency((newInc) => {
        currentFilter = 'active';
        document.querySelectorAll('.tab').forEach(t => {
          t.classList.toggle('active', t.getAttribute('data-filter') === 'active');
        });
        selectIncident(newInc.id);
      });
    });
  }

  // Initialize SOS Modal Service
  SosService.init((newInc) => {
    currentFilter = 'active';
    document.querySelectorAll('.tab').forEach(t => {
      t.classList.toggle('active', t.getAttribute('data-filter') === 'active');
    });
    selectIncident(newInc.id);
  });

  // Mobile Bottom Navigation Tab Switching
  function switchMobileTab(targetId) {
    const sections = ['sidebarSection', 'mapSection', 'detailPanel'];
    sections.forEach(secId => {
      const el = document.getElementById(secId);
      if (!el) return;
      if (secId === targetId) {
        el.style.display = 'block';
        el.style.zIndex = '900';
      } else {
        el.style.display = 'none';
      }
    });

    document.querySelectorAll('.nav-tab').forEach(btn => {
      btn.classList.toggle('active', btn.getAttribute('data-target') === targetId);
    });
  }

  document.querySelectorAll('.mobile-bottom-nav .nav-tab').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = btn.getAttribute('data-target');
      switchMobileTab(target);
    });
  });

  // Initial Load
  initMap();
  renderIncidentList();

  const incidents = window.MOCK_DATA.incidents || [];
  if (incidents.length > 0) {
    selectIncident(incidents[0].id);
  }
});
