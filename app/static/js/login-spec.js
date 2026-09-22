"use strict";
document.querySelector(".password-toggle")?.addEventListener("click", event => {
  const input = document.querySelector('input[name="password"]');
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  event.currentTarget.setAttribute("aria-pressed", String(show));
  event.currentTarget.setAttribute("aria-label", show ? "Hide password" : "Show password");
});
