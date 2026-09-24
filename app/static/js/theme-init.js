/* Run before stylesheets: restore the preference without a contradictory reset. */
(() => {
  let theme = "light"; // Preserve the approved steel-blue visual identity by default.
  try {
    const saved = localStorage.getItem("medforensics-theme-v2");
    if (saved === "light" || saved === "dark") theme = saved;
  } catch (_) { /* Storage restrictions must not block the page. */ }
  document.documentElement.dataset.theme = theme;
})();
