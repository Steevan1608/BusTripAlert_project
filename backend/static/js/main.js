// Main client-side UI enhancements for BusTripAlert

document.addEventListener('DOMContentLoaded', () => {
    // Auto-dismiss non-error alerts after 6 seconds for clean UX
    const alerts = document.querySelectorAll('.alert[data-auto-dismiss="true"]');
    alerts.forEach((alertEl) => {
        setTimeout(() => {
            if (window.bootstrap && window.bootstrap.Alert) {
                const bsAlert = window.bootstrap.Alert.getOrCreateInstance(alertEl);
                bsAlert.close();
            } else {
                alertEl.remove();
            }
        }, 6000);
    });

    // Attach loading spinner indicators to forms marked with data-loading-form
    const forms = document.querySelectorAll('form[data-loading-form="true"]');
    forms.forEach((form) => {
        form.addEventListener('submit', () => {
            if (!form.checkValidity()) {
                return;
            }
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn && !submitBtn.disabled) {
                const loadingLabel = submitBtn.getAttribute('data-loading-text') || 'Processing...';
                submitBtn.dataset.originalHtml = submitBtn.innerHTML;
                submitBtn.disabled = true;
                submitBtn.innerHTML =
                    '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>' +
                    loadingLabel;
            }
        });
    });
});
