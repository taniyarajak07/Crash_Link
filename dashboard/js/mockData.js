// CrashLink Mock Data — Taniya's Frontend Demo (no backend needed)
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
      user: { name: "Demo User A", blood_group: "O+", contacts: ["+91-90000-11111", "+91-90000-22222"] },
      sensor_summary: { peak_g: 5.2, gyro_peak: 340, speed_before: 64, speed_after: 4, stillness: "Yes" },
      reasons: ["High impact (>5g)", "Sharp speed drop (60 km/h)", "Post-impact stillness detected"],
      alerts: [
        { channel: "SMS", recipient: "+91-90000-11111", status: "Delivered" },
        { channel: "Push", recipient: "Responder Dashboard", status: "Delivered" }
      ],
      responders: [
        { name: "Volunteer Ravi (First Aid)", status: "On scene", eta: "0 min" },
        { name: "Volunteer Meena (CPR)", status: "On my way", eta: "3 min" }
      ],
      hospital: { name: "Govt. General Hospital", prealertSent: false, eta: "8 min" },
      ambulance: { unit: "AMB-12", eta: "6 min", route: [[13.0067, 80.2206], [13.015, 80.230], [13.028, 80.245]] },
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
      user: { name: "Demo User B", blood_group: "A+", contacts: ["+91-90000-33333"] },
      sensor_summary: { peak_g: 4.1, gyro_peak: 280, speed_before: 48, speed_after: 10, stillness: "Partial" },
      reasons: ["Impact >4g", "Moderate speed drop", "First responder requested"],
      alerts: [
        { channel: "SMS", recipient: "+91-90000-33333", status: "Delivered" }
      ],
      responders: [
        { name: "Volunteer Karthik (Bleeding Control)", status: "Accepted", eta: "4 min" }
      ],
      hospital: { name: "Apollo Speciality", prealertSent: true, eta: "12 min" },
      ambulance: { unit: "AMB-07", eta: "9 min", route: [[12.9010, 80.2279], [12.915, 80.235], [12.930, 80.240]] },
      audit: [
        "Incident created",
        "SMS alert sent",
        "Hospital pre-alert sent by responder"
      ]
    }
  ],

  volunteerPool: [
    { name: "Volunteer Priya (First Aid)", lat: 13.009, lng: 80.224 },
    { name: "Volunteer Arjun (Bleeding Control)", lat: 12.905, lng: 80.230 },
    { name: "Volunteer Nila (CPR)", lat: 13.020, lng: 80.240 }
  ],

  hospitals: [
    { name: "Govt. General Hospital", lat: 13.0827, lng: 80.2707 },
    { name: "Apollo Speciality", lat: 13.010, lng: 80.250 }
  ]
};