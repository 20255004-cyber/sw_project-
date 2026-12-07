(() => {
  const REFRESH_INTERVAL_MS = 30000;
  const INSTANCE_KEY = "__scppmsOccupancyRefreshInitialized";
  if (window[INSTANCE_KEY]) {
    return;
  }
  window[INSTANCE_KEY] = true;

  let refreshTimer = null;
  let requestPending = false;
  let refreshQueued = false;

  const setText = (element, value) => {
    if (element) {
      element.textContent = value == null ? "" : String(value);
    }
  };

  const clearChildren = (element) => {
    while (element && element.firstChild) {
      element.removeChild(element.firstChild);
    }
  };

  const addDefinition = (list, label, value, className) => {
    const wrapper = document.createElement("div");
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = label;
    detail.textContent = String(value);
    if (className) {
      detail.className = className;
    }
    wrapper.append(term, detail);
    list.appendChild(wrapper);
  };

  const renderZones = (zones) => {
    const container = document.getElementById("zone-list");
    if (!container) {
      return;
    }
    clearChildren(container);
    if (zones.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "No parking zones are configured.";
      container.appendChild(empty);
      return;
    }

    zones.forEach((zone) => {
      const card = document.createElement("article");
      card.className = "zone-card";
      card.dataset.zoneId = String(zone.zone_id);

      const heading = document.createElement("div");
      heading.className = "zone-card-heading";
      const nameAndStatus = document.createElement("div");
      const name = document.createElement("h3");
      name.className = "zone-name";
      name.textContent = zone.zone_name;
      const status = document.createElement("span");
      status.className = `zone-status ${String(zone.zone_status).toLowerCase()}`;
      status.textContent = zone.zone_status;
      nameAndStatus.append(name, status);

      const percentage = document.createElement("span");
      percentage.className = "zone-percent";
      percentage.textContent = `${Number(zone.occupancy_percentage).toFixed(1)}%`;
      heading.append(nameAndStatus, percentage);

      const progress = document.createElement("progress");
      progress.className = "occupancy-progress";
      progress.max = 100;
      progress.value = Number(zone.occupancy_percentage);
      progress.textContent = percentage.textContent;

      const metrics = document.createElement("dl");
      metrics.className = "zone-metrics";
      addDefinition(metrics, "Occupied", zone.occupied_spaces, "zone-occupied");
      addDefinition(metrics, "Available", zone.available_spaces, "zone-available");
      addDefinition(metrics, "Capacity", zone.total_capacity, "zone-capacity");

      const updated = document.createElement("p");
      updated.className = "zone-updated";
      updated.textContent = `Last space update: ${zone.last_updated || "Not recorded"}`;

      const sensor = document.createElement("p");
      sensor.className = "sensor-reading";
      sensor.textContent = `Sensor: ${zone.sensor_status}`;
      if (zone.sensor_occupied_spaces !== null) {
        sensor.textContent += ` (${zone.sensor_occupied_spaces} observed)`;
      }

      const issues = document.createElement("ul");
      issues.className = "zone-issues";
      issues.setAttribute("aria-label", "Zone data warnings");
      (zone.consistency_issues || []).forEach((issue) => {
        const item = document.createElement("li");
        item.textContent = issue.message;
        issues.appendChild(item);
      });

      card.append(heading, progress, metrics, updated, sensor, issues);
      container.appendChild(card);
    });
  };

  const renderIssues = (issues) => {
    const list = document.getElementById("consistency-issues");
    if (!list) {
      return;
    }
    clearChildren(list);
    if (!issues || issues.length === 0) {
      const item = document.createElement("li");
      item.textContent = "No occupancy consistency warnings.";
      list.appendChild(item);
      return;
    }
    issues.forEach((issue) => {
      const item = document.createElement("li");
      item.className = String(issue.severity || "").toLowerCase();
      item.textContent = issue.message;
      list.appendChild(item);
    });
  };

  const renderGateActivity = (events) => {
    const list = document.getElementById("gate-activity");
    if (!list) {
      return;
    }
    clearChildren(list);
    if (!events || events.length === 0) {
      const item = document.createElement("li");
      item.className = "empty-state";
      item.textContent = "No recent gate activity.";
      list.appendChild(item);
      return;
    }
    events.forEach((event) => {
      const item = document.createElement("li");
      const eventLabel = document.createElement("span");
      eventLabel.className = "activity-event";
      eventLabel.textContent = `${event.event_type} · ${event.decision}`;
      const description = document.createElement("span");
      const zoneLabel =
        event.zone_id === null ? "Unassigned" : `Zone ${event.zone_id}`;
      const plateLabel =
        event.plate_number === null ? "No valid plate submitted" : event.plate_number;
      description.textContent =
        `${plateLabel} — ${zoneLabel} — ${event.reason}`;
      const timestamp = document.createElement("time");
      timestamp.textContent = event.event_timestamp;
      const latency = document.createElement("span");
      latency.textContent = `${Number(event.execution_time_ms).toFixed(2)} ms`;
      item.append(eventLabel, description, timestamp, latency);
      list.appendChild(item);
    });
  };

  const renderDashboard = (data) => {
    if (
      !data ||
      !Array.isArray(data.zones) ||
      !data.overall ||
      !Array.isArray(data.recent_gate_activity)
    ) {
      throw new Error("The occupancy response has an invalid shape.");
    }
    const isCount = (value) => Number.isSafeInteger(value) && value >= 0;
    const overall = data.overall;
    if (
      !isCount(overall.total_capacity) ||
      !isCount(overall.occupied_spaces) ||
      !isCount(overall.available_spaces) ||
      overall.occupied_spaces > overall.total_capacity ||
      overall.available_spaces !==
        overall.total_capacity - overall.occupied_spaces ||
      !Number.isFinite(overall.occupancy_percentage) ||
      overall.occupancy_percentage < 0 ||
      overall.occupancy_percentage > 100
    ) {
      throw new Error("The occupancy response contains invalid totals.");
    }
    for (const zone of data.zones) {
      if (
        !zone ||
        !Number.isSafeInteger(zone.zone_id) ||
        zone.zone_id < 1 ||
        typeof zone.zone_name !== "string" ||
        !isCount(zone.total_capacity) ||
        !isCount(zone.occupied_spaces) ||
        !isCount(zone.available_spaces) ||
        zone.occupied_spaces > zone.total_capacity ||
        zone.available_spaces !== zone.total_capacity - zone.occupied_spaces ||
        !Number.isFinite(zone.occupancy_percentage) ||
        zone.occupancy_percentage < 0 ||
        zone.occupancy_percentage > 100 ||
        typeof zone.zone_status !== "string" ||
        typeof zone.sensor_status !== "string" ||
        !Array.isArray(zone.consistency_issues)
      ) {
        throw new Error("The occupancy response contains an invalid zone.");
      }
    }
    if (
      typeof data.sensor_status !== "string" ||
      typeof data.sensor_message !== "string" ||
      (data.last_updated !== null && typeof data.last_updated !== "string") ||
      !data.consistency ||
      typeof data.consistency.is_consistent !== "boolean" ||
      !Array.isArray(data.consistency.issues) ||
      data.consistency.issues.some(
        (issue) => !issue || typeof issue.message !== "string",
      ) ||
      data.recent_gate_activity.some(
        (event) =>
          !event ||
          !Number.isSafeInteger(event.entry_id) ||
          typeof event.event_type !== "string" ||
          typeof event.decision !== "string" ||
          (event.plate_number !== null &&
            typeof event.plate_number !== "string") ||
          (event.plate_number === null && event.decision !== "DENIED") ||
          typeof event.reason !== "string" ||
          typeof event.event_timestamp !== "string" ||
          (event.zone_id !== null && !Number.isSafeInteger(event.zone_id)) ||
          !Number.isFinite(event.execution_time_ms) ||
          event.execution_time_ms < 0,
      )
    ) {
      throw new Error("The occupancy response contains invalid status details.");
    }
    for (const zone of data.zones) {
      if (
        zone.zone_id < 1 ||
        (zone.last_updated !== null && typeof zone.last_updated !== "string") ||
        (zone.sensor_occupied_spaces !== null &&
          !isCount(zone.sensor_occupied_spaces)) ||
        (zone.sensor_matches !== null &&
          typeof zone.sensor_matches !== "boolean") ||
        zone.consistency_issues.some(
          (issue) => !issue || typeof issue.message !== "string",
        )
      ) {
        throw new Error("The occupancy response contains invalid zone details.");
      }
    }
    setText(
      document.getElementById("overall-capacity"),
      data.overall.total_capacity,
    );
    setText(
      document.getElementById("overall-occupied"),
      data.overall.occupied_spaces,
    );
    setText(
      document.getElementById("overall-available"),
      data.overall.available_spaces,
    );
    setText(
      document.getElementById("overall-percentage"),
      `${Number(data.overall.occupancy_percentage).toFixed(1)}%`,
    );
    setText(
      document.getElementById("snapshot-updated"),
      data.last_updated
        ? `Data updated ${data.last_updated}`
        : "No space update recorded",
    );
    setText(
      document.getElementById("sensor-status"),
      `${data.sensor_status} — ${data.sensor_message}`,
    );
    renderZones(data.zones);
    renderIssues(data.consistency ? data.consistency.issues : []);
    renderGateActivity(data.recent_gate_activity);
    const initialError = document.querySelector(".occupancy-initial-error");
    if (initialError) {
      initialError.remove();
    }
    setText(
      document.getElementById("last-refresh"),
      new Date().toLocaleString(),
    );
  };

  const refreshOccupancy = async () => {
    if (requestPending) {
      refreshQueued = true;
      return;
    }
    requestPending = true;
    const refreshButton = document.getElementById("refresh-occupancy");
    if (refreshButton) {
      refreshButton.disabled = true;
    }
    setText(document.getElementById("refresh-status"), "Refreshing occupancy...");
    try {
      const response = await fetch("/api/occupancy", { cache: "no-store" });
      if (!response.ok) {
        throw new Error(`Occupancy API returned HTTP ${response.status}.`);
      }
      renderDashboard(await response.json());
      setText(
        document.getElementById("refresh-status"),
        "Occupancy refreshed.",
      );
    } catch (error) {
      setText(
        document.getElementById("refresh-status"),
        "Refresh failed; showing the last successful data.",
      );
    } finally {
      requestPending = false;
      if (refreshButton) {
        refreshButton.disabled = false;
      }
      if (refreshQueued && !document.hidden) {
        refreshQueued = false;
        void refreshOccupancy();
      }
    }
  };

  const refreshButton = document.getElementById("refresh-occupancy");
  if (refreshButton) {
    refreshButton.addEventListener("click", () => void refreshOccupancy());
  }

  const startPolling = () => {
    if (refreshTimer === null && !document.hidden) {
      refreshTimer = window.setInterval(refreshOccupancy, REFRESH_INTERVAL_MS);
    }
  };

  const stopPolling = () => {
    if (refreshTimer !== null) {
      window.clearInterval(refreshTimer);
      refreshTimer = null;
    }
  };

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stopPolling();
    } else {
      void refreshOccupancy();
      startPolling();
    }
  });

  void refreshOccupancy();
  startPolling();
})();
