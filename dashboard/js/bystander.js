// CrashLink Bystander Beacon & Scene Safety Gate Logic
document.addEventListener('DOMContentLoaded', () => {
  const user = AuthService.requireAuth();
  if (!user) return;

  AuthService.initHeaderProfile();
  VoiceService.initUI();

  let map = null;
  let incident = window.MOCK_DATA.incidents[0]; // Default to active CRITICAL INC-1042
  let privacyStage = 'BLURRED'; // BLURRED -> EXACT
  let beaconAccepted = false;

  function initBystanderMap() {
    map = L.map('bystanderMap', { zoomControl: true }).setView([incident.lat, incident.lng], 14);

    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const tileUrl = isDark 
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

    L.tileLayer(tileUrl, { maxZoom: 19, attribution: '&copy; OpenStreetMap' }).addTo(map);

    renderMapLayers();
  }

  function renderMapLayers() {
    if (!map) return;
    map.eachLayer(layer => {
      if (layer instanceof L.Marker || layer instanceof L.Circle || layer instanceof L.Polyline) {
        map.removeLayer(layer);
      }
    });

    if (privacyStage === 'BLURRED') {
      // Draw ~200m blurred privacy circle
      L.circle([incident.lat, incident.lng], {
        radius: 200,
        color: '#7c3aed',
        fillColor: '#7c3aed',
        fillOpacity: 0.25,
        weight: 2,
        dashArray: '4, 4'
      }).addTo(map).bindPopup('<b>Privacy Zone (~200m Blur)</b><br>Exact pin masked until Scene Safety Gate completed.');
    } else {
      // Exact pin
      const exactIcon = L.divIcon({
        className: 'custom-map-pin',
        html: '<div style="background:#dc2626;color:#fff;width:32px;height:32px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:2px solid #fff;font-weight:bold;font-size:12px;">🚨</div>',
        iconSize: [32, 32]
      });
      L.marker([incident.lat, incident.lng], { icon: exactIcon }).addTo(map).bindPopup(`<b>EXACT LOCATION:</b> ${incident.location}`).openPopup();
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
        <p style="font-size: 0.8rem; color: var(--text-muted);">Before accepting this bystander beacon and revealing exact patient location, you must confirm personal safety:</p>
        
        <div class="readiness-list" style="margin: 10px 0;">
          <label class="readiness-item">
            <input type="checkbox" id="chkSafe" /> <strong>[ ] Scene safe</strong> (No active fire, live wires, or oncoming reckless traffic)
          </label>
          <label class="readiness-item">
            <input type="checkbox" id="chkTraffic" /> <strong>[ ] Traffic controlled</strong> (Hazard lights or cones placed)
          </label>
          <label class="readiness-item">
            <input type="checkbox" id="chkPpe" /> <strong>[ ] Gloves / PPE ready</strong> (Prevent blood-borne pathogen exposure)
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

      // Enable action buttons
      document.getElementById('acceptBeaconBtn').textContent = '✅ Beacon Accepted';
      document.getElementById('acceptBeaconBtn').setAttribute('disabled', 'true');
      document.getElementById('onMyWayBtn').removeAttribute('disabled');
      document.getElementById('onSceneBtn').removeAttribute('disabled');
      document.getElementById('escalateBtn').removeAttribute('disabled');

      document.getElementById('bystanderLocationText').innerHTML = `📍 <b>EXACT LOCATION REVEALED:</b> ${incident.location}`;
      VoiceService.speak("Scene safety confirmed. Exact crash location unlocked. Proceed with caution.");
      showToast("🛡️ Safety Gate passed. Exact location revealed!", "success");
    });
  }

  // Button actions
  document.getElementById('acceptBeaconBtn').addEventListener('click', () => {
    openSafetyGateModal();
  });

  document.getElementById('onMyWayBtn').addEventListener('click', () => {
    VoiceService.speak("Status updated: On my way to incident.");
    showToast("navigation: Status updated to 'On my way'", "info");
    document.getElementById('onMyWayBtn').classList.add('btn-primary');
  });

  document.getElementById('onSceneBtn').addEventListener('click', () => {
    VoiceService.speak("Status updated: On scene. Providing first aid.");
    showToast("📍 Status updated to 'On scene'. Good Samaritan protection active.", "success");
    document.getElementById('onSceneBtn').classList.add('btn-primary');
  });

  document.getElementById('escalateBtn').addEventListener('click', () => {
    if (confirm('Escalate emergency! Do you need more advanced responders and expansion of broadcast radius (1km -> 3km)?')) {
      VoiceService.speak("Escalation triggered. Expanding bystander beacon radius to 3 kilometers.");
      showToast("🚨 ESCALATED: Broadcast radius expanded to 3km. Additional responders alerted.", "danger");
      incident.audit.push("Bystander escalated beacon radius from 1km to 3km");
    }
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

  initBystanderMap();
});
