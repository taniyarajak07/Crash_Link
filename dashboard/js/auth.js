// CrashLink Authentication & Session Guard
const AuthService = {
  getUser() {
    try {
      const data = localStorage.getItem('crashlink_user');
      return data ? JSON.parse(data) : null;
    } catch (e) {
      return null;
    }
  },

  requireAuth() {
    const user = this.getUser();
    if (!user) {
      window.location.href = 'login.html';
      return null;
    }
    return user;
  },

  logout() {
    localStorage.removeItem('crashlink_user');
    window.location.href = 'login.html';
  },

  initHeaderProfile() {
    const user = this.getUser();
    if (!user) return;

    const userBadgeEl = document.getElementById('userRoleBadge');
    if (userBadgeEl) {
      userBadgeEl.textContent = `${user.name} (${user.role})`;
    }

    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', () => {
        if (confirm('Are you sure you want to log out of CrashLink?')) {
          this.logout();
        }
      });
    }
  }
};
