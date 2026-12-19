// CrashLink v2 Bystander Beacon & Scene Safety Gate Logic
// Uses MapService (MapLibre+MapTiler / Google Maps / Leaflet fallback) + Live Geolocation
document.addEventListener('DOMContentLoaded', () => {
  const user = AuthService.requireAuth();
  if (!user) return;

  AuthService.initHeaderProfile();
  if (typeof VoiceService !== 'undefined') VoiceService.initUI();

  let incident = (window.MOCK_DATA && window.MOCK_DATA.incidents && window.MOCK_DATA.incidents[0])
    ? window.MOCK_DATA.incidents[0]
    : {
        id: 'INC-1042',
        location: 'Anna Salai, near Guindy, Chennai',
        lat: 13.0067,
        lng: 80.2206,
        severity_level: 'CRITICAL',
        severity_score: 92,
        audit: []
      };

  let privacyStage = 'BLURRED'; // BLURRED -> EXACT
  let beaconAccepted = false;
  let hasCenteredOnUser = false;

  function initBystanderMap() {
    if (typeof MapService === 'undefined') {
      console.error('MapService not loaded');
      return;
    }

    MapService.init('bystanderMap', {
      onReady: () => {
        renderMapLayers();
        if (MapService.recenterOnUser) MapService.recenterOnUser();
      }
    });

    // Live volunteer geolocation
    if ('geolocation' in navigator) {
      navigator.geolocation.watchPosition(
        (pos) => {
          const lat = pos.coords.latitude;
          const lng = pos.coords.longitude;
          const accuracy = Math.round(pos.coords.accuracy || 20);

          if (typeof MapService.setUserLocation === 'function') {
            MapService.setUserLocation(lat, lng, accuracy);
          } else {
            MapService.userLocation = { lat, lng, accuracy };
          }

          renderMapLayers();

          if (!hasCenteredOnUser && typeof MapService.recenterOnUser === 'function') {
            hasCenteredOnUser = true;
            MapService.recenterOnUser();
          }
        },
        (err) => {
          console.warn('Bystander geolocation denied or unavailable:', err.message);
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 5000 }
      );
    }

    // Theme switch
    const themeToggleBtn = document.getElementById('themeToggleBtn');
    if (themeToggleBtn) {
      themeToggleBtn.addEventListener('click', () => {
        setTimeout(() => {
          const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
          if (typeof MapService.updateTheme === 'function') {
            MapService.updateTheme(isDark);
          }
        }, 60);
      });
    }
  }

  function renderMapLayers() {
    if (typeof MapService === 'undefined') return;

    // MapLibre (MapTiler) or Google Maps mode
    if (MapService.mode === 'maplibre' || MapService.mode === 'google') {
      if (typeof MapService.renderBystander === 'function') {
        MapService.renderBystander(incident, privacyStage);
      }
      return;
    }

    // Leaflet fallback mode
    if (MapService.mode === 'leaflet') {
      if (typeof MapService.renderBystander === 'function') {
        MapService.renderBystander(incident, privacyStage);
      }

      // When exact location is revealed, remove the ~200m purple blur circle on Leaflet
      if (privacyStage === 'EXACT' && MapService.leafletPrivacyLayer) {
        MapService.leafletPrivacyLayer.clearLayers();
      }

      // Make sure popup/label on exact incident is clear on Leaflet
      if (privacyStage === 'EXACT' && MapService.leafletMapInstance) {
        MapService.leafletMapInstance.eachLayer((layer) => {
          if (layer instanceof L.Marker && layer.getLatLng &&
              Math.abs(layer.getLatLng().lat - incident.lat) < 0.0001 &&
              Math.abs(layer.getLatLng().lng - incident.lng) < 0.0001) {
            layer.bindPopup(`<b>EXACT LOCATION:</b> ${incident.location}`).openPopup();
          }
        });
      }
    }
  }

  // Update incident header text in DOM
  function populateIncidentHeader() {
    const idEl = document.getElementById('bystanderIncId');
    const sevEl = document.getElementById('bystanderSevBadge');
    const locEl = document.getElementById('bystanderLocationText');
    const payloadEl = document.getElementById('bystanderPayloadPreview');

    if (idEl) idEl.textContent = incident.id;
    if (sevEl) {
      sevEl.textContent = `${incident.severity_level} (${incident.severity_score})`;
      sevEl.className = `sev-badge ${incident.severity_level}`;
    }
    if (locEl && privacyStage === 'BLURRED') {
      locEl.textContent = `Area: ${incident.location.split(',')[0]} Corridor (~200m Privacy Zone)`;
    }
    if (payloadEl) {
      payloadEl.textContent = `Payload: CRASHLINK|lat:${incident.lat.toFixed(4)}|lng:${incident.lng.toFixed(4)}|sev:${incident.severity_level}|ts:${Math.floor(Date.now() / 1000)}|uid:VOLUNTEER`;
    }
  }

  // Scene Safety Gate Modal
  function openSafetyGateModal() {
    const existing = document.getElementById('safetyGateModal');
    if (existing) existing.remove();

    const overlay = document.createElement('div');
    overlay.id = 'safetyGateModal';
    overlay.className = 'modal-overlay';
    overlay.innerHTML = `
      <div class="modal-card" style="text-align: left;">
        <div style="display: flex; align-items: center; gap: 10px;">
          <i data-lucide="shield-alert" style="color:var(--sev-critical); width:28px; height:28px;"></i>
          <h3>Mandatory Scene Safety Gate</h3>
        </div>
        <p style="font-size: 0.8rem; color: var(--text-muted);">
          Before accepting this bystander beacon and revealing exact patient location, you must confirm personal safety:
        </p>

        <div class="readiness-list" style="margin: 10px 0;">
          <label class="readiness-item">
            <input type="checkbox" id="chkSafe" />
            <strong>[ ] Scene safe</strong> (No active fire, live wires, or oncoming reckless traffic)
          </label>
          <label class="readiness-item">
            <input type="checkbox" id="chkTraffic" />
            <strong>[ ] Traffic controlled</strong> (Hazard lights or cones placed)
          </label>
          <label class="readiness-item">
            <input type="checkbox" id="chkPpe" />
            <strong>[ ] Gloves / PPE ready</strong> (Prevent blood-borne pathogen exposure)
          </label>
        </div>

        <div style="background: rgba(124, 58, 237, 0.1); border: 1px solid var(--accent-purple); padding: 8px; border-radius: 6px; font-size: 0.75rem;">
          ⚖️ <b>Good Samaritan Law Protection:</b> You are legally protected from liability while providing voluntary emergency first aid.
        </div>

        <div style="display: flex; gap: 10px; margin-top: 10px;">
          <button id="cancelGateBtn" class="btn btn-outline" style="flex:1;">Cancel</button>
          <button id="confirmGateBtn" class="btn btn-primary" style="flex:1;" disabled>Confirm & Accept</button>
        </div>
      </div>
    `;

    document.body.appendChild(overlay);
    if (typeof lucide !== 'undefined') lucide.createIcons();

    const chkSafe = document.getElementById('chkSafe');
    const chkTraffic = document.getElementById('chkTraffic');
    const chkPpe = document.getElementById('chkPpe');
    const confirmBtn = document.getElementById('confirmGateBtn');

    function checkAll() {
      if (chkSafe.checked && chkTraffic.checked && chkPpe.checked) {
        confirmBtn.removeAttribute('disabled');
      } else {
        confirmBtn.setAttribute('disabled', 'true');
      }
    }

    chkSafe.addEventListener('change', checkAll);
    chkTraffic.addEventListener('change', checkAll);
    chkPpe.addEventListener('change', checkAll);

    document.getElementById('cancelGateBtn').addEventListener('click', () => {
      overlay.remove();
    });

    confirmBtn.addEventListener('click', () => {
      overlay.remove();
      beaconAccepted = true;
      privacyStage = 'EXACT';
      renderMapLayers();

      const acceptBtn = document.getElementById('acceptBeaconBtn');
      if (acceptBtn) {
        acceptBtn.textContent = '✅ Beacon Accepted';
        acceptBtn.setAttribute('disabled', 'true');
      }

      ['onMyWayBtn', 'onSceneBtn', 'escalateBtn'].forEach(id => {
        const b = document.getElementById(id);
        if (b) b.removeAttribute('disabled');
      });

      const locText = document.getElementById('bystanderLocationText');
      if (locText) {
        locText.innerHTML = `📍 <b>EXACT LOCATION REVEALED:</b> ${incident.location}`;
      }

      if (typeof VoiceService !== 'undefined') {
        VoiceService.speak('Scene safety confirmed. Exact crash location unlocked. Proceed with caution.');
      }
      showToast('🛡️ Safety Gate passed. Exact location revealed!', 'success');
    });
  }

  // Button actions
  const acceptBeaconBtn = document.getElementById('acceptBeaconBtn');
  if (acceptBeaconBtn) {
    acceptBeaconBtn.addEventListener('click', () => {
      openSafetyGateModal();
    });
  }

  const onMyWayBtn = document.getElementById('onMyWayBtn');
  if (onMyWayBtn) {
    onMyWayBtn.addEventListener('click', () => {
      if (typeof VoiceService !== 'undefined') VoiceService.speak('Status updated: On my way to incident.');
      showToast("Navigation: Status updated to 'On my way'", 'info');
      onMyWayBtn.classList.add('btn-primary');
    });
  }

  const onSceneBtn = document.getElementById('onSceneBtn');
  if (onSceneBtn) {
    onSceneBtn.addEventListener('click', () => {
      if (typeof VoiceService !== 'undefined') VoiceService.speak('Status updated: On scene. Providing first aid.');
      showToast("📍 Status updated to 'On scene'. Good Samaritan protection active.", 'success');
      onSceneBtn.classList.add('btn-primary');
    });
  }

  const escalateBtn = document.getElementById('escalateBtn');
  if (escalateBtn) {
    escalateBtn.addEventListener('click', () => {
      if (confirm('Escalate emergency! Do you need more advanced responders and expansion of broadcast radius (1km -> 3km)?')) {
        if (typeof VoiceService !== 'undefined') {
          VoiceService.speak('Escalation triggered. Expanding bystander beacon radius to 3 kilometers.');
        }
        showToast('🚨 ESCALATED: Broadcast radius expanded to 3km. Additional responders alerted.', 'danger');
        if (incident && Array.isArray(incident.audit)) {
          incident.audit.push('Bystander escalated beacon radius from 1km to 3km');
        }
      }
    });
  }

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

  populateIncidentHeader();
  initBystanderMap();
});