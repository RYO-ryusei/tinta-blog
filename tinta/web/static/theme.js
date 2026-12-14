(() => {
  const sidebar = document.querySelector('[data-sidebar]');
  const overlay = document.querySelector('[data-overlay]');
  const toggleSidebar = () => {
    if (!sidebar || !overlay) return;
    sidebar.classList.toggle('open');
    overlay.classList.toggle('show');
  };
  document.querySelector('[data-toggle-sidebar]')?.addEventListener('click', toggleSidebar);
  overlay?.addEventListener('click', toggleSidebar);
  document.querySelector('[data-toggle-theme]')?.addEventListener('click', () => {
    const root = document.documentElement;
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    localStorage.setItem('tinta-theme', next);
  });
  const saved = localStorage.getItem('tinta-theme');
  if (saved) document.documentElement.setAttribute('data-theme', saved);
})();
