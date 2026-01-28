const queryForm = document.getElementById("queryForm");
const loginForm = document.getElementById("loginForm");
const logoutBtn = document.getElementById("logoutBtn");
const tokenForm = document.getElementById("tokenForm");
const tokenFile = document.getElementById("tokenFile");
const loginEmail = document.getElementById("loginEmail");
const loginPassword = document.getElementById("loginPassword");
const startDateInput = document.getElementById("startDate");
const endDateInput = document.getElementById("endDate");
const limitInput = document.getElementById("limit");
const uploadStatus = document.getElementById("uploadStatus");
const loginStatus = document.getElementById("loginStatus");
const tokenStatus = document.getElementById("tokenStatus");
const queryCard = document.getElementById("queryCard");
const tokenCard = document.getElementById("tokenCard");
const summaryMetrics = document.getElementById("summaryMetrics");
const sportsBreakdown = document.getElementById("sportsBreakdown");
const activitiesTable = document.getElementById("activitiesTable");
const activitySearch = document.getElementById("activitySearch");

let weeklyChart;
let monthlyChart;
let activitiesCache = [];

const formatNumber = (value, digits = 1) => {
  if (value === null || value === undefined) return "-";
  return Number(value).toFixed(digits);
};

const formatDate = (value) => {
  if (!value) return "-";
  return new Date(value).toLocaleDateString();
};

const setStatus = (message, isError = false) => {
  uploadStatus.textContent = message;
  uploadStatus.style.color = isError ? "#dc2626" : "#475569";
};

const setTokenStatus = (message, isError = false) => {
  tokenStatus.textContent = message;
  tokenStatus.style.color = isError ? "#dc2626" : "#475569";
};

const renderSummary = (summary) => {
  summaryMetrics.innerHTML = "";
  const metrics = [
    ["Activities", summary.activity_count],
    ["Distance (km)", formatNumber(summary.total_distance_km, 1)],
    ["Duration (h)", formatNumber(summary.total_duration_hours, 1)],
    ["Ascent (m)", formatNumber(summary.total_ascent_meters, 0)],
  ];

  metrics.forEach(([label, value]) => {
    const div = document.createElement("div");
    div.className = "metric";
    div.innerHTML = `<strong>${value}</strong><span>${label}</span>`;
    summaryMetrics.appendChild(div);
  });
};

const renderSports = (sports) => {
  sportsBreakdown.innerHTML = "";
  if (!sports || sports.length === 0) {
    sportsBreakdown.innerHTML = "<p class='muted'>No sport data.</p>";
    return;
  }

  sports.forEach((sport) => {
    const div = document.createElement("div");
    div.className = "metric";
    div.innerHTML = `<strong>${sport.sport}</strong><span>${formatNumber(sport.distance_km, 1)} km</span>`;
    sportsBreakdown.appendChild(div);
  });
};

const buildChart = (ctx, labels, values, label) => {
  return new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label,
          data: values,
          backgroundColor: "rgba(79, 70, 229, 0.7)",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      scales: {
        y: {
          beginAtZero: true,
          grid: {
            color: "rgba(148, 163, 184, 0.2)",
          },
        },
        x: {
          grid: {
            display: false,
          },
        },
      },
      plugins: {
        legend: { display: false },
      },
    },
  });
};

const renderCharts = (weekly, monthly) => {
  const weeklyLabels = weekly.map((w) => w.week);
  const weeklyValues = weekly.map((w) => w.distance_km);

  if (weeklyChart) weeklyChart.destroy();
  weeklyChart = buildChart(
    document.getElementById("weeklyChart"),
    weeklyLabels,
    weeklyValues,
    "Weekly Distance (km)"
  );

  const monthlyLabels = monthly.map((m) => m.month);
  const monthlyValues = monthly.map((m) => m.distance_km);

  if (monthlyChart) monthlyChart.destroy();
  monthlyChart = buildChart(
    document.getElementById("monthlyChart"),
    monthlyLabels,
    monthlyValues,
    "Monthly Distance (km)"
  );
};

const renderActivities = (activities) => {
  activitiesTable.innerHTML = "";
  activities.forEach((activity) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${formatDate(activity.start_time)}</td>
      <td>${activity.sport}</td>
      <td>${formatNumber(activity.distance_km, 1)}</td>
      <td>${formatNumber(activity.duration_hours, 2)}</td>
      <td>${activity.avg_heart_rate ? formatNumber(activity.avg_heart_rate, 0) : "-"}</td>
      <td>${activity.avg_power ? formatNumber(activity.avg_power, 0) : "-"}</td>
      <td>${activity.total_ascent_meters ? formatNumber(activity.total_ascent_meters, 0) : "-"}</td>
    `;
    activitiesTable.appendChild(row);
  });
};

const applySearch = () => {
  const term = activitySearch.value.toLowerCase();
  if (!term) {
    renderActivities(activitiesCache);
    return;
  }
  const filtered = activitiesCache.filter((activity) => {
    return (
      activity.sport.toLowerCase().includes(term) ||
      activity.file_name.toLowerCase().includes(term)
    );
  });
  renderActivities(filtered);
};

activitySearch.addEventListener("input", applySearch);

const setLoginStatus = (message, isError = false) => {
  loginStatus.textContent = message;
  loginStatus.style.color = isError ? "#dc2626" : "#475569";
};

const showQueryForm = () => {
  queryCard.style.display = "block";
  tokenCard.style.display = "block";
  loginForm.closest(".hero-card").style.display = "none";
};

const showLoginForm = () => {
  queryCard.style.display = "none";
  tokenCard.style.display = "none";
  loginForm.closest(".hero-card").style.display = "block";
};

const checkSession = async () => {
  try {
    const response = await fetch("/api/garmin/session");
    const data = await response.json();
    if (data.authenticated) {
      showQueryForm();
    } else {
      showLoginForm();
    }
  } catch (error) {
    showLoginForm();
  }
};

// Check session on page load
checkSession();

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setLoginStatus("Logging in...");
  const submitBtn = loginForm.querySelector("button");
  submitBtn.disabled = true;

  const requestPayload = {
    email: loginEmail.value,
    password: loginPassword.value,
  };

  try {
    const response = await fetch("/api/garmin/login", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(requestPayload),
    });

    if (!response.ok) {
      const errorPayload = await response.json();
      throw new Error(errorPayload.detail || "Login failed.");
    }

    const data = await response.json();
    setLoginStatus("Login successful!");
    loginPassword.value = ""; // Clear password
    showQueryForm();
  } catch (error) {
    setLoginStatus(error.message, true);
  } finally {
    submitBtn.disabled = false;
  }
});

logoutBtn.addEventListener("click", async () => {
  try {
    await fetch("/api/garmin/logout", { method: "POST" });
    showLoginForm();
    setLoginStatus("Logged out.");
  } catch (error) {
    console.error("Logout error:", error);
  }
});

const today = new Date();
const startDefault = new Date();
startDefault.setDate(today.getDate() - 90);
startDateInput.value = startDefault.toISOString().slice(0, 10);
endDateInput.value = today.toISOString().slice(0, 10);

queryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setStatus("Fetching activities...");
  const submitBtn = queryForm.querySelector("button");
  submitBtn.disabled = true;

  const requestPayload = {
    start_date: startDateInput.value || null,
    end_date: endDateInput.value || null,
    limit: Number(limitInput.value || 200),
  };

  try {
    const response = await fetch("/api/garmin/analyze", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(requestPayload),
    });

    if (!response.ok) {
      const contentType = response.headers.get("content-type");
      if (contentType && contentType.includes("application/json")) {
        const errorPayload = await response.json();
        throw new Error(errorPayload.detail || "Failed to fetch activities.");
      } else {
        const text = await response.text();
        throw new Error(`Server error (${response.status}): ${text.substring(0, 200)}`);
      }
    }

    const responsePayload = await response.json();
    renderSummary(responsePayload.summary);
    renderSports(responsePayload.summary.sports || []);
    renderCharts(responsePayload.weekly || [], responsePayload.monthly || []);

    activitiesCache = responsePayload.activities || [];
    renderActivities(activitiesCache);
    setStatus("Analysis complete.");
  } catch (error) {
    // If unauthorized, show login form
    if (error.message.includes("401") || error.message.includes("Unauthorized")) {
      showLoginForm();
      setLoginStatus("Session expired. Please login again.", true);
    }
    setStatus(error.message, true);
  } finally {
    submitBtn.disabled = false;
  }
});

tokenForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = tokenFile.files[0];
  if (!file) return;

  setTokenStatus("Uploading tokens...");
  const submitBtn = tokenForm.querySelector("button");
  submitBtn.disabled = true;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch("/api/garmin/tokens", {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const errorPayload = await response.json();
      throw new Error(errorPayload.detail || "Failed to upload tokens.");
    }

    setTokenStatus("Tokens uploaded. You can now analyze activities.");
  } catch (error) {
    setTokenStatus(error.message, true);
  } finally {
    submitBtn.disabled = false;
  }
});
