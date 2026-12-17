// CrashLink SOS / Countdown Modal Service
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
    // Remove existing modal if any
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
        this.triggerEmergency(onIncidentCreated);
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
      this.triggerEmergency(onIncidentCreated);
    });
  },

  closeModal() {
    const overlay = document.getElementById('sosModalOverlay');
    if (overlay) overlay.remove();
  },

  triggerEmergency(onIncidentCreated) {
    VoiceService.speak("Emergency dispatch initiated. Critical crash alert broadcasted.");
    
    // Create new simulated incident
    const newInc = {
      id: "INC-" + Math.floor(1050 + Math.random() * 900),
      location: "Mount Road, T. Nagar Junction, Chennai",
      lat: 13.0418,
      lng: 80.2341,
      time: "Just now",
      severity_level: "CRITICAL",
      severity_score: 95,
      status: "active",
      user: { name: "Taniya Sharma", blood_group: "O+", contacts: ["+91-98765-43210"] },
      sensor_summary: { peak_g: 6.8, gyro_peak: 410, speed_before: 78, speed_after: 0, stillness: "Yes" },
      reasons: ["Extreme impact (>6.5g)", "Sudden stop from 78 km/h", "Driver unresponsive"],
      alerts: [
        { channel: "SMS", recipient: "+91-98765-43210", status: "Delivered" },
        { channel: "Push", recipient: "All Responders & Hospitals", status: "Delivered" }
      ],
      responders: [
        { name: "Volunteer Priya (First Aid)", status: "Dispatched", eta: "2 min" },
        { name: "Volunteer Arjun (CPR)", status: "En Route", eta: "4 min" }
      ],
      hospital: { name: "Govt. General Hospital", prealertSent: true, eta: "7 min" },
      ambulance: { unit: "AMB-03", eta: "5 min", route: [[13.0418, 80.2341], [13.050, 80.240], [13.065, 80.255]] },
      audit: [
        "SOS Countdown expired / triggered manually",
        "Critical emergency broadcast dispatched",
        "SMS & WhatsApp alerts sent to emergency contacts"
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
