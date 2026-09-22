document.querySelectorAll('[data-disable-on-submit]').forEach((form) => {
  form.addEventListener('submit', () => {
    form.querySelectorAll('button[type="submit"], button:not([type])').forEach((button) => {
      button.disabled = true;
      button.textContent = 'Working…';
    });
  });
});
