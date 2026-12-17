// CrashLink Voice Warnings Service (Web Speech API)
const VoiceService = {
  VOICE_MUTE_KEY: 'crashlink_voice_muted',
  VOICE_LANG_KEY: 'crashlink_voice_lang',

  isMuted() {
    return localStorage.getItem(this.VOICE_MUTE_KEY) === 'true';
  },

  setMuted(muted) {
    localStorage.setItem(this.VOICE_MUTE_KEY, muted);
    this.updateUI();
  },

  getLang() {
    return localStorage.getItem(this.VOICE_LANG_KEY) || 'en-US';
  },

  setLang(lang) {
    localStorage.setItem(this.VOICE_LANG_KEY, lang);
  },

  speak(text) {
    if (this.isMuted()) return;
    if (!('speechSynthesis' in window)) {
      console.warn('Web Speech API not supported in this browser.');
      return;
    }

    try {
      window.speechSynthesis.cancel(); // Stop ongoing speech
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = this.getLang();
      utterance.rate = 1.0;
      utterance.pitch = 1.0;
      window.speechSynthesis.speak(utterance);
    } catch (e) {
      console.error('Speech synthesis error:', e);
    }
  },

  initUI() {
    const muteBtn = document.getElementById('voiceMuteBtn');
    const langSelect = document.getElementById('voiceLangSelect');

    if (muteBtn) {
      muteBtn.addEventListener('click', () => {
        const nextMuted = !this.isMuted();
        this.setMuted(nextMuted);
      });
    }

    if (langSelect) {
      langSelect.value = this.getLang();
      langSelect.addEventListener('change', (e) => {
        this.setLang(e.target.value);
        this.speak('Voice language updated.');
      });
    }

    this.updateUI();
  },

  updateUI() {
    const muteBtn = document.getElementById('voiceMuteBtn');
    if (!muteBtn) return;

    if (this.isMuted()) {
      muteBtn.innerHTML = '<i data-lucide="volume-x"></i> <span>Muted</span>';
      muteBtn.classList.add('btn-outline-danger');
    } else {
      muteBtn.innerHTML = '<i data-lucide="volume-2"></i> <span>Voice Active</span>';
      muteBtn.classList.remove('btn-outline-danger');
    }
    if (typeof lucide !== 'undefined') {
      lucide.createIcons();
    }
  }
};
