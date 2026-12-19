// CrashLink v2 Dashboard Core Application Logic (Vanilla JS + Leaflet + Mock Backend)

document.addEventListener('DOMContentLoaded', () => {
  const user = AuthService.requireAuth();
  if (!user) return;

  AuthService.initHeaderProfile();
  VoiceService.initUI();
  SosService.init((newInc) => {
    selectIncident(newInc.id);
    renderIncidentList();
    renderMapPins();
  });

  // State
  let currentFilter = 'active';
  let selectedIncidentId = window.MOCK_DATA.incidents[0] ? window.MOCK_DATA.incidents[0].id : null;
  let map = null;
  let markersLayer = null;
  let routePolyline = null;
  let privacyCircle = null;

  // Initialize Map
  function initMap() {
    map = L.map('map', { zoomControl: true }).setView([13.0067, 80.2206], 13);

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

  // Render Map Pins (Incidents, Hospitals, Volunteers, Privacy Zone, Ambulance Route)
  function renderMapPins() {
    if (!markersLayer) return;
    markersLayer.clearLayers();
    if (routePolyline) {
      map.removeLayer(routePolyline);
      routePolyline = null;
    }
    if (privacyCircle) {
      map.removeLayer(privacyCircle);
      privacyCircle = null;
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
      L.marker([h.lat, h.lng], { icon }).addTo(markersLayer).bindPopup(`<b>Hospital:</b> ${h.name}<br>Capabilities: ${h.capabilities.join(', ')}`);
    });

    // 2. Volunteers (Purple markers)
    volunteers.forEach(v => {
      const icon = L.divIcon({
        className: 'custom-map-pin volunteer-pin',
        html: '<div style="background:#7c3aed;color:#fff;width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(0,0,0,0.3);font-size:13px;">🤝</div>',
        iconSize: [26, 26]
      });
      L.marker([v.lat, v.lng], { icon }).addTo(markersLayer).bindPopup(`<b>Volunteer:</b> ${v.name}<br>Skills: ${v.skills.join(', ')}`);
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

      // If selected incident is active, draw blurred privacy circle (~200m) & ambulance route
      if (isSelected) {
        if (inc.status === 'active') {
          privacyCircle = L.circle([inc.lat, inc.lng], {
            radius: 200,
            color: '#7c3aed',
            fillColor: '#7c3aed',
            fillOpacity: 0.2,
            weight: 2,
            dashArray: '5, 5'
          }).addTo(map);
        }

        if (inc.ambulance && inc.ambulance.route && inc.ambulance.route.length > 0) {
          routePolyline = L.polyline(inc.ambulance.route, {
            color: '#2563eb',
            weight: 4,
            dashArray: '6, 6'
          }).addTo(map);
        }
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
      listEl.innerHTML = `<div class="empty-list" style="padding:16px;text-align:center;color:var(--text-muted);">No incidents found for filter "${currentFilter}".</div>`;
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
            <span>Filter: <strong style="color:var(--primary);">${inc.drop_filter_status || 'PASS'}</strong></span>
          </div>
        </div>
      `;
    }).join('');

    listEl.querySelectorAll('.incident-card').forEach(card => {
      card.addEventListener('click', () => {
        const id = card.getAttribute('data-id');
        selectIncident(id);
        // On mobile, switch to detail panel tab automatically
        if (window.innerWidth <= 768) {
          switchMobileTab('detailPanel');
        }
      });
    });
  }

  // Select Incident
  function selectIncident(id) {
    selectedIncidentId = id;
    renderIncidentList();
    renderMapPins();
    renderDetailPanel();
  }

  // Render Right Detail Panel
  function renderDetailPanel() {
    const panel = document.getElementById('detailPanel');
    if (!panel) return;

    const incidents = window.MOCK_DATA.incidents || [];
    const inc = incidents.find(i => i.id === selectedIncidentId);

    if (!inc) {
      panel.innerHTML = `
        <div class="empty-detail">
          <i data-lucide="map-pin"></i>
          <p>Select an incident to view live telemetry, Golden-Hour timeline & hospital pre-alert</p>
        </div>
      `;
      if (typeof lucide !== 'undefined') lucide.createIcons();
      return;
    }

    // Build timeline HTML
    const timeline = inc.golden_hour_timeline || {};
    const timelineHtml = Object.keys(timeline).map(key => {
      const step = timeline[key];
      return `
        <div class="timeline-step">
          <i data-lucide="check-circle-2"></i>
          <span class="time-badge">${step.time}</span>
          <span>${step.label}</span>
        </div>
      `;
    }).join('');

    // Build factors HTML
    const factorsHtml = (inc.severity_factors || []).map(f => `<li>${f}</li>`).join('');

    // Build SMS Fallback Payload
    const smsFormat = window.MOCK_DATA.sms_fallback_format || "CRASHLINK|lat:{lat}|lng:{lng}|sev:{sev}|ts:{ts}|uid:{uid}";
    const smsPayload = smsFormat
      .replace('{lat}', inc.lat)
      .replace('{lng}', inc.lng)
      .replace('{severity}', inc.severity_level)
      .replace('{timestamp}', Date.now())
      .replace('{userId}', inc.user.name.replace(/\s+/g, '_').toUpperCase());

    // Build responders HTML
    const respondersHtml = (inc.responders || []).map(r => `
      <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.8rem; padding:4px 0; border-bottom:1px solid var(--border-color);">
        <span><b>${r.name}</b> (${r.role_tag})</span>
        <span>Status: <strong>${r.status}</strong> (ETA: ${r.eta})</span>
      </div>
    `).join('');

    // Build hospital readiness HTML
    const readiness = inc.hospital.readiness || {};

    panel.innerHTML = `
      <div class="detail-header">
        <div class="detail-title">
          <h3>${inc.id} — ${inc.location}</h3>
          <p>Status: <strong style="text-transform:uppercase;">${inc.status}</strong> | Severity Score: <strong>${inc.severity_score}/100</strong></p>
        </div>
        ${inc.status === 'active' ? `<button id="markResolvedBtn" class="btn btn-success btn-sm"><i data-lucide="check"></i> Mark Resolved</button>` : `<span class="sev-badge LOW">RESOLVED</span>`}
      </div>

      <!-- 1. Golden-Hour Timeline Visual -->
      <div class="section-box">
        <h4><i data-lucide="clock" style="color:var(--primary);"></i> Golden-Hour Response Timeline (T+0s → T+120s)</h4>
        <div class="timeline-list">
          ${timelineHtml}
        </div>
      </div>

      <!-- 2. False-Positive Filter Badge -->
      <div class="section-box">
        <h4><i data-lucide="shield-check" style="color:var(--sev-low);"></i> False-Positive Filter Status</h4>
        <p style="font-size:0.8rem;">Filter Result: <span class="sev-badge LOW">${inc.drop_filter_status || 'PASS'}</span> (Passed phone drop & pothole secondary collision guards).</p>
      </div>

      <!-- 3. Severity Factors -->
      <div class="section-box">
        <h4><i data-lucide="sliders" style="color:var(--sev-high);"></i> Severity & Corridor Multipliers</h4>
        <ul style="font-size:0.8rem; padding-left:16px; display:flex; flex-direction:column; gap:4px; color:var(--text-muted);">
          ${factorsHtml}
        </ul>
      </div>

      <!-- 4. Victim Profile & Good Samaritan Note -->
      <div class="section-box">
        <h4><i data-lucide="user" style="color:var(--accent-purple);"></i> Victim Profile & Good Samaritan Protection</h4>
        <div style="font-size:0.8rem; display:flex; flex-direction:column; gap:4px;">
          <div><b>Name:</b> ${inc.user.name} | <b>Blood Group:</b> <span style="color:var(--sev-critical); font-weight:bold;">${inc.user.blood_group}</span></div>
          <div><b>Emergency Contacts:</b> ${inc.user.contacts.join(', ')}</div>
          <div style="background:rgba(124,58,237,0.1); border:1px solid var(--accent-purple); padding:6px; border-radius:4px; margin-top:4px;">
            ⚖️ <i>${inc.user.good_samaritan_note}</i>
          </div>
        </div>
      </div>

      <!-- 5. Sensor Telemetry Boxes -->
      <div class="section-box">
        <h4><i data-lucide="activity" style="color:var(--primary);"></i> Sensor Telemetry Summary</h4>
        <div class="telemetry-grid">
          <div class="telemetry-card">
            <div class="t-label">Peak G-Force</div>
            <div class="t-val">${inc.sensor_summary.peak_g} G</div>
          </div>
          <div class="telemetry-card">
            <div class="t-label">Gyro Peak</div>
            <div class="t-val">${inc.sensor_summary.gyro_peak}°/s</div>
          </div>
          <div class="telemetry-card">
            <div class="t-label">Speed Before / After</div>
            <div class="t-val">${inc.sensor_summary.speed_before} → ${inc.sensor_summary.speed_after} km/h</div>
          </div>
          <div class="telemetry-card">
            <div class="t-label">Post-Impact Stillness</div>
            <div class="t-val">${inc.sensor_summary.post_impact_stillness}</div>
          </div>
        </div>
      </div>

      <!-- 6. Low-Bandwidth SMS Fallback -->
      <div class="section-box">
        <h4><i data-lucide="message-square" style="color:var(--accent-blue);"></i> Low-Bandwidth SMS Fallback Payload</h4>
        <p style="font-size:0.75rem; color:var(--text-muted);">Compressed fallback string sent via GSM when cellular data is poor:</p>
        <div class="sms-fallback-box">${smsPayload}</div>
        <button id="copySmsBtn" class="btn btn-outline btn-sm" style="margin-top:4px;"><i data-lucide="copy"></i> Copy SMS Fallback Payload</button>
      </div>

      <!-- 7. Bystander Responders -->
      <div class="section-box">
        <h4><i data-lucide="users" style="color:var(--accent-purple);"></i> Multi-Hop Bystander Responders</h4>
        <div style="display:flex; flex-direction:column; gap:4px;">
          ${respondersHtml || '<p style="font-size:0.8rem; color:var(--text-muted);">No responders assigned yet.</p>'}
        </div>
      </div>

      <!-- 8. Hospital Pre-Alert & Readiness Checklist -->
      <div class="section-box">
        <h4><i data-lucide="hospital" style="color:var(--accent-blue);"></i> Capability-Matched Hospital Pre-Alert</h4>
        <p style="font-size:0.8rem; font-weight:600;">${inc.hospital.name}</p>
        <p style="font-size:0.75rem; color:var(--text-muted);">Capabilities: ${inc.hospital.capabilities.join(', ')}</p>
        
        <div class="readiness-list" style="margin-top:6px;">
          <label class="readiness-item"><input type="checkbox" id="readinessBay" ${readiness.trauma_bay ? 'checked' : ''} /> Trauma Bay Reserved</label>
          <label class="readiness-item"><input type="checkbox" id="readinessCt" ${readiness.ct_standby ? 'checked' : ''} /> CT Scanner Standby</label>
          <label class="readiness-item"><input type="checkbox" id="readinessBlood" ${readiness.blood_bank ? 'checked' : ''} /> Blood Bank (${inc.user.blood_group}) Alerted</label>
        </div>

        <button id="sendPrealertBtn" class="btn btn-primary btn-sm" style="margin-top:8px;">
          <i data-lucide="send"></i> ${inc.hospital.prealertSent ? 'Pre-Alert Sent (Resend)' : 'Send Hospital Pre-Alert Handshake'}
        </button>
      </div>

      <!-- 9. Ambulance Route & Handover PIN -->
      <div class="section-box">
        <h4><i data-lucide="truck" style="color:var(--primary);"></i> Pre-Ambulance Blind Spot Handover</h4>
        <div style="font-size:0.8rem; display:flex; flex-direction:column; gap:4px;">
          <div><b>Assigned Unit:</b> ${inc.ambulance.unit} (ETA: ${inc.ambulance.eta})</div>
          <div><b>Handover Pin Status:</b> <span class="sev-badge ${inc.ambulance.handover_pin_expired ? 'HIGH' : 'LOW'}">${inc.ambulance.handover_pin_expired ? 'EXPIRED' : 'ACTIVE (Secure PIN #4829)'}</span></div>
        </div>
      </div>

      <!-- 10. Audit Log -->
      <div class="section-box">
        <h4><i data-lucide="file-text" style="color:var(--text-muted);"></i> Immutable Audit Trail</h4>
        <ul style="font-size:0.75rem; padding-left:16px; font-family:monospace; color:var(--text-muted); display:flex; flex-direction:column; gap:2px;">
          ${inc.audit.map(a => `<li>${a}</li>`).join('')}
        </ul>
      </div>
    `;

    if (typeof lucide !== 'undefined') lucide.createIcons();

    // Attach detail actions
    const markResolvedBtn = document.getElementById('markResolvedBtn');
    if (markResolvedBtn) {
      markResolvedBtn.addEventListener('click', () => {
        inc.status = 'resolved';
        inc.audit.push(`Incident marked resolved by ${user.name} at ${new Date().toLocaleTimeString()}`);
        VoiceService.speak(`Incident ${inc.id} marked as resolved.`);
        selectIncident(inc.id);
        showToast(`Incident ${inc.id} marked as resolved.`, 'success');
      });
    }

    const copySmsBtn = document.getElementById('copySmsBtn');
    if (copySmsBtn) {
      copySmsBtn.addEventListener('click', () => {
        navigator.clipboard.writeText(smsPayload).then(() => {
          showToast('SMS fallback payload copied to clipboard!', 'success');
        });
      });
    }

    const sendPrealertBtn = document.getElementById('sendPrealertBtn');
    if (sendPrealertBtn) {
      sendPrealertBtn.addEventListener('click', () => {
        inc.hospital.prealertSent = true;
        inc.audit.push(`Hospital pre-alert handshake dispatched to ${inc.hospital.name} by ${user.name}`);
        VoiceService.speak("Hospital pre-alert handshake successfully transmitted.");
        showToast(`🏥 Pre-alert successfully sent to ${inc.hospital.name}!`, 'success');
        renderDetailPanel();
      });
    }
  }

  // Filter tabs handling
  document.querySelectorAll('.sidebar .tab').forEach(tab => {
    tab.addEventListener('click', (e) => {
      document.querySelectorAll('.sidebar .tab').forEach(t => t.classList.remove('active'));
      e.target.classList.add('active');
      currentFilter = e.target.getAttribute('data-filter');
      renderIncidentList();
    });
  });

  // Simulate new crash button
  const simulateBtn = document.getElementById('simulateBtn');
  if (simulateBtn) {
    simulateBtn.addEventListener('click', () => {
      const mockInc = {
        id: "INC-" + Math.floor(1060 + Math.random() * 900),
        location: "Velachery Main Road, near Phoenix Mall, Chennai",
        lat: 12.9810,
        lng: 80.2180,
        time: "Just now",
        severity_level: "CRITICAL",
        severity_score: 94,
        status: "active",
        drop_filter_status: "PASS",
        severity_factors: [
          "Base impact 66 (Heavy collision)",
          "High-speed corridor +18",
          "Night hours +10"
        ],
        sensor_summary: {
          peak_g: 5.9,
          gyro_peak: 380,
          speed_before: 72,
          speed_after: 2,
          post_impact_stillness: "Yes (99.0% confidence)"
        },
        golden_hour_timeline: {
          T0: { time: "T+00s", label: "Impact Detected", completed: true },
          T12_alert: { time: "T+12s", label: "SMS Dispatched", completed: true },
          T25_beacon: { time: "T+25s", label: "Bystander Beacon Broadcast", completed: true },
          T40_volunteer: { time: "T+40s", label: "Volunteer Assigned", completed: true },
          T60_hospital: { time: "T+60s", label: "Hospital Pre-Alert", completed: true },
          T120_ambulance: { time: "T+120s", label: "Ambulance En Route (ETA 4 min)", completed: true }
        },
        user: {
          name: "Karthik Subramanian",
          blood_group: "A+",
          contacts: ["+91 98888 12345"],
          good_samaritan_note: "Protected under Good Samaritan Law."
        },
        alerts: [
          { channel: "SMS", recipient: "+91 98888 12345", status: "Delivered", sms_fallback_used: true }
        ],
        responders: [
          { name: "Volunteer Meena", role_tag: "CPR", status: "On my way", eta: "2 min", privacy_stage: "EXACT" }
        ],
        hospital: {
          name: "Apollo Speciality Hospital OMR",
          capabilities: ["TRAUMA_LEVEL_2", "CT_SCAN", "BLOOD_BANK"],
          prealertSent: true,
          eta: "9 min",
          readiness: { trauma_bay: true, ct_standby: true, blood_bank: true }
        },
        ambulance: {
          unit: "AMB-05",
          eta: "4 min",
          route: [[12.9810, 80.2180], [12.9900, 80.2220], [13.0000, 80.2280]],
          handover_pin_expired: false
        },
        audit: [
          "T+00s: Simulated crash triggered from dashboard",
          "T+12s: SMS fallback sent",
          "T+25s: Bystander beacon broadcasted to 1km radius"
        ]
      };

      window.MOCK_DATA.incidents.unshift(mockInc);
      VoiceService.speak("Simulated crash created. Critical incident broadcasted.");
      selectIncident(mockInc.id);
      showToast("🚨 Simulated Crash Created Successfully!", "danger");
    });
  }

  // Mobile Bottom Navigation Tab Switching
  function switchMobileTab(targetId) {
    document.querySelectorAll('.sidebar, .map-panel, .detail-panel').forEach(el => {
      el.classList.remove('mobile-active');
    });

    const targetEl = document.getElementById(targetId);
    if (targetEl) {
      targetEl.classList.add('mobile-active');
      if (targetId === 'mapSection' && map) {
        setTimeout(() => map.invalidateSize(), 150);
      }
    }

    document.querySelectorAll('.mobile-bottom-nav .nav-tab').forEach(tab => {
      tab.classList.remove('active');
      if (tab.getAttribute('data-target') === targetId) {
        tab.classList.add('active');
      }
    });
  }

  document.querySelectorAll('.mobile-bottom-nav .nav-tab').forEach(tab => {
    tab.addEventListener('click', (e) => {
      const target = tab.getAttribute('data-target');
      switchMobileTab(target);
    });
  });

  function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast-banner toast-${type}`;
    toast.innerHTML = `<i data-lucide="info"></i> <span>${message}</span>`;
    document.body.appendChild(toast);
    if (typeof lucide !== 'undefined') lucide.createIcons();
    setTimeout(() => {
      toast.classList.add('fade-out');
      setTimeout(() => toast.remove(), 500);
    }, 4000);
  }

  // Initialize
  initMap();
  renderIncidentList();
  if (selectedIncidentId) {
    selectIncident(selectedIncidentId);
  }
});
