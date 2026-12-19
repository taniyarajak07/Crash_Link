// CrashLink v2 Dashboard Core Application Logic (Vanilla JS + MapService + Mock Backend)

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

  // Initialize Map via MapService
  function initMap() {
    MapService.init('map', {
      onReady: () => {
        renderMapPins();
      }
    });

    // Wire Recenter & Fit All Buttons
    const recenterBtn = document.getElementById('recenterMapBtn');
    if (recenterBtn) {
      recenterBtn.addEventListener('click', () => {
        MapService.recenter();
        showToast('📍 Recentered map on live GPS / default location', 'info');
      });
    }

    const fitAllBtn = document.getElementById('fitAllMapBtn');
    if (fitAllBtn) {
      fitAllBtn.addEventListener('click', () => {
        const incidents = window.MOCK_DATA.incidents || [];
        const volunteers = window.MOCK_DATA.volunteerPool || [];
        const hospitals = window.MOCK_DATA.hospitals || [];
        const coords = [];
        incidents.forEach(i => coords.push({ lat: i.lat, lng: i.lng }));
        volunteers.forEach(v => coords.push({ lat: v.lat, lng: v.lng }));
        hospitals.forEach(h => coords.push({ lat: h.lat, lng: h.lng }));
        if (MapService.userLocation) {
          coords.push({ lat: MapService.userLocation.lat, lng: MapService.userLocation.lng });
        }
        MapService.fitBounds(coords);
        showToast('🗺️ Fitted all incidents and responders on map', 'info');
      });
    }

    // Theme toggle listener
    const themeToggleBtn = document.getElementById('themeToggleBtn');
    if (themeToggleBtn) {
      themeToggleBtn.addEventListener('click', () => {
        setTimeout(() => {
          const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
          MapService.updateTheme(isDark);
        }, 50);
      });
    }
  }

  // Render Map Pins via MapService
  function renderMapPins() {
    const incidents = window.MOCK_DATA.incidents || [];
    const volunteers = window.MOCK_DATA.volunteerPool || [];
    const hospitals = window.MOCK_DATA.hospitals || [];

    MapService.renderPins(incidents, volunteers, hospitals, selectedIncidentId, (id) => {
      selectIncident(id);
      if (window.innerWidth <= 768) {
        switchMobileTab('detailPanel');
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

    const inc = window.MOCK_DATA.incidents.find(i => i.id === id);
    if (inc) {
      const coords = [{ lat: inc.lat, lng: inc.lng }];
      if (MapService.userLocation) {
        coords.push({ lat: MapService.userLocation.lat, lng: MapService.userLocation.lng });
      }
      if (inc.ambulance && inc.ambulance.route) {
        inc.ambulance.route.forEach(pt => coords.push({ lat: pt[0], lng: pt[1] }));
      }
      if (window.MOCK_DATA.hospitals) {
        window.MOCK_DATA.hospitals.forEach(h => coords.push({ lat: h.lat, lng: h.lng }));
      }
      MapService.fitBounds(coords);
    }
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

    const factorsHtml = (inc.severity_factors || []).map(f => `<li>${f}</li>`).join('');

    const smsFormat = window.MOCK_DATA.sms_fallback_format || "CRASHLINK|lat:{lat}|lng:{lng}|sev:{sev}|ts:{ts}|uid:{uid}";
    const smsPayload = smsFormat
      .replace('{lat}', inc.lat)
      .replace('{lng}', inc.lng)
      .replace('{severity}', inc.severity_level)
      .replace('{timestamp}', Date.now())
      .replace('{userId}', inc.user.name.replace(/\s+/g, '_').toUpperCase());

    const respondersHtml = (inc.responders || []).map(r => `
      <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.8rem; padding:4px 0; border-bottom:1px solid var(--border-color);">
        <span><b>${r.name}</b> (${r.role_tag})</span>
        <span>Status: <strong>${r.status}</strong> (ETA: ${r.eta})</span>
      </div>
    `).join('');

    const readiness = inc.hospital.readiness || {};

    panel.innerHTML = `
      <div class="detail-header">
        <div class="detail-title">
          <h3>${inc.id} — ${inc.location}</h3>
          <p>Status: <strong style="text-transform:uppercase;">${inc.status}</strong> | Severity Score: <strong>${inc.severity_score}/100</strong></p>
        </div>
        ${inc.status === 'active' ? `<button id="markResolvedBtn" class="btn btn-success btn-sm"><i data-lucide="check"></i> Mark Resolved</button>` : `<span class="sev-badge LOW">RESOLVED</span>`}
      </div>

      <div class="section-box">
        <h4><i data-lucide="clock" style="color:var(--primary);"></i> Golden-Hour Response Timeline (T+0s → T+120s)</h4>
        <div class="timeline-list">
          ${timelineHtml}
        </div>
      </div>

      <div class="section-box">
        <h4><i data-lucide="shield-check" style="color:var(--sev-low);"></i> False-Positive Filter Status</h4>
        <p style="font-size:0.8rem;">Filter Result: <span class="sev-badge LOW">${inc.drop_filter_status || 'PASS'}</span> (Passed phone drop & pothole secondary collision guards).</p>
      </div>

      <div class="section-box">
        <h4><i data-lucide="sliders" style="color:var(--sev-high);"></i> Severity & Corridor Multipliers</h4>
        <ul style="font-size:0.8rem; padding-left:16px; display:flex; flex-direction:column; gap:4px; color:var(--text-muted);">
          ${factorsHtml}
        </ul>
      </div>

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

      <div class="section-box">
        <h4><i data-lucide="message-square" style="color:var(--accent-blue);"></i> Low-Bandwidth SMS Fallback Payload</h4>
        <p style="font-size:0.75rem; color:var(--text-muted);">Compressed fallback string sent via GSM when cellular data is poor:</p>
        <div class="sms-fallback-box">${smsPayload}</div>
        <button id="copySmsBtn" class="btn btn-outline btn-sm" style="margin-top:4px;"><i data-lucide="copy"></i> Copy SMS Fallback Payload</button>
      </div>

      <div class="section-box">
        <h4><i data-lucide="users" style="color:var(--accent-purple);"></i> Multi-Hop Bystander Responders</h4>
        <div style="display:flex; flex-direction:column; gap:4px;">
          ${respondersHtml || '<p style="font-size:0.8rem; color:var(--text-muted);">No responders assigned yet.</p>'}
        </div>
      </div>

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

      <div class="section-box">
        <h4><i data-lucide="truck" style="color:var(--primary);"></i> Pre-Ambulance Blind Spot Handover</h4>
        <div style="font-size:0.8rem; display:flex; flex-direction:column; gap:4px;">
          <div><b>Assigned Unit:</b> ${inc.ambulance.unit} (ETA: ${inc.ambulance.eta})</div>
          <div><b>Handover Pin Status:</b> <span class="sev-badge ${inc.ambulance.handover_pin_expired ? 'HIGH' : 'LOW'}">${inc.ambulance.handover_pin_expired ? 'EXPIRED' : 'ACTIVE (Secure PIN #4829)'}</span></div>
        </div>
      </div>

      <div class="section-box">
        <h4><i data-lucide="file-text" style="color:var(--text-muted);"></i> Immutable Audit Trail</h4>
        <ul style="font-size:0.75rem; padding-left:16px; font-family:monospace; color:var(--text-muted); display:flex; flex-direction:column; gap:2px;">
          ${inc.audit.map(a => `<li>${a}</li>`).join('')}
        </ul>
      </div>
    `;

    if (typeof lucide !== 'undefined') lucide.createIcons();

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

  // Simulate new crash button (with ~200m-600m jitter near live location)
  const simulateBtn = document.getElementById('simulateBtn');
  if (simulateBtn) {
    simulateBtn.addEventListener('click', () => {
      const baseLat = MapService.userLocation ? MapService.userLocation.lat : 13.0067;
      const baseLng = MapService.userLocation ? MapService.userLocation.lng : 80.2206;
      const latJitter = (Math.random() - 0.5) * 0.005;
      const lngJitter = (Math.random() - 0.5) * 0.005;

      const mockInc = {
        id: "INC-" + Math.floor(1060 + Math.random() * 900),
        location: "Near Live Location / Corridor, Chennai",
        lat: baseLat + latJitter,
        lng: baseLng + lngJitter,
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
          route: [[baseLat + latJitter, baseLng + lngJitter], [baseLat + latJitter + 0.008, baseLng + lngJitter + 0.008], [baseLat + latJitter + 0.015, baseLng + lngJitter + 0.015]],
          handover_pin_expired: false
        },
        audit: [
          "T+00s: Simulated crash triggered from dashboard",
          "T+12s: SMS fallback sent",
          "T+25s: Bystander beacon broadcasted to 1km radius"
        ]
      };

      window.MOCK_DATA.incidents.unshift(mockInc);
      VoiceService.speak("Simulated crash created near live location. Critical incident broadcasted.");
      selectIncident(mockInc.id);
      renderIncidentList();
      renderMapPins();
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
      if (targetId === 'mapSection') {
        setTimeout(() => {
          if (MapService.mode === 'leaflet' && MapService.leafletMapInstance) {
            MapService.leafletMapInstance.invalidateSize();
          }
        }, 150);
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
