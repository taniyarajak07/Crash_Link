// CrashLink SOS / False-Positive Filter Simulation Service
const SosService = {
  countdownTimer: null,
  timeLeft: 10,

  init(onIncidentCreated) {
    const sosBtn = document.getElementById('sosTriggerBtn');
    if (sosBtn) {
      sosBtn.addEventListener('click', () => {
        this.openModal(onIncidentCreated);
      });
    }
  },

  openModal(onIncidentCreated) {
    const existing = document.getElementById('sosModalOverlay');
    if (existing) existing.remove();

    this.timeLeft = 10;
    const lang = VoiceService.getLang();
    let warningText = "Warning! Possible heavy crash detected. Tap I am OK to cancel within 10 seconds.";
    if (lang === 'hi-IN') warningText = "चेतावनी! भारी दुर्घटना की आशंका। रद्द करने के लिए आई एम ओके दबाएं।";
    if (lang === 'ta-IN') warningText = "எச்சரிக்கை! விபத்து கண்டறியப்பட்டது. ரத்து செய்ய ஐ அம் ஓகே பொத்தானை அழுத்தவும்.";

    VoiceService.speak(warningText);

    const overlay = document.createElement('div');
    overlay.id = 'sosModalOverlay';
    overlay.className = 'modal-overlay';
    overlay.innerHTML = `
      <div class="modal-card sos-card animate-pulse">
        <div class="sos-icon-wrap">
          <i data-lucide="alert-octagon"></i>
        </div>
        <h2>Possible Crash Detected!</h2>
        <p class="sos-sub">High deceleration & impact G-forces recorded.</p>
        
        <!-- False-Positive Demo Selector -->
        <div class="form-group" style="text-align: left; margin: 4px 0;">
          <label for="dropFilterSelect" style="font-size:0.75rem;">False-Positive Guard Simulation:</label>
          <select id="dropFilterSelect" style="font-size:0.8rem; padding:6px;">
            <option value="PASS">🚨 Real Crash (Pass Filter)</option>
            <option value="IGNORED_DROP">📱 IGNORED_DROP (Phone Drop / Toss)</option>
            <option value="SECONDARY_COLLISION_GUARD">🛡️ SECONDARY_COLLISION_GUARD (Low G Pothole)</option>
          </select>
        </div>

        <div class="countdown-timer-display" id="sosCountdownNumber">10</div>
        <p class="countdown-instruction">tap <strong>I'M OK</strong> to cancel emergency dispatch</p>

        <div class="sos-actions">
          <button id="sosCancelBtn" class="btn btn-success btn-lg">
            <i data-lucide="check-circle"></i> I'M OK (Cancel)
          </button>
          <button id="sosTriggerNowBtn" class="btn btn-danger">
            <i data-lucide="send"></i> Dispatch Now
          </button>
        </div>
      </div>
    `;

    document.body.appendChild(overlay);
    if (typeof lucide !== 'undefined') lucide.createIcons();

    const countEl = document.getElementById('sosCountdownNumber');
    
    this.countdownTimer = setInterval(() => {
      this.timeLeft--;
      if (countEl) countEl.textContent = this.timeLeft;

      if (this.timeLeft <= 0) {
        clearInterval(this.countdownTimer);
        this.closeModal();
        this.evaluateAndDispatch(onIncidentCreated);
      }
    }, 1000);

    document.getElementById('sosCancelBtn').addEventListener('click', () => {
      clearInterval(this.countdownTimer);
      this.closeModal();
      VoiceService.speak("False alarm cancelled. All clear.");
      this.showToast("False-alarm logged. Emergency dispatch aborted.", "success");
    });

    document.getElementById('sosTriggerNowBtn').addEventListener('click', () => {
      clearInterval(this.countdownTimer);
      this.closeModal();
      this.evaluateAndDispatch(onIncidentCreated);
    });
  },

  closeModal() {
    const overlay = document.getElementById('sosModalOverlay');
    if (overlay) overlay.remove();
  },

  evaluateAndDispatch(onIncidentCreated) {
    const filterSelect = document.getElementById('dropFilterSelect');
    const filterStatus = filterSelect ? filterSelect.value : 'PASS';

    if (filterStatus === 'IGNORED_DROP') {
      VoiceService.speak("Phone drop detected. False-positive filter ignored dispatch.");
      this.showToast("📱 IGNORED_DROP: Phone drop detected. False alarm filtered out automatically.", "info");
      return;
    }

    if (filterStatus === 'SECONDARY_COLLISION_GUARD') {
      VoiceService.speak("Secondary collision guard active. Minor jolt ignored.");
      this.showToast("🛡️ SECONDARY_COLLISION_GUARD: Minor jolt filtered out.", "info");
      return;
    }

    // Otherwise PASS
    VoiceService.speak("Emergency dispatch initiated. Critical crash alert broadcasted.");
    
    const baseLat = (typeof MapService !== 'undefined' && MapService.userLocation) ? MapService.userLocation.lat : 13.0067;
    const baseLng = (typeof MapService !== 'undefined' && MapService.userLocation) ? MapService.userLocation.lng : 80.2206;
    const latJitter = (Math.random() - 0.5) * 0.005;
    const lngJitter = (Math.random() - 0.5) * 0.005;
    const lat = baseLat + latJitter;
    const lng = baseLng + lngJitter;

    const newInc = {
      id: "INC-" + Math.floor(1050 + Math.random() * 900),
      location: "Near Live Location / Corridor, Chennai",
      lat: lat,
      lng: lng,
      time: "Just now",
      severity_level: "CRITICAL",
      severity_score: 95,
      status: "active",
      drop_filter_status: "PASS",
      severity_factors: [
        "Base impact 68 (Extreme deceleration)",
        "High-speed corridor +17",
        "Night hours +10"
      ],
      sensor_summary: {
        peak_g: 6.8,
        gyro_peak: 410,
        speed_before: 78,
        speed_after: 0,
        post_impact_stillness: "Yes (99.1% confidence)"
      },
      golden_hour_timeline: {
        T0: { time: "T+00s", label: "Impact Detected by Sensor", completed: true },
        T12_alert: { time: "T+12s", label: "Automated SMS / Push Dispatched", completed: true },
        T25_beacon: { time: "T+25s", label: "Bystander Beacon (1km Radius Broadcast)", completed: true },
        T40_volunteer: { time: "T+40s", label: "Volunteer Acknowledged & En Route", completed: true },
        T60_hospital: { time: "T+60s", label: "Trauma Hospital Pre-Alert Sent", completed: true },
        T120_ambulance: { time: "T+120s", label: "Ambulance Dispatched (ETA 5 min)", completed: true }
      },
      user: {
        name: "Taniya Sharma",
        blood_group: "O+",
        contacts: ["+91 98765 43210 (Spouse)"],
        good_samaritan_note: "Protected under Good Samaritan Law."
      },
      alerts: [
        { channel: "SMS", recipient: "+91 98765 43210", status: "Delivered", sms_fallback_used: true },
        { channel: "Push", recipient: "Responder Hub & Hospitals", status: "Delivered", sms_fallback_used: false }
      ],
      responders: [
        { name: "Volunteer Ravi", role_tag: "FIRST_AID", status: "Dispatched", eta: "2 min", privacy_stage: "EXACT" }
      ],
      hospital: {
        name: "Govt. General Hospital Trauma Center",
        capabilities: ["TRAUMA_LEVEL_1", "CT_SCAN", "BLOOD_BANK", "NEUROSURGERY"],
        prealertSent: true,
        eta: "7 min",
        readiness: {
          trauma_bay: true,
          ct_standby: true,
          blood_bank: true
        }
      },
      ambulance: {
        unit: "AMB-03",
        eta: "5 min",
        route: [
          [lat, lng],
          [lat + 0.008, lng + 0.008],
          [lat + 0.015, lng + 0.015]
        ],
        handover_pin_expired: false
      },
      audit: [
        "T+00s: SOS countdown expired / triggered manually",
        "T+05s: False-positive filter status: PASS",
        "T+12s: SMS payload dispatched with coordinates",
        "T+25s: Multi-hop Bystander Beacon broadcasted"
      ]
    };

    if (window.MOCK_DATA && window.MOCK_DATA.incidents) {
      window.MOCK_DATA.incidents.unshift(newInc);
    }

    if (typeof onIncidentCreated === 'function') {
      onIncidentCreated(newInc);
    }

    this.showToast("🚨 EMERGENCY DISPATCHED: Critical crash created & broadcasted!", "danger");
  },

  showToast(message, type = 'info') {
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
};
