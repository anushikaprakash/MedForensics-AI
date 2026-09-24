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
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") document.querySelectorAll("details[open]").forEach(item => item.removeAttribute("open"));
});
