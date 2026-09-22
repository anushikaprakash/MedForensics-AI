"use strict";

const yearTarget = document.querySelector("[data-current-year]");

if (yearTarget) {
    yearTarget.textContent = new Date().getFullYear();
}
