document.addEventListener('DOMContentLoaded', () => {
  // =====================================================
  // Storefront Preferences & Theme Manager
  // =====================================================
  const PREFS_KEY = 'shoestore_prefs';
  const DEFAULT_PREFS = {
    theme: 'light',
    sizeSystem: 'UK',
    density: 'comfortable',
    showOffers: true,
    reducedMotion: false,
  };

  const loadPrefs = () => {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      return raw ? { ...DEFAULT_PREFS, ...JSON.parse(raw) } : { ...DEFAULT_PREFS };
    } catch {
      return { ...DEFAULT_PREFS };
    }
  };

  const savePrefs = (prefs) => {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
    } catch {
      // Ignore storage quota errors in restricted browsing modes
    }
  };

  const resolveTheme = (mode) => {
    if (mode === 'system') {
      return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light';
    }
    return mode === 'dark' ? 'dark' : 'light';
  };

  const formatSizeDisplay = (ukLabel, system) => {
    if (!ukLabel || system === 'UK') return ukLabel;
    const isKids = ukLabel.toUpperCase().includes('K');
    const match = ukLabel.match(/(\d+)/);
    if (!match) return ukLabel;
    const num = parseInt(match[1], 10);

    if (system === 'US') {
      return isKids ? `US ${num + 1}K` : `US ${num + 1}`;
    }
    if (system === 'EU') {
      return isKids ? `EU ${num + 17}` : `EU ${num + 34}`;
    }
    return ukLabel;
  };

  const syncSizeLabels = (system) => {
    document.querySelectorAll('[data-size-label]').forEach((el) => {
      el.textContent = formatSizeDisplay(el.dataset.sizeLabel, system);
    });
  };

  let prefs = loadPrefs();
  let heroAutoController = null;

  const applyPrefs = (nextPrefs) => {
    prefs = nextPrefs;
    const root = document.documentElement;
    const resolved = resolveTheme(prefs.theme);

    root.setAttribute('data-theme', resolved);
    root.setAttribute('data-density', prefs.density);
    root.setAttribute('data-offers', prefs.showOffers ? 'visible' : 'hidden');
    root.setAttribute('data-motion', prefs.reducedMotion ? 'reduced' : 'normal');
    root.setAttribute('data-size-system', prefs.sizeSystem);

    const navIcon = document.getElementById('navThemeIcon');
    if (navIcon) {
      navIcon.className = resolved === 'dark' ? 'bi bi-moon-stars-fill text-info' : 'bi bi-sun-fill text-warning';
    }

    const themeBadge = document.getElementById('activeThemeBadge');
    if (themeBadge) {
      themeBadge.textContent = prefs.theme === 'system' ? `Auto (${resolved})` : resolved === 'dark' ? 'Dark' : 'Light';
    }

    // Sync Settings drawer inputs
    const themeRadio = document.querySelector(`input[name="prefTheme"][value="${prefs.theme}"]`);
    if (themeRadio) themeRadio.checked = true;
    const sizeRadio = document.querySelector(`input[name="prefSizeSystem"][value="${prefs.sizeSystem}"]`);
    if (sizeRadio) sizeRadio.checked = true;
    const densityRadio = document.querySelector(`input[name="prefDensity"][value="${prefs.density}"]`);
    if (densityRadio) densityRadio.checked = true;

    const offersSwitch = document.getElementById('prefShowOffers');
    if (offersSwitch) offersSwitch.checked = Boolean(prefs.showOffers);

    const motionSwitch = document.getElementById('prefReducedMotion');
    if (motionSwitch) motionSwitch.checked = Boolean(prefs.reducedMotion);

    syncSizeLabels(prefs.sizeSystem);
    if (heroAutoController) {
      heroAutoController.syncMotion(prefs.reducedMotion);
    }
    savePrefs(prefs);
  };

  // Bind Settings drawer controls
  document.querySelectorAll('input[name="prefTheme"]').forEach((el) => {
    el.addEventListener('change', () => applyPrefs({ ...prefs, theme: el.value }));
  });
  document.querySelectorAll('input[name="prefSizeSystem"]').forEach((el) => {
    el.addEventListener('change', () => applyPrefs({ ...prefs, sizeSystem: el.value }));
  });
  document.querySelectorAll('input[name="prefDensity"]').forEach((el) => {
    el.addEventListener('change', () => applyPrefs({ ...prefs, density: el.value }));
  });

  const offersSwitchEl = document.getElementById('prefShowOffers');
  if (offersSwitchEl) {
    offersSwitchEl.addEventListener('change', () => applyPrefs({ ...prefs, showOffers: offersSwitchEl.checked }));
  }

  const motionSwitchEl = document.getElementById('prefReducedMotion');
  if (motionSwitchEl) {
    motionSwitchEl.addEventListener('change', () => applyPrefs({ ...prefs, reducedMotion: motionSwitchEl.checked }));
  }

  const resetPrefsBtn = document.getElementById('resetPrefsBtn');
  if (resetPrefsBtn) {
    resetPrefsBtn.addEventListener('click', () => applyPrefs({ ...DEFAULT_PREFS }));
  }

  if (window.matchMedia) {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    if (mediaQuery.addEventListener) {
      mediaQuery.addEventListener('change', () => {
        if (prefs.theme === 'system') applyPrefs(prefs);
      });
    }
  }

  // =====================================================
  // Interactive animated navbar logo burst on click
  // =====================================================
  const brandLogo = document.getElementById('shoeStoreLogo');
  if (brandLogo) {
    brandLogo.addEventListener('pointerdown', () => {
      brandLogo.classList.remove('is-energized');
      void brandLogo.offsetWidth;
      brandLogo.classList.add('is-energized');
    });
  }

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
        // Clipboard API may be blocked in non-HTTPS contexts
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

      const stopAuto = () => {
        if (timerId) {
          clearInterval(timerId);
          timerId = null;
        }
      };

      const startAuto = () => {
        stopAuto();
        if (!prefs.reducedMotion) {
          timerId = setInterval(() => setSlide(activeIdx + 1), 5000);
        }
      };

      heroAutoController = {
        syncMotion: (isReduced) => (isReduced ? stopAuto() : startAuto()),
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
      const displayLabel = formatSizeDisplay(radio.value, prefs.sizeSystem);
      if (stockHint) {
        stockHint.textContent = stock <= 4 ? `Only ${stock} pairs left in ${displayLabel}` : `${stock} pairs ready to ship`;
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
        syncSizeLabels(prefs.sizeSystem);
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

  // Initial preference hydration
  applyPrefs(prefs);
});
