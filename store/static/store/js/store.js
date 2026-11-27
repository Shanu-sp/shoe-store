document.addEventListener('DOMContentLoaded', () => {
  // Floating toast notifications: dismiss button + auto-dismiss
  document.querySelectorAll('.store-toast').forEach((toastEl) => {
    const dismiss = () => {
      toastEl.classList.add('is-hiding');
      setTimeout(() => toastEl.remove(), 220);
    };

    const closeBtn = toastEl.querySelector('[data-toast-close]');
    if (closeBtn) {
      closeBtn.addEventListener('click', dismiss);
    }

    if (toastEl.dataset.autoDismiss === 'true') {
      setTimeout(dismiss, 4500);
    }
  });

  // Top promo bar click-to-copy coupon code
  document.querySelectorAll('[data-copy-code]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const code = btn.dataset.copyCode;
      const pill = btn.querySelector('.copy-pill');
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(code);
        }
      } catch (err) {
        // Clipboard API may be blocked in non-HTTPS contexts; still provide UX feedback
      }
      if (pill) {
        const prev = pill.textContent;
        pill.textContent = 'Copied ✓';
        setTimeout(() => {
          pill.textContent = prev;
        }, 2000);
      }
    });
  });

  // Press "/" anywhere outside inputs to focus navbar search
  const navSearchInput = document.getElementById('nav-search-input');
  if (navSearchInput) {
    document.addEventListener('keydown', (e) => {
      const tag = (e.target && e.target.tagName) || '';
      if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(tag)) {
        e.preventDefault();
        navSearchInput.focus();
      }
    });
  }

  // Hero interactive sneaker spotlight switcher
  const heroStage = document.getElementById('hero-spotlight-stage');
  if (heroStage) {
    const slides = Array.from(heroStage.querySelectorAll('[data-spotlight-slide]'));
    const triggers = Array.from(heroStage.querySelectorAll('[data-spotlight-trigger]'));
    if (slides.length > 1) {
      let activeIdx = 0;
      let timerId = null;

      const setSlide = (idx) => {
        activeIdx = idx % slides.length;
        slides.forEach((s, i) => s.classList.toggle('is-active', i === activeIdx));
        triggers.forEach((t, i) => t.classList.toggle('is-active', i === activeIdx));
      };

      const startAuto = () => {
        stopAuto();
        timerId = setInterval(() => setSlide(activeIdx + 1), 5000);
      };

      const stopAuto = () => {
        if (timerId) {
          clearInterval(timerId);
          timerId = null;
        }
      };

      triggers.forEach((btn, idx) => {
        btn.addEventListener('click', () => {
          setSlide(idx);
          startAuto();
        });
      });

      heroStage.addEventListener('mouseenter', stopAuto);
      heroStage.addEventListener('mouseleave', startAuto);
      startAuto();
    }
  }

  // Quantity stepper controls on Product Detail page
  document.querySelectorAll('[data-qty-stepper]').forEach((wrapper) => {
    const input = wrapper.querySelector('input[type="number"]');
    const decBtn = wrapper.querySelector('[data-qty-dec]');
    const incBtn = wrapper.querySelector('[data-qty-inc]');
    if (!input || !decBtn || !incBtn) return;

    decBtn.addEventListener('click', () => {
      const current = parseInt(input.value || '1', 10);
      const min = parseInt(input.min || '1', 10);
      if (current > min) input.value = current - 1;
    });

    incBtn.addEventListener('click', () => {
      const current = parseInt(input.value || '1', 10);
      const max = parseInt(input.max || '99', 10);
      if (current < max) input.value = current + 1;
    });
  });

  // Update available stock label when a shoe size radio changes
  const stockHint = document.getElementById('selected-size-stock');
  const qtyInput = document.getElementById('detail-qty-input');
  document.querySelectorAll('.size-option-input').forEach((radio) => {
    radio.addEventListener('change', () => {
      const stock = parseInt(radio.dataset.stock || '10', 10);
      if (stockHint) {
        stockHint.textContent = stock <= 4 ? `Only ${stock} pairs left in ${radio.value}` : `${stock} pairs ready to ship`;
      }
      if (qtyInput) {
        qtyInput.max = stock;
        if (parseInt(qtyInput.value || '1', 10) > stock) {
          qtyInput.value = stock;
        }
      }
    });
  });

  // Progressive Load More for catalog grids
  const loadMoreBtn = document.getElementById('load-more-btn');
  const catalogGrid = document.getElementById('catalog-grid');
  const shownCountEl = document.getElementById('shown-count');
  const progressBarEl = document.getElementById('catalog-progress-bar');

  if (loadMoreBtn && catalogGrid) {
    loadMoreBtn.addEventListener('click', async () => {
      const nextPage = loadMoreBtn.dataset.nextPage;
      if (!nextPage) return;

      const originalLabel = loadMoreBtn.innerHTML;
      loadMoreBtn.disabled = true;
      loadMoreBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Loading...';

      try {
        const url = new URL(window.location.href);
        url.searchParams.set('page', nextPage);
        url.searchParams.set('partial', '1');

        const resp = await fetch(url.toString(), { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
        if (!resp.ok) throw new Error('Failed to load');
        const data = await resp.json();

        catalogGrid.insertAdjacentHTML('beforeend', data.html);
        if (shownCountEl) shownCountEl.textContent = data.shown_count;
        if (progressBarEl) progressBarEl.style.width = `${data.progress_percent}%`;

        if (data.has_next && data.next_page) {
          loadMoreBtn.dataset.nextPage = data.next_page;
          loadMoreBtn.disabled = false;
          loadMoreBtn.innerHTML = originalLabel;
        } else {
          loadMoreBtn.outerHTML = '<span class="small text-muted fw-semibold">You\'ve viewed all matching shoes.</span>';
        }
      } catch (err) {
        loadMoreBtn.disabled = false;
        loadMoreBtn.innerHTML = originalLabel;
      }
    });
  }
});
