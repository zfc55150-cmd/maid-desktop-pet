'use strict';
(async () => {
  let state = null, sending = false, appliedLang = '', lastSize = '', measureRaf = null;
  const el = id => document.getElementById(id);
  const input = el('chat-input'), sendBtn = el('chat-send'), errEl = el('chat-error');
  const lang = () => state?.resolvedLanguage === 'ja' ? 'ja' : 'zh-CN';
  const tr = (key, vars) => window.GptNiangI18n ? GptNiangI18n.t(lang(), key, vars) : key;

  function applyLocale(next) {
    state = next;
    const l = lang();
    if (l !== appliedLang) {
      appliedLang = l;
      if (window.GptNiangI18n) GptNiangI18n.applyDomTranslations(document, l);
      document.title = tr('chat.title');
    }
  }

  function measure() {
    if (measureRaf !== null) return;
    measureRaf = requestAnimationFrame(() => {
      measureRaf = null;
      const card = document.querySelector('.chat-card');
      const rect = card.getBoundingClientRect();
      const width = Math.ceil(rect.width + 20);
      const height = Math.ceil(rect.height + 20);
      const key = width + ',' + height;
      if (key !== lastSize) {
        lastSize = key;
        window.product.command({ kind: 'chat-input-size', width, height }).catch(() => {});
      }
    });
  }

  function autoGrow() {
    input.style.height = 'auto';
    input.style.height = Math.min(160, Math.max(66, input.scrollHeight)) + 'px';
    measure();
  }

  async function submit() {
    if (sending) return;
    const text = input.value.trim();
    if (!text) return;
    sending = true;
    sendBtn.disabled = true;
    errEl.textContent = '';
    try {
      const res = await window.product.command({ kind: 'chat-send', text });
      if (res?.error) {
        errEl.textContent = res.message || tr('panel.notice.saveFailed');
        sending = false;
        sendBtn.disabled = false;
        measure();
      } else {
        input.value = '';
        autoGrow();
      }
    } catch {
      errEl.textContent = tr('panel.notice.saveCatch');
      sending = false;
      sendBtn.disabled = false;
      measure();
    }
  }

  function closeWithDraft() {
    window.product.command({ kind: 'chat-close', draft: input.value }).catch(() => {});
  }

  input.addEventListener('input', () => {
    errEl.textContent = '';
    autoGrow();
    window.product.command({ kind: 'chat-draft-save', draft: input.value }).catch(() => {});
  });
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      void submit();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      closeWithDraft();
    }
  });
  sendBtn.addEventListener('click', () => void submit());
  el('chat-close').addEventListener('click', closeWithDraft);
  el('chat-settings').addEventListener('click', () => {
    window.product.command({ kind: 'chat-open-settings', draft: input.value }).catch(() => {});
  });

  window.product.onState(next => { applyLocale(next); });
  window.product.onNotice(msg => {
    if (msg?.kind === 'open') {
      sending = false;
      sendBtn.disabled = false;
      errEl.textContent = '';
      if (typeof msg.draft === 'string') input.value = msg.draft;
      autoGrow();
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
    }
  });

  applyLocale(await window.product.snapshot());
  const draftRes = await window.product.command({ kind: 'chat-draft-read' });
  if (typeof draftRes?.draft === 'string') input.value = draftRes.draft;
  autoGrow();
  new ResizeObserver(measure).observe(document.querySelector('.chat-card'));
  requestAnimationFrame(() => {
    measure();
    input.focus();
    window.product.command({ kind: 'chat-input-ready' }).catch(() => {});
  });
})();
