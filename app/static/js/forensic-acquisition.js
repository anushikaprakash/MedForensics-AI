(() => {
  'use strict';

  const form = document.querySelector('[data-acquisition-form]');
  if (!form) return;

  const investigation = form.querySelector('[data-investigation-select]');
  const investigationContext = form.querySelector('[data-investigation-context]');
  const sourceFile = form.querySelector('[data-source-file]');
  const selectedFile = form.querySelector('[data-selected-file]');
  const status = form.querySelector('[data-acquisition-status]');
  const submit = form.querySelector('[data-acquisition-submit]');

  const updateInvestigationContext = () => {
    if (!investigation || !investigationContext) return;
    const option = investigation.options[investigation.selectedIndex];
    investigationContext.textContent = option ? option.textContent.trim() : 'No writable investigations available';
  };

  const updateSelectedFile = () => {
    if (!sourceFile || !selectedFile) return;
    const file = sourceFile.files && sourceFile.files[0];
    selectedFile.textContent = file ? file.name : 'No source file selected';
  };

  investigation?.addEventListener('change', updateInvestigationContext);
  sourceFile?.addEventListener('change', updateSelectedFile);
  form.addEventListener('submit', () => {
    if (status) {
      status.dataset.state = 'submitting';
      const heading = status.querySelector('strong');
      const detail = status.querySelector('p');
      if (heading) heading.textContent = 'Submitting authorized acquisition request';
      if (detail) detail.textContent = 'The existing server workflow is validating the source and authorization.';
    }
    if (submit) {
      submit.disabled = true;
      submit.value = 'Creating verified image…';
    }
  });

  updateInvestigationContext();
  updateSelectedFile();
})();
