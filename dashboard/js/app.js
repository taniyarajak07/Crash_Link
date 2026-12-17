// CrashLink Dashboard Starter
const API_BASE = "http://localhost:8000";

lucide.createIcons();

// Initialize map (default center: Chennai)
const map = L.map("map").setView([13.0827, 80.2707], 12);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

async function checkBackend() {
  const el = document.getElementById("backendStatus");
  try {
    const res = await fetch(`${API_BASE}/api/health`);
    if (!res.ok) throw new Error("Backend error");
    const data = await res.json();
    el.textContent = `Backend: ${data.status || "OK"} (DEMO)`;
    el.style.background = "rgba(22,163,74,0.35)";
  } catch {
    el.textContent = "Backend: offline";
    el.style.background = "rgba(220,38,38,0.45)";
  }
}

checkBackend();