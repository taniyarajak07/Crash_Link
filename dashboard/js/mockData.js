// CrashLink v2 Mock Data — Pre-Ambulance Blind Spot & Multi-Hop Bystander Beacon
window.MOCK_DATA = {
  incidents: [
    {
      id: "INC-1042",
      location: "Anna Salai, near Guindy, Chennai",
      lat: 13.0067,
      lng: 80.2206,
      time: "Just now",
      severity_level: "CRITICAL",
      severity_score: 92,
      status: "active",
      drop_filter_status: "PASS",
      severity_factors: [
        "Base impact 65 (Extreme deceleration)",
        "High-speed corridor +15",
        "Night hours +12"
      ],
      sensor_summary: {
        peak_g: 5.2,
        gyro_peak: 340,
        speed_before: 64,
        speed_after: 4,
        post_impact_stillness: "Yes"
      },
      golden_hour_timeline: {
        T0: { time: "T+00s", label: "Impact Detected by Sensor", completed: true },
        T12_alert: { time: "T+12s", label: "Automated SMS / Push Dispatched", completed: true },
        T25_beacon: { time: "T+25s", label: "Bystander Beacon Broadcast", completed: true },
        T40_volunteer: { time: "T+40s", label: "Volunteer Acknowledged", completed: true },
        T60_hospital: { time: "T+60s", label: "Trauma Hospital Pre-Alert Sent", completed: true },
        T120_ambulance: { time: "T+120s", label: "Ambulance Dispatched", completed: true }
      },
      user: {
        name: "Demo User A",
        blood_group: "O+",
        contacts: ["+91-90000-11111", "+91-90000-22222"],
        good_samaritan_note: "Protected under Good Samaritan Law."
      },
      alerts: [
        { channel: "SMS", recipient: "+91-90000-11111", status: "Delivered", sms_fallback_used: true },
        { channel: "Push", recipient: "Responder Dashboard", status: "Delivered", sms_fallback_used: false }
      ],
      responders: [
        { name: "Volunteer Ravi", role_tag: "FIRST_AID", status: "On scene", eta: "0 min", privacy_stage: "EXACT" },
        { name: "Volunteer Meena", role_tag: "CPR", status: "On my way", eta: "3 min", privacy_stage: "EXACT" }
      ],
      hospital: {
        name: "Govt. General Hospital",
        capabilities: ["TRAUMA_LEVEL_1", "CT_SCAN", "BLOOD_BANK", "NEUROSURGERY"],
        prealertSent: false,
        eta: "8 min",
        readiness: {
          trauma_bay: true,
          ct_standby: true,
          blood_bank: true
        }
      },
      ambulance: {
        unit: "AMB-12",
        eta: "6 min",
        route: [[13.0067, 80.2206], [13.015, 80.230], [13.028, 80.245]],
        handover_pin_expired: false
      },
      audit: [
        "Incident created from CrashLink mobile app",
        "SMS alerts sent to 2 emergency contacts",
        "Bystander Beacon activated within 1 km"
      ]
    },
    {
      id: "INC-1039",
      location: "OMR, Sholinganallur, Chennai",
      lat: 12.9010,
      lng: 80.2279,
      time: "6 min ago",
      severity_level: "HIGH",
      severity_score: 76,
      status: "active",
      drop_filter_status: "PASS",
      severity_factors: [
        "Base impact 50",
        "Moderate speed drop",
        "First responder requested"
      ],
      sensor_summary: {
        peak_g: 4.1,
        gyro_peak: 280,
        speed_before: 48,
        speed_after: 10,
        post_impact_stillness: "Partial"
      },
      golden_hour_timeline: {
        T0: { time: "T+00s", label: "Impact Detected", completed: true },
        T12_alert: { time: "T+12s", label: "Alert Sent", completed: true },
        T25_beacon: { time: "T+25s", label: "Beacon Broadcast", completed: true },
        T40_volunteer: { time: "T+40s", label: "Volunteer Acknowledged", completed: true },
        T60_hospital: { time: "T+60s", label: "Hospital Pre-Alert", completed: true },
        T120_ambulance: { time: "T+120s", label: "Ambulance En Route", completed: true }
      },
      user: {
        name: "Demo User B",
        blood_group: "A+",
        contacts: ["+91-90000-33333"],
        good_samaritan_note: "Protected under Good Samaritan Law."
      },
      alerts: [
        { channel: "SMS", recipient: "+91-90000-33333", status: "Delivered", sms_fallback_used: true }
      ],
      responders: [
        { name: "Volunteer Karthik", role_tag: "BLEEDING_CONTROL", status: "Accepted", eta: "4 min", privacy_stage: "EXACT" }
      ],
      hospital: {
        name: "Apollo Speciality",
        capabilities: ["TRAUMA_LEVEL_2", "CT_SCAN", "BLOOD_BANK"],
        prealertSent: true,
        eta: "12 min",
        readiness: {
          trauma_bay: true,
          ct_standby: false,
          blood_bank: true
        }
      },
      ambulance: {
        unit: "AMB-07",
        eta: "9 min",
        route: [[12.9010, 80.2279], [12.915, 80.235], [12.930, 80.240]],
        handover_pin_expired: false
      },
      audit: [
        "Incident created",
        "SMS alert sent",
        "Hospital pre-alert sent by responder"
      ]
    },
    {
      id: "INC-1045",
      location: "GST Road Corridor, Chengalpattu",
      lat: 12.6938,
      lng: 79.9750,
      time: "42 min ago",
      severity_level: "MEDIUM",
      severity_score: 54,
      status: "resolved",
      drop_filter_status: "PASS",
      severity_factors: [
        "Base impact 40",
        "Rural corridor multiplier +14"
      ],
      sensor_summary: {
        peak_g: 3.2,
        gyro_peak: 190,
        speed_before: 35,
        speed_after: 5,
        post_impact_stillness: "No"
      },
      golden_hour_timeline: {
        T0: { time: "T+00s", label: "Impact Detected", completed: true },
        T12_alert: { time: "T+12s", label: "Alert Sent", completed: true },
        T25_beacon: { time: "T+25s", label: "Beacon Sent", completed: true },
        T40_volunteer: { time: "T+40s", label: "Volunteer Arrived", completed: true },
        T60_hospital: { time: "T+60s", label: "Hospital Notified", completed: true },
        T120_ambulance: { time: "T+120s", label: "Resolved on Scene", completed: true }
      },
      user: {
        name: "Demo User C",
        blood_group: "AB+",
        contacts: ["+91-90000-44444"],
        good_samaritan_note: "Protected under Good Samaritan Law."
      },
      alerts: [
        { channel: "SMS", recipient: "+91-90000-44444", status: "Delivered", sms_fallback_used: false }
      ],
      responders: [
        { name: "Volunteer Nila", role_tag: "AED_CARRIER", status: "Resolved", eta: "0 min", privacy_stage: "EXACT" }
      ],
      hospital: {
        name: "Chengalpattu Medical College",
        capabilities: ["TRAUMA_LEVEL_2", "BLOOD_BANK"],
        prealertSent: false,
        eta: "0 min",
        readiness: {
          trauma_bay: false,
          ct_standby: false,
          blood_bank: false
        }
      },
      ambulance: {
        unit: "AMB-19",
        eta: "0 min",
        route: [],
        handover_pin_expired: true
      },
      audit: [
        "Incident resolved on scene by volunteer assistance",
        "Patient conscious, vehicle towed safely"
      ]
    }
  ],

  volunteerPool: [
    { name: "Volunteer Ravi", skills: ["FIRST_AID", "CPR", "BLEEDING_CONTROL"], lat: 13.009, lng: 80.224 },
    { name: "Volunteer Arjun", skills: ["BLEEDING_CONTROL"], lat: 12.905, lng: 80.230 },
    { name: "Volunteer Nila", skills: ["CPR", "AED_CARRIER"], lat: 13.020, lng: 80.240 }
  ],

  hospitals: [
    { name: "Govt. General Hospital", lat: 13.0827, lng: 80.2707, capabilities: ["TRAUMA_LEVEL_1", "CT_SCAN", "BLOOD_BANK", "NEUROSURGERY"] },
    { name: "Apollo Speciality", lat: 13.010, lng: 80.250, capabilities: ["TRAUMA_LEVEL_2", "CT_SCAN", "BLOOD_BANK"] }
  ],

  sms_fallback_format: "CRASHLINK|lat:{lat}|lng:{lng}|sev:{severity}|ts:{timestamp}|uid:{userId}"
};
