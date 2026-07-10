// ── DATE ──────────────────────────────────────────────────────────────────
function updateDate() {
    const el = document.getElementById('topbar-date');
    if (!el) return;
    const now = new Date();
    el.textContent = now.toLocaleDateString('en-IN', {
        weekday: 'short',
        year:    'numeric',
        month:   'short',
        day:     'numeric'
    });
}
updateDate();

// ── MODALS ────────────────────────────────────────────────────────────────
function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add('open');
}

function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove('open');
}

// Close modal when clicking the overlay background
document.addEventListener('click', function(e) {
    if (e.target.classList.contains('modal-overlay')) {
        e.target.classList.remove('open');
    }
});

// Close modal on Escape key
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        document.querySelectorAll('.modal-overlay.open')
                .forEach(m => m.classList.remove('open'));
    }
});

// ── SELECT HELPER ─────────────────────────────────────────────────────────
// Used by vehicles and drivers edit modals to pre-select values
function setSelectValue(id, value) {
    const el = document.getElementById(id);
    if (!el) return;
    for (let opt of el.options) {
        if (opt.value == value) {
            opt.selected = true;
            break;
        }
    }
}

// ── CONFIRM DELETE ────────────────────────────────────────────────────────
function confirmDelete(formId) {
    if (confirm('Are you sure? This action cannot be undone.')) {
        document.getElementById(formId).submit();
    }
}

// ── PAYMENT PROCESSING ────────────────────────────────────────────────────
function initiatePayment(btn) {
    const pid = btn.dataset.pid;
    const ref = btn.dataset.ref;

    // Show booking reference in modal
    document.getElementById('payment-booking-ref').textContent = ref;

    // Reset modal state
    document.getElementById('payment-loading').style.display = 'block';
    document.getElementById('payment-success').style.display = 'none';

    // Open modal
    openModal('payment-modal');

    // Simulate processing delay then call API
    setTimeout(function() {
        fetch('/payments/pay/' + pid, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        })
        .then(function(response) {
            return response.json();
        })
        .then(function(data) {
            if (data.success) {
                // Show success state
                document.getElementById('payment-loading').style.display = 'none';
                document.getElementById('payment-success').style.display = 'block';
                // Reload page after short delay
                setTimeout(function() {
                    location.reload();
                }, 1800);
            } else {
                closeModal('payment-modal');
                alert(data.message || 'Payment failed. Please try again.');
            }
        })
        .catch(function() {
            closeModal('payment-modal');
            alert('Network error. Please try again.');
        });
    }, 2500);
}

// ── AUTO DISMISS FLASH MESSAGES ───────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(function() {
        document.querySelectorAll('.flash').forEach(function(el) {
            el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
            el.style.opacity    = '0';
            el.style.transform  = 'translateY(-8px)';
            setTimeout(function() { el.remove(); }, 500);
        });
    }, 4000);
});