"use strict";

// Keep standard page keys useful when the application has its own scrollport.
document.addEventListener("keydown", (event) => {
  if (event.target !== document.body || event.ctrlKey || event.metaKey || event.altKey) return;
  const main = document.getElementById("main-content");
  if (!main || !["PageDown", "PageUp", "Home", "End", " "].includes(event.key)) return;
  event.preventDefault();
  main.focus({ preventScroll: true });
  if (event.key === "Home") main.scrollTop = 0;
  else if (event.key === "End") main.scrollTop = main.scrollHeight;
  else main.scrollBy({ top: main.clientHeight * 0.85 * (event.key === "PageUp" || (event.key === " " && event.shiftKey) ? -1 : 1) });
});

// Read the existing immutable HTML companion into a readable application view.
// Rebuild allowlisted document elements; never adopt scripts, styles, event
// attributes, forms, external resources or executable markup from an artifact.
document.querySelectorAll('[data-report-preview], a[href^="/reports/"][href$="/preview"]').forEach((link) => {
  link.addEventListener("click", async (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const dialog = document.createElement("dialog");
    dialog.className = "report-preview-dialog";
    dialog.setAttribute("aria-label", "Report companion preview");
    const header = document.createElement("header");
    const title = document.createElement("h2");
    title.textContent = "Report Companion";
    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "Close preview";
    close.addEventListener("click", () => dialog.close());
    header.append(title, close);
    const content = document.createElement("article");
    content.className = "report-preview-content";
    content.setAttribute("aria-live", "polite");
    content.textContent = "Loading the preserved report companion…";
    dialog.append(header, content);
    dialog.addEventListener("close", () => { dialog.remove(); link.focus(); });
    document.body.append(dialog);
    dialog.showModal();
    close.focus();
    try {
      const response = await fetch(link.href, { credentials: "same-origin" });
      if (!response.ok || !response.headers.get("content-type")?.includes("text/html")) throw new Error("unavailable");
      const source = new DOMParser().parseFromString(await response.text(), "text/html");
      const allowed = new Set(["ARTICLE", "SECTION", "DIV", "P", "H1", "H2", "H3", "H4", "TABLE", "THEAD", "TBODY", "TFOOT", "TR", "TH", "TD", "STRONG", "B", "EM", "I", "SMALL", "CODE", "PRE", "UL", "OL", "LI", "DL", "DT", "DD", "BR", "HR", "BLOCKQUOTE", "SPAN"]);
      const copy = (node) => {
        if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.textContent);
        if (node.nodeType !== Node.ELEMENT_NODE || ["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "LINK", "META"].includes(node.tagName)) return document.createDocumentFragment();
        const safe = allowed.has(node.tagName) ? document.createElement(node.tagName.toLowerCase()) : document.createDocumentFragment();
        node.childNodes.forEach((child) => safe.append(copy(child)));
        return safe;
      };
      content.replaceChildren(...[...source.body.childNodes].map(copy));
      content.setAttribute("data-report-preview-loaded", "true");
    } catch (_) {
      content.textContent = "The preserved companion could not be loaded. Close this preview and use the report's PDF or JSON download.";
    }
  });
});

document.querySelectorAll("[data-history]").forEach((button) => {
  button.addEventListener("click", () => {
    if (button.dataset.history === "back") window.history.back();
    else window.history.forward();
  });
});

const timeNode = document.querySelector("[data-current-time]");
if (timeNode) {
  const now = new Date();
  timeNode.textContent = now.toLocaleString([], {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    document.querySelectorAll("details[open]").forEach((item) => item.removeAttribute("open"));
  }
});

// Turn the panel overflow markers into a small, consistent control.  The only
// panel action currently needed is collapse/expand; keeping that action local
// avoids inventing page-specific behaviour behind a shared icon.
document.querySelectorAll("header > span").forEach((marker) => {
  if (marker.textContent.trim() !== "•••") return;
  const header = marker.parentElement;
  const panel = header?.parentElement;
  if (!header || !panel) return;
  const title = header.querySelector("h2")?.textContent.trim() || "Panel";
  panel.dataset.collapsibleCard = "";

  const menu = document.createElement("details");
  menu.className = "card-overflow-menu";
  const summary = document.createElement("summary");
  summary.textContent = "•••";
  summary.setAttribute("aria-label", `${title} options`);
  summary.title = `${title} options`;
  const menuBody = document.createElement("div");
  menuBody.setAttribute("role", "menu");
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.setAttribute("role", "menuitem");
  toggle.textContent = "Collapse panel";
  toggle.addEventListener("click", () => {
    const collapsed = panel.classList.toggle("is-collapsed");
    toggle.textContent = collapsed ? "Expand panel" : "Collapse panel";
    toggle.setAttribute("aria-expanded", String(!collapsed));
    menu.open = false;
    summary.focus();
  });
  menuBody.append(toggle);
  menu.append(summary, menuBody);
  marker.replaceWith(menu);
});

const notificationPreferences = document.querySelector("[data-notification-preferences]");
if (notificationPreferences) {
  const switches = [...notificationPreferences.querySelectorAll("[data-notification-switch]")];
  const submit = notificationPreferences.querySelector('[type="submit"]');
  const status = notificationPreferences.querySelector("[data-notification-preference-status]");
  const saved = new Map(switches.map((control) => [control, control.checked]));
  switches.forEach((control) => control.setAttribute("aria-checked", String(control.checked)));

  const savePreferences = async () => {
    // Capture checkbox values before temporarily disabling the controls. Disabled
    // form fields are omitted from FormData by the browser.
    const payload = new FormData(notificationPreferences);
    switches.forEach((control) => { control.disabled = true; });
    if (submit) submit.disabled = true;
    if (status) status.textContent = "Saving preferences…";
    try {
      const response = await fetch(notificationPreferences.action, {
        method: "POST",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
        body: payload,
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || !result.ok) throw new Error(result.message || "Preferences could not be saved");
      switches.forEach((control) => saved.set(control, control.checked));
      if (status) status.textContent = "Preferences saved to your account.";
    } catch (_) {
      switches.forEach((control) => {
        control.checked = saved.get(control);
        control.setAttribute("aria-checked", String(control.checked));
      });
      if (status) status.textContent = "Preferences could not be saved. Please try again.";
    } finally {
      switches.forEach((control) => { control.disabled = false; });
      if (submit) submit.disabled = false;
    }
  };

  switches.forEach((control) => control.addEventListener("change", () => {
    control.setAttribute("aria-checked", String(control.checked));
    savePreferences();
  }));
  notificationPreferences.addEventListener("submit", (event) => {
    event.preventDefault();
    savePreferences();
  });
}

document.querySelectorAll("[data-density]").forEach((button) => {
  button.addEventListener("click", () => {
    const density = button.dataset.density;
    document.documentElement.dataset.density = density;
    document.querySelectorAll("[data-density]").forEach((item) => {
      item.classList.toggle("active", item === button);
    });
    try { localStorage.setItem("medforensics-density", density); } catch (_) {}
  });
});

try {
  const savedDensity = localStorage.getItem("medforensics-density");
  if (savedDensity) {
    document.documentElement.dataset.density = savedDensity;
    document.querySelectorAll("[data-density]").forEach((item) => {
      item.classList.toggle("active", item.dataset.density === savedDensity);
    });
  }
} catch (_) {}

const densitySelect = document.querySelector("[data-density-select]");
if (densitySelect) {
  try { densitySelect.value = localStorage.getItem("medforensics-density") || "comfortable"; } catch (_) {}
  document.documentElement.dataset.density = densitySelect.value;
  densitySelect.addEventListener("change", () => {
    document.documentElement.dataset.density = densitySelect.value;
    try { localStorage.setItem("medforensics-density", densitySelect.value); } catch (_) {}
  });
}

const themeButtons = [...document.querySelectorAll("[data-theme-option]")];
const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");
const applyTheme = (choice) => {
  const resolved = choice === "auto" ? (systemTheme.matches ? "dark" : "light") : choice;
  document.documentElement.dataset.colorScheme = resolved;
  themeButtons.forEach((button) => {
    const active = button.dataset.themeOption === choice;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
};
let savedTheme = "light";
try { savedTheme = localStorage.getItem("medforensics-theme") || "light"; } catch (_) {}
applyTheme(savedTheme);
if (themeButtons.length) {
  themeButtons.forEach((button) => button.addEventListener("click", () => {
    const choice = button.dataset.themeOption;
    applyTheme(choice);
    try { localStorage.setItem("medforensics-theme", choice); } catch (_) {}
  }));
}
systemTheme.addEventListener("change", () => {
  try { if (localStorage.getItem("medforensics-theme") === "auto") applyTheme("auto"); } catch (_) {}
});

const connectorStatus = document.querySelector("[data-account-connector-status]");
if (connectorStatus) {
  fetch(connectorStatus.dataset.statusUrl, { headers: { Accept: "application/json" } })
    .then((response) => response.ok ? response.json() : Promise.reject(new Error(response.status === 403 ? "restricted" : "status unavailable")))
    .then((result) => {
      connectorStatus.textContent = String(result.status || "Unavailable").replaceAll("_", " ");
      const message = document.querySelector("[data-account-connector-message]");
      if (message) message.textContent = `Service: ${result.service || "Unavailable"}. Authentication: ${result.authentication || "Not verified"}. ${result.message || ""}`;
    })
    .catch((error) => {
      connectorStatus.textContent = error.message === "restricted" ? "Restricted" : "Unavailable";
      const message = document.querySelector("[data-account-connector-message]");
      if (message) message.textContent = error.message === "restricted" ? "Your role cannot query this connector endpoint." : "The connector status endpoint could not be reached. Open connection details to retry.";
    });
}

const caseFilter = document.querySelector("[data-case-filter-form]");
if (caseFilter) {
  const search = caseFilter.querySelector('input[name="q"]');
  const severity = caseFilter.querySelector('select[name="severity"]');
  const period = caseFilter.querySelector('select[name="period"]');
  const rows = [...document.querySelectorAll("[data-case-row]")];
  const resultCount = document.querySelector("[data-filter-result]");
  const initialPeriod = new URLSearchParams(window.location.search).get("period");
  if (period && ["7", "30", "90"].includes(initialPeriod)) period.value = initialPeriod;
  const empty = document.querySelector("[data-case-empty]");
  const applyCaseFilters = () => {
    const needle = search.value.trim().toLocaleLowerCase();
    const selected = severity.value;
    const since = period?.value ? Date.now() - Number(period.value) * 86400000 : null;
    let visible = 0;
    rows.forEach((row) => {
      const matchesText = !needle || row.dataset.search.includes(needle);
      const matchesSeverity = !selected || row.dataset.severity === selected;
      const rawDate = row.dataset.firstSeen;
      const firstSeen = Date.parse(rawDate && !/(Z|[+-]\d\d:\d\d)$/.test(rawDate) ? rawDate + "Z" : rawDate);
      const matchesPeriod = since === null || (Number.isFinite(firstSeen) && firstSeen >= since);
      row.hidden = !(matchesText && matchesSeverity);
      if (!matchesPeriod) row.hidden = true;
      if (!row.hidden) visible += 1;
    });
    if (empty) empty.hidden = visible !== 0;
    if (resultCount) resultCount.textContent = `${visible} of ${rows.length} saved records shown`;
    document.querySelectorAll("[data-severity-filter]").forEach((button) => {
      const active = button.dataset.severityFilter === selected;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    const params = new URLSearchParams(window.location.search);
    needle ? params.set("q", search.value.trim()) : params.delete("q");
    selected ? params.set("severity", selected) : params.delete("severity");
    period?.value ? params.set("period", period.value) : params.delete("period");
    window.history.replaceState({}, "", `${window.location.pathname}?${params.toString()}`.replace(/\?$/, ""));
  };
  caseFilter.addEventListener("submit", (event) => { event.preventDefault(); applyCaseFilters(); });
  search.addEventListener("input", applyCaseFilters);
  severity.addEventListener("change", applyCaseFilters);
  period?.addEventListener("change", applyCaseFilters);
  document.querySelector("[data-reset-case-filters]")?.addEventListener("click", () => {
    search.value = ""; severity.value = ""; if (period) period.value = ""; applyCaseFilters();
  });
  document.querySelectorAll("[data-severity-filter]").forEach((button) => {
    button.addEventListener("click", () => { severity.value = severity.value === button.dataset.severityFilter ? "" : button.dataset.severityFilter; applyCaseFilters(); });
  });
  applyCaseFilters();
}

document.querySelectorAll("[data-progress]").forEach((bar) => {
  const value = Math.max(0, Math.min(100, Number(bar.dataset.progress) || 0));
  bar.style.width = value + "%";
});

const activityBars = [...document.querySelectorAll("[data-bar]")];
const maxActivity = Math.max(1, ...activityBars.map((bar) => Number(bar.dataset.bar) || 0));
activityBars.forEach((bar) => {
  const value = Number(bar.dataset.bar) || 0;
  const column = bar.querySelector("i");
  if (column) column.style.height = value === 0 ? "2px" : Math.max(12, (value / maxActivity) * 100) + "%";
});

// Close transient menus when focus moves to a different pointer target.
document.addEventListener("click", (event) => {
  document.querySelectorAll(".mono-account[open],.mono-notifications[open],.dock-more[open],.case-more-filters[open],.card-overflow-menu[open]").forEach((menu) => {
    if (!menu.contains(event.target)) menu.open = false;
  });
});

// Read the existing authorized audit list; no account endpoint or data contract
// is added. Text nodes prevent stored event content from becoming markup.
const auditPreview = document.querySelector("[data-audit-preview]");
if (auditPreview) {
  fetch(auditPreview.dataset.auditUrl, {credentials: "same-origin", headers: {Accept: "text/html"}})
    .then((response) => response.ok ? response.text() : Promise.reject(new Error("Audit unavailable")))
    .then((html) => {
      const documentCopy = new DOMParser().parseFromString(html, "text/html");
      const records = [...documentCopy.querySelectorAll("[data-audit-source] tbody tr")]
        .filter((row) => row.cells.length === 7).slice(0, 3);
      if (!records.length) return;
      const target = auditPreview.querySelector("[data-audit-preview-rows]");
      const fragment = document.createDocumentFragment();
      records.forEach((source) => {
        const cells = [...source.cells].map((cell) => cell.textContent.trim());
        const row = document.createElement("div");
        row.className = "audit-row";
        row.dataset.auditPreviewRow = "";
        [cells[1], cells[2], cells[3], `${cells[4]} · ${cells[5]}`, "Unavailable"].forEach((value) => {
          const cell = document.createElement("span");
          cell.textContent = value;
          row.append(cell);
        });
        fragment.append(row);
      });
      target.replaceChildren(fragment);
      const fallback = auditPreview.querySelector("[data-audit-fallback]");
      fallback.classList.add("audit-loaded");
      fallback.firstChild.textContent = "Latest saved events (UTC). ";
      fallback.hidden = true;
    })
    .catch(() => { /* Retain the secured audit link and truthful fallback. */ });
}
