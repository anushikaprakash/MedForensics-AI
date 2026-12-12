"use strict";
const root = document.documentElement;
const themeButton = document.querySelector(".theme-toggle");
themeButton?.setAttribute("aria-pressed", String(root.dataset.theme === "light"));
themeButton?.setAttribute("aria-label", root.dataset.theme === "light" ? "Toggle dark mode" : "Toggle light mode");
themeButton?.addEventListener("click", () => {
  const light = root.dataset.theme !== "light";
  root.dataset.theme = light ? "light" : "dark";
  themeButton.setAttribute("aria-pressed", String(light));
  themeButton.setAttribute("aria-label", light ? "Toggle dark mode" : "Toggle light mode");
  try { localStorage.setItem("medforensics-theme-v2", light ? "light" : "dark"); } catch (_) {}
});
document.querySelector(".mobile-toggle")?.addEventListener("click", (event) => {
  const button = event.currentTarget;
  const open = button.getAttribute("aria-expanded") !== "true";
  button.setAttribute("aria-expanded", String(open));
  document.querySelector(".mf-sidebar").classList.toggle("is-open", open);
  document.body.classList.toggle("sidebar-open", open);
});
const sidebarToggle = document.querySelector(".sidebar-collapse-toggle");
const sidebar = document.querySelector(".mf-sidebar");
const applySidebarState = expanded => {
  document.body.classList.toggle("sidebar-expanded", expanded);
  sidebarToggle?.setAttribute("aria-expanded", String(expanded));
  sidebarToggle?.setAttribute("aria-label", expanded ? "Collapse navigation" : "Expand navigation");
  sidebarToggle?.setAttribute("title", expanded ? "Collapse navigation" : "Expand navigation");
};
let sidebarExpanded = false;
try { sidebarExpanded = localStorage.getItem("medforensics-sidebar-expanded") === "true"; } catch (_) {}
applySidebarState(sidebarExpanded);
sidebarToggle?.addEventListener("click", () => {
  const expanded = !document.body.classList.contains("sidebar-expanded");
  applySidebarState(expanded);
  try { localStorage.setItem("medforensics-sidebar-expanded", String(expanded)); } catch (_) {}
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    document.querySelectorAll("details[open]").forEach(item => item.removeAttribute("open"));
    if (document.body.classList.contains("sidebar-expanded")) {
      applySidebarState(false);
      try { localStorage.setItem("medforensics-sidebar-expanded", "false"); } catch (_) {}
    }
  }
});
