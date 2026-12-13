'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { ChatService, DEFAULT_PROMPT, DEFAULT_PROMPT_JA, buildCompletionsUrl } = require('./app/chat-service.cjs');
const { isValidBaseUrl } = require('./app/chat-config-store.cjs');
const { classify, forgetAll, applyOperations, makeBatch } = require('./app/auto-memory.cjs');

function mockSecrets(available = true) {
  return {
    isEncryptionAvailable: () => available,
    encryptString: s => Buffer.from('ENC:' + s, 'utf8'),
    decryptString: buf => {
      const str = buf.toString('utf8');
      if (!str.startsWith('ENC:')) throw new Error('BAD_CIPHER');
      return str.slice(4);
    }
  };
}

function makeTempDir() {
  fs.mkdirSync(path.resolve('work'), { recursive: true });
  const root = fs.mkdtempSync(path.resolve('work/chat-service-test-'));
  return {
    root,
    close() {
      assert(root.startsWith(path.resolve('work') + path.sep));
      fs.rmSync(root, { recursive: true, force: true });
    }
  };
}

function sseResponse(chunks, finishReason = 'stop') {
  const enc = new TextEncoder();
  const lines = chunks.map(c => `data: ${JSON.stringify({ choices: [{ delta: { content: c } }] })}\n\n`);
  lines.push(`data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: finishReason }] })}\n\n`);
  lines.push('data: [DONE]\n\n');
  let i = 0;
  return {
    ok: true,
    status: 200,
    body: {
      getReader() {
        return {
          async read() {
            if (i >= lines.length) return { done: true };
            return { done: false, value: enc.encode(lines[i++]) };
          },
          async cancel() {},
          releaseLock() {}
        };
      }
    }
  };
}

test('URL validation and presets support https and localhost while rejecting insecure remote http', () => {
  assert.equal(isValidBaseUrl('https://api.openai.com/v1'), true);
  assert.equal(isValidBaseUrl('http://127.0.0.1:11434/v1'), true);
  assert.equal(isValidBaseUrl('http://localhost:8080/v1'), true);
  assert.equal(isValidBaseUrl('http://example.com/v1'), false);
  assert.equal(isValidBaseUrl('file:///etc/passwd'), false);
  assert.equal(buildCompletionsUrl('https://api.openai.com/v1/'), 'https://api.openai.com/v1/chat/completions');
  assert.equal(buildCompletionsUrl('https://api.deepseek.com/chat/completions'), 'https://api.deepseek.com/chat/completions');
});

test('ChatService encrypts keys, prevents stale conflicts, streams replies, and injects time + memory', async () => {
  const tmp = makeTempDir();
  try {
    const requests = [];
    const svc = new ChatService({
      dir: tmp.root,
      secrets: mockSecrets(true),
      getLang: () => 'zh-CN',
      now: () => new Date(2026, 9, 1, 20, 15),
      memoryOptions: { batchTurns: 99, idleMs: 600000 },
      fetchImpl: async (url, init) => {
        requests.push({ url, headers: init.headers, body: JSON.parse(init.body) });
        return sseResponse(['哼，', '才不是在等你呢。']);
      }
    });

    assert.equal(svc.snapshot().hasKey, false);
    assert.equal(svc.snapshot().prompt, DEFAULT_PROMPT);
    assert.throws(() => svc.save({ baseUrl: 'http://evil.example.com/v1' }), /地址/);

    const saved = svc.save({
      provider: 'openai',
      apiKey: 'fake-key-123',
      memory: '用户叫阿明。',
      revision: svc.snapshot().revision
    });
    assert.equal(saved.hasKey, true);
    assert.equal(saved.readyToChat, true);
    assert(!JSON.stringify(saved).includes('fake-key-123'));

    assert.throws(() => svc.save({ prompt: '新设定', revision: 'stale-revision' }), /其他窗口/);

    const deltas = [];
    const res = await svc.send('晚上好呀', (delta, full) => deltas.push({ delta, full }));
    assert.equal(deltas.length, 2);
    assert.equal(res.messages.at(-1).content, '哼，才不是在等你呢。');
    assert.equal(requests.length, 1);
    assert.equal(requests[0].url, 'https://api.openai.com/v1/chat/completions');
    assert.equal(requests[0].headers.Authorization, 'Bearer fake-key-123');
    assert.equal(requests[0].body.thinking, undefined);
    const sys = requests[0].body.messages[0].content;
    assert(sys.includes('2026年10月1日'));
    assert(sys.includes('今天是国庆节'));
    assert(sys.includes('用户叫阿明。'));

    const clearedKey = svc.save({ clearKey: true, revision: res.revision });
    assert.equal(clearedKey.hasKey, false);
    svc.dispose();
  } finally {
    tmp.close();
  }
});

test('Localhost custom endpoint works without API key and DeepSeek preset disables thinking', async () => {
  const tmp = makeTempDir();
  try {
    const requests = [];
    const svc = new ChatService({
      dir: tmp.root,
      secrets: mockSecrets(true),
      getLang: () => 'ja',
      memoryOptions: { batchTurns: 99, idleMs: 600000 },
      fetchImpl: async (url, init) => {
        requests.push({ url, headers: init.headers, body: JSON.parse(init.body) });
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({ choices: [{ message: { content: 'ローカルでも動くわよ。' }, finish_reason: 'stop' }] })
        };
      }
    });

    assert.equal(svc.snapshot().prompt, DEFAULT_PROMPT_JA);
    svc.save({ provider: 'custom', baseUrl: 'http://127.0.0.1:11434/v1', model: 'qwen2.5' });
    assert.equal(svc.snapshot().readyToChat, true);

    const r1 = await svc.send('こんにちは');
    assert.equal(r1.messages.at(-1).content, 'ローカルでも動くわよ。');
    assert.equal(requests[0].headers.Authorization, undefined);

    svc.save({ provider: 'deepseek', apiKey: 'sk-deepseek-fake', revision: r1.revision });
    await svc.send('テスト');
    assert.deepEqual(requests[1].body.thinking, { type: 'disabled' });
    svc.dispose();
  } finally {
    tmp.close();
  }
});

test('AutoMemory filters private data, handles forgetAll, parses fenced JSON, and falls back on 400', async () => {
  const tmp = makeTempDir();
  try {
    let calls = 0;
    const svc = new ChatService({
      dir: tmp.root,
      secrets: mockSecrets(true),
      memoryOptions: { priorityMs: 5, debounceMs: 5, idleMs: 5 },
      fetchImpl: async (_url, init) => {
        const body = JSON.parse(init.body);
        calls++;
        if (calls === 1) {
          return { ok: false, status: 400 };
        }
        assert.equal(body.response_format, undefined);
        return {
          ok: true,
          status: 200,
          json: async () => ({
            choices: [{
              finish_reason: 'stop',
              message: {
                content: '```json\n{"add":[{"text":"用户平时喜欢喝乌龙茶。","evidence":"记住我喜欢喝乌龙茶"}],"remove":[]}\n```'
              }
            }]
          })
        };
      }
    });

    svc.save({ provider: 'custom', baseUrl: 'http://localhost:11434/v1', model: 'local-test' });
    svc.persist(d => ({
      ...d,
      memorySequence: 2,
      memoryCursor: 0,
      messages: [
        { role: 'user', content: '我的密码是 123456', memorySeq: 1, memoryNoAdd: true },
        { role: 'user', content: '记住我喜欢喝乌龙茶', memorySeq: 2 }
      ]
    }));

    assert.equal(classify('我的密码是 123456').private, true);
    assert.equal(forgetAll('忘掉所有记忆'), true);
    const batch = makeBatch(svc.data);
    assert.equal(batch.sources.length, 1);

    const updated = await svc.memoryWorker.run();
    assert.equal(updated, true);
    assert.equal(calls, 2);
    assert.equal(svc.snapshot().memory, '用户平时喜欢喝乌龙茶。');

    const cleaned = applyOperations(svc.snapshot().memory, {
      add: [],
      remove: [{ text: '用户平时喜欢喝乌龙茶。', evidence: '别记我喜欢喝乌龙茶了' }]
    }, [{ text: '别记我喜欢喝乌龙茶了', allowAdd: false }]);
    assert.equal(cleaned, '');

    svc.dispose();
  } finally {
    tmp.close();
  }
});
