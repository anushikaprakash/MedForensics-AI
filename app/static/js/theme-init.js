/* Run before stylesheets: restore the preference without a contradictory reset. */
(() => {
  let theme = "light"; // Approved default when no preference is saved.
  try {
    const saved = localStorage.getItem("medforensics-theme");
    if (saved === "light" || saved === "dark") theme = saved;
    else if (saved === "system") theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch (_) { /* Storage restrictions must not block the page. */ }
  document.documentElement.dataset.theme = theme;
})();
