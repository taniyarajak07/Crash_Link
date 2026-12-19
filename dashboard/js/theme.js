// CrashLink Theme Manager (Light / Dark Mode with localStorage persistence)
(function() {
  const THEME_KEY = 'crashlink_theme';
  
  function getSystemTheme() {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function setTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
    updateThemeUI(theme);
  }

  function updateThemeUI(theme) {
    const label = document.getElementById('themeLabel');
    const toggleBtn = document.getElementById('themeToggleBtn');
    if (!toggleBtn) return;
    
    if (theme === 'dark') {
      if (label) label.textContent = 'Light Mode';
      toggleBtn.innerHTML = '<i data-lucide="sun"></i> <span id="themeLabel">Light Mode</span>';
    } else {
      if (label) label.textContent = 'Dark Mode';
      toggleBtn.innerHTML = '<i data-lucide="moon"></i> <span id="themeLabel">Dark Mode</span>';
    }
    if (typeof lucide !== 'undefined') {
      lucide.createIcons();
    }
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const initial = saved ? saved : getSystemTheme();
    setTheme(initial);

    const toggleBtn = document.getElementById('themeToggleBtn');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme') || 'light';
        const next = current === 'dark' ? 'light' : 'dark';
        setTheme(next);
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTheme);
  } else {
    initTheme();
  }
})();
