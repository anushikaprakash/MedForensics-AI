"use strict";

(() => {
  const targetUrl = document.getElementById("application_url");
  const connectionType = document.getElementById("connection_type");
  const capability = document.getElementById("capability-status");
  const healthPanel = document.getElementById("meridian-health");
  const retryButton = document.getElementById("retry-meridian");
  const useMeridianButton = document.getElementById("use-meridian");

  if (!targetUrl || !connectionType || !capability || !healthPanel || !retryButton || !useMeridianButton) {
    return;
  }

  let connectorVerified = false;
  let connectionChoiceExplicit = Boolean(targetUrl.value.trim()) && connectionType.value === "URL_ONLY_LIMITED";
  const normalize = value => value.trim().replace(/\/+$/, "").toLowerCase();
  const detectCapability = () => {
    const message = document.querySelector(".connection-type-card .capability-message");
    const badge = capability.querySelector(".capability-badge");
    if (!message || !badge) return;

    if (!targetUrl.value.trim()) {
      capability.className = "connection-capability reference-connector-row";
      message.textContent = "Enter an authorized application URL to determine the available connection.";
      badge.textContent = "Not Connected";
      return;
    }
    if (normalize(targetUrl.value) === normalize(capability.dataset.meridianUrl || "") && !(connectionChoiceExplicit && connectionType.value === "URL_ONLY_LIMITED")) {
      connectionType.value = "CONNECTED_APPLICATION";
      capability.className = "connection-capability reference-connector-row is-connected";
      message.textContent = connectorVerified ? "Meridian authenticated. Authorized, read-only evidence collection is available." : "Meridian selected. Authentication must be verified before evidence collection.";
      badge.textContent = connectorVerified ? "Connected" : "Not verified";
      return;
    }
    connectionType.value = "URL_ONLY_LIMITED";
    capability.className = "connection-capability reference-connector-row is-limited";
    message.textContent = "LIMITED FORENSIC ACCESS — attach authorized logs, PCAP, memory, logical files, suspicious files, or metadata-bearing files.";
    badge.textContent = "Limited";
  };

  const checkMeridian = async () => {
    const state = document.getElementById("meridian-state");
    if (!state) return false;
    connectorVerified = false;
    retryButton.disabled = true;
    retryButton.setAttribute("aria-busy", "true");
    state.textContent = "CHECKING — contacting Meridian and verifying connector authentication…";
    const description = document.querySelector("[data-connector-description]");
    if (description) description.textContent = "Checking the local service and connector authentication…";
    healthPanel.className = "connector-table";
    healthPanel.setAttribute("aria-busy", "true");
    healthPanel.dataset.connectorStatus = "CHECKING";
    try {
      const response = await fetch(healthPanel.dataset.statusUrl, {
        headers: {"Accept": "application/json"},
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const result = await response.json();
      document.getElementById("meridian-service").textContent = result.service;
      document.getElementById("meridian-auth").textContent = result.authentication;
      document.getElementById("meridian-base").textContent = result.base_url;
      document.getElementById("meridian-checked").textContent = result.last_checked;
      state.textContent = `${result.status} — ${result.message}`;
      healthPanel.className = `connector-table ${result.status === "CONNECTED" ? "is-connected" : "is-limited"}`;
      connectorVerified = result.status === "CONNECTED";
      healthPanel.dataset.connectorStatus = String(result.status || "UNAVAILABLE");
      if (description) description.textContent = connectorVerified ? "Local service and authentication verified." : "The connector is not verified. Current status:";
      return connectorVerified;
    } catch (_error) {
      document.getElementById("meridian-service").textContent = "UNKNOWN";
      document.getElementById("meridian-auth").textContent = "NOT VERIFIED";
      document.getElementById("meridian-checked").textContent = new Date().toISOString();
      state.textContent = "UNAVAILABLE — connection check could not reach the local status endpoint. Meridian service health is unknown.";
      healthPanel.dataset.connectorStatus = "UNAVAILABLE";
      healthPanel.className = "connector-table is-limited";
      if (description) description.textContent = "The status endpoint could not be reached. Retry below.";
      return false;
    } finally {
      retryButton.disabled = false;
      healthPanel.setAttribute("aria-busy", "false");
      retryButton.removeAttribute("aria-busy");
      healthPanel.querySelectorAll(".loading").forEach((item) => item.classList.remove("loading"));
      detectCapability();
    }
  };

  targetUrl.addEventListener("input", () => { connectionChoiceExplicit = false; detectCapability(); });
  connectionType.addEventListener("change", () => { connectionChoiceExplicit = true; detectCapability(); });
  useMeridianButton.addEventListener("click", async () => {
    document.getElementById("application_name").value = useMeridianButton.dataset.name;
    targetUrl.value = useMeridianButton.dataset.url;
    connectionType.value = "CONNECTED_APPLICATION";
    connectionChoiceExplicit = false;
    document.getElementById("investigation_title").value ||= "Meridian Authentication Incident Investigation";
    detectCapability();
    await checkMeridian();
  });
  retryButton.addEventListener("click", checkMeridian);
  detectCapability();
  checkMeridian();
})();
