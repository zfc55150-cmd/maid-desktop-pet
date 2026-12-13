'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

function isLocalHostname(hostname) {
  const lower = String(hostname || '').toLowerCase();
  return lower === 'localhost' || lower === '127.0.0.1' || lower === '::1' || lower === '[::1]';
}

function isLocalBaseUrl(value) {
  if (typeof value !== 'string' || !value.trim()) return false;
  try {
    const parsed = new URL(value.trim());
    return (parsed.protocol === 'http:' || parsed.protocol === 'https:') && isLocalHostname(parsed.hostname);
  } catch {
    return false;
  }
}

function isValidBaseUrl(value) {
  if (typeof value !== 'string') return false;
  const trimmed = value.trim();
  if (!trimmed) return true;
  if (trimmed.length > 300) return false;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === 'https:') return Boolean(parsed.hostname);
    if (parsed.protocol === 'http:') return isLocalHostname(parsed.hostname);
    return false;
  } catch {
    return false;
  }
}

const MESSAGES = {
  'zh-CN': {
    unavailable: '暂时无法读取已保存的聊天配置。请稍后重新打开或点“重新读取”，无需重新填写密钥。',
    corrupt: '聊天配置内容损坏，已停止保存以保护原文件和备份。请联系修复，不要重新填写覆盖。',
    tooLarge: '聊天配置文件过大（超过 8 MB），已停止加载以保护内存，请清理或重置该文件。',
    saving: '聊天配置正在保存，请稍后重试。',
    savingKeep: '聊天配置正在保存，请稍后重试；原配置未被覆盖。',
    updated: '聊天配置已更新，本次未覆盖。请点“重新读取”后再试。',
    writeFailed: '聊天配置未能保存，原文件和备份已保留。请检查磁盘空间及目录权限后重试。',
    lockInvalid: '聊天配置保存保护路径异常，已停止写入。'
  },
  ja: {
    unavailable: '保存されたチャット設定を読み込めませんでした。後ほど開き直すか「再読み込み」を押してください（APIキーの再入力は不要です）。',
    corrupt: 'チャット設定の内容が破損しているため、元ファイルとバックアップを保護するため保存を停止しました。修復するまで上書きしないでください。',
    tooLarge: 'チャット設定ファイルが大きすぎる（8 MB 超）ため、メモリ保護のため読み込みを停止しました。ファイルを整理または初期化してください。',
    saving: 'チャット設定を保存中です。しばらくしてから再試行してください。',
    savingKeep: 'チャット設定を保存中です。元設定は上書きされていません。しばらくしてから再試行してください。',
    updated: 'チャット設定が他で更新されたため上書きしませんでした。「再読み込み」してからやり直してください。',
    writeFailed: 'チャット設定を保存できませんでした。元ファイルとバックアップは保持されています。空き容量と権限を確認してください。',
    lockInvalid: 'チャット設定の保存保護パスが異常なため書き込みを停止しました。'
  }
};

class ChatConfigStore {
  constructor({ dir, fsImpl = fs, requireExisting = false, allowFirstUse = false, getLang = null }) {
    this.fs = fsImpl;
    this.dir = dir;
    this.file = path.join(dir, 'chat.json');
    this.backup = this.file + '.bak';
    this.requireExisting = requireExisting;
    this.allowFirstUse = allowFirstUse;
    this.seenFile = false;
    this.getLang = typeof getLang === 'function' ? getLang : () => 'zh-CN';
  }
  msg(key) {
    const lang = this.getLang() === 'ja' ? 'ja' : 'zh-CN';
    return MESSAGES[lang][key] || MESSAGES['zh-CN'][key];
  }
  validate(data) {
    if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('invalid');
    if (this.requireExisting && (typeof data.prompt !== 'string' || !Array.isArray(data.messages))) throw new Error('invalid');
    if (data.provider !== undefined && !['openai', 'deepseek', 'custom'].includes(data.provider)) throw new Error('invalid');
    if (data.baseUrl !== undefined && !isValidBaseUrl(data.baseUrl)) throw new Error('invalid');
    if (data.model !== undefined && (typeof data.model !== 'string' || data.model.length > 120)) throw new Error('invalid');
    if (data.key !== undefined && (typeof data.key !== 'string' || data.key.length > 4096)) throw new Error('invalid');
    if (data.language !== undefined && !['auto', 'zh-CN', 'ja'].includes(data.language)) throw new Error('invalid');
    if (data.prompt !== undefined && (typeof data.prompt !== 'string' || data.prompt.length > 4000)) throw new Error('invalid');
    if (data.memory !== undefined && (typeof data.memory !== 'string' || data.memory.length > 6000)) throw new Error('invalid');
    if (data.autoMemoryEnabled !== undefined && typeof data.autoMemoryEnabled !== 'boolean') throw new Error('invalid');
    for (const key of ['memorySequence', 'memoryCursor', 'memoryEpoch']) {
      if (data[key] !== undefined && (!Number.isSafeInteger(data[key]) || data[key] < 0)) throw new Error('invalid');
    }
    if (data.memorySequence !== undefined && (data.memoryCursor || 0) > data.memorySequence) throw new Error('invalid');
    if (data.memoryUpdatedAt !== undefined && (typeof data.memoryUpdatedAt !== 'string' || data.memoryUpdatedAt.length > 64)) throw new Error('invalid');
    if (data.messages !== undefined && (!Array.isArray(data.messages) || data.messages.some(m => !m || !['user', 'assistant'].includes(m.role) || typeof m.content !== 'string'))) throw new Error('invalid');
    if (data.messages?.some(m => (m.memorySeq !== undefined && (!Number.isSafeInteger(m.memorySeq) || m.memorySeq <= 0 || m.memorySeq > (data.memorySequence || 0))) || (m.memoryNoAdd !== undefined && typeof m.memoryNoAdd !== 'boolean'))) throw new Error('invalid');
    return data;
  }
  read() {
    let raw;
    try {
      if (typeof this.fs.statSync === 'function') {
        const st = this.fs.statSync(this.file);
        if (st.size > 8 * 1024 * 1024) throw new Error('too_large');
      }
      raw = this.fs.readFileSync(this.file, 'utf8');
    } catch (error) {
      if (error.message === 'too_large') throw new Error(this.msg('tooLarge'));
      if (error.code === 'ENOENT' && !this.seenFile) {
        if (this.allowFirstUse) {
          try { this.fs.lstatSync(this.backup); }
          catch (backupError) { if (backupError.code === 'ENOENT') return { data: {}, raw: null, revision: null }; }
        } else if (!this.requireExisting) return { data: {}, raw: null, revision: null };
      }
      throw new Error(this.msg('unavailable'));
    }
    let data;
    try { data = this.validate(JSON.parse(raw)); }
    catch { throw new Error(this.msg('corrupt')); }
    this.seenFile = true;
    return { data, raw, revision: crypto.createHash('sha256').update(raw).digest('hex') };
  }
  update(change, { sanitizeBackup } = {}) {
    this.read();
    let lock;
    const lockPath = this.file + '.lock';
    try {
      this.fs.mkdirSync(this.dir, { recursive: true });
      try { lock = this.createLock(lockPath); }
      catch (error) {
        if (!['EEXIST', 'ENOTEMPTY', 'EPERM', 'EACCES'].includes(error.code) || !this.fs.existsSync(lockPath)) throw error;
        let owner, observed;
        try { observed = this.readLock(lockPath); owner = JSON.parse(observed.raw).pid; } catch {}
        if (Number.isInteger(owner) && owner > 0) {
          try { process.kill(owner, 0); } catch (probe) {
            if (probe.code === 'ESRCH') {
              if (this.readLock(lockPath).raw !== observed.raw) throw new Error(this.msg('saving'));
              this.removeLock(lockPath, observed);
              lock = this.createLock(lockPath);
            }
          }
        }
        if (lock === undefined) throw new Error(this.msg('savingKeep'));
      }
      const before = this.read();
      const next = this.validate(change(before.data, before.revision));
      const raw = JSON.stringify(next, null, 2);
      const check = () => { if (this.read().revision !== before.revision) throw new Error(this.msg('updated')); };
      check();
      if (before.raw !== null) {
        this.writeAtomic(this.backup, sanitizeBackup ? JSON.stringify(this.validate(sanitizeBackup(before.data)), null, 2) : before.raw);
      }
      check();
      this.writeAtomic(this.file, raw, check);
      return this.read();
    } catch (error) {
      if (error.code) throw new Error(this.msg('writeFailed'));
      throw error;
    } finally {
      if (lock !== undefined) {
        try {
          const current = this.readLock(lockPath);
          if (JSON.parse(current.raw).token === lock.token) this.removeLock(lockPath, current);
        } catch {}
      }
    }
  }
  createLock(lockPath) {
    const token = crypto.randomBytes(12).toString('hex');
    const temp = lockPath + '.owner-' + process.pid + '-' + token;
    try {
      this.fs.mkdirSync(temp);
      this.writeAtomic(path.join(temp, 'owner.json'), JSON.stringify({ pid: process.pid, token }));
      this.renameRetry(temp, lockPath, () => {
        if (this.fs.existsSync(lockPath)) throw Object.assign(new Error('locked'), { code: 'EEXIST' });
      });
      return { token };
    } finally {
      try { this.fs.unlinkSync(path.join(temp, 'owner.json')); } catch {}
      try { this.fs.rmdirSync(temp); } catch {}
    }
  }
  renameRetry(from, to, beforeRename = () => {}) {
    for (let i = 0; ; i++) {
      beforeRename();
      try { this.fs.renameSync(from, to); return; }
      catch (error) {
        if (i >= 8 || !['EPERM', 'EACCES'].includes(error.code)) throw error;
        Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 5 * (i + 1));
      }
    }
  }
  readLock(lockPath) {
    const item = this.fs.lstatSync(lockPath);
    if (item.isSymbolicLink()) throw new Error(this.msg('lockInvalid'));
    const directory = item.isDirectory();
    return { directory, raw: this.fs.readFileSync(directory ? path.join(lockPath, 'owner.json') : lockPath, 'utf8') };
  }
  removeLock(lockPath, lock) {
    if (lock.directory) {
      this.fs.unlinkSync(path.join(lockPath, 'owner.json'));
      this.fs.rmdirSync(lockPath);
    } else {
      this.fs.unlinkSync(lockPath);
    }
  }
  writeAtomic(file, raw, beforeRename = () => {}) {
    const temp = file + '.tmp-' + process.pid + '-' + crypto.randomBytes(6).toString('hex');
    let descriptor;
    try {
      descriptor = this.fs.openSync(temp, 'wx', 0o600);
      this.fs.writeFileSync(descriptor, raw, 'utf8');
      this.fs.fsyncSync(descriptor);
      this.fs.closeSync(descriptor);
      descriptor = undefined;
      this.renameRetry(temp, file, beforeRename);
    } finally {
      if (descriptor !== undefined) { try { this.fs.closeSync(descriptor); } catch {} }
      try { this.fs.unlinkSync(temp); } catch {}
    }
  }
}

module.exports = { ChatConfigStore, isValidBaseUrl, isLocalBaseUrl };
