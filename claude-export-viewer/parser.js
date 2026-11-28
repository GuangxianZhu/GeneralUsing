/* Claude 导出数据解析：读 zip / json，整理成统一结构。浏览器和 Node 都能用。 */
(function (root) {
  'use strict';

  // ---------- ZIP ----------
  function u16(v, o) { return v.getUint16(o, true); }
  function u32(v, o) { return v.getUint32(o, true); }
  function u64(v, o) { return u32(v, o) + u32(v, o + 4) * 4294967296; }

  async function sliceBuf(blob, start, end) {
    return new Uint8Array(await blob.slice(start, end).arrayBuffer());
  }

  // 列出 zip 里的文件（只读文件尾部的中央目录，不把整个 zip 读进内存）
  async function listZip(blob) {
    const size = blob.size;
    const tailLen = Math.min(size, 65557 + 20);
    const tail = await sliceBuf(blob, size - tailLen, size);
    const tv = new DataView(tail.buffer);
    let eocd = -1;
    for (let i = tail.length - 22; i >= 0; i--) {
      if (u32(tv, i) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) throw new Error('不是有效的 zip 文件');
    let count = u16(tv, eocd + 10);
    let cdSize = u32(tv, eocd + 12);
    let cdOff = u32(tv, eocd + 16);
    // ZIP64
    if (eocd >= 20 && u32(tv, eocd - 20) === 0x07064b50) {
      const z64Off = u64(tv, eocd - 20 + 8);
      const z = await sliceBuf(blob, z64Off, z64Off + 56);
      const zv = new DataView(z.buffer);
      if (u32(zv, 0) === 0x06064b50) {
        count = u64(zv, 32);
        cdSize = u64(zv, 40);
        cdOff = u64(zv, 48);
      }
    }
    const cd = await sliceBuf(blob, cdOff, cdOff + cdSize);
    const cv = new DataView(cd.buffer);
    const dec = new TextDecoder('utf-8');
    const entries = [];
    let p = 0;
    for (let n = 0; n < count && p + 46 <= cd.length; n++) {
      if (u32(cv, p) !== 0x02014b50) break;
      const method = u16(cv, p + 10);
      let csize = u32(cv, p + 20);
      let usize = u32(cv, p + 24);
      const nameLen = u16(cv, p + 28);
      const extraLen = u16(cv, p + 30);
      const commentLen = u16(cv, p + 32);
      let localOff = u32(cv, p + 42);
      const name = dec.decode(cd.subarray(p + 46, p + 46 + nameLen));
      // ZIP64 扩展字段
      let e = p + 46 + nameLen;
      const eEnd = e + extraLen;
      while (e + 4 <= eEnd) {
        const id = u16(cv, e), len = u16(cv, e + 2);
        if (id === 0x0001) {
          let q = e + 4;
          if (usize === 0xffffffff) { usize = u64(cv, q); q += 8; }
          if (csize === 0xffffffff) { csize = u64(cv, q); q += 8; }
          if (localOff === 0xffffffff) { localOff = u64(cv, q); q += 8; }
        }
        e += 4 + len;
      }
      entries.push({ name, method, csize, usize, localOff });
      p = eEnd + commentLen;
    }
    return entries;
  }

  async function readZipEntry(blob, entry) {
    const lh = await sliceBuf(blob, entry.localOff, entry.localOff + 30);
    const lv = new DataView(lh.buffer);
    if (u32(lv, 0) !== 0x04034b50) throw new Error('zip 内部结构损坏: ' + entry.name);
    const start = entry.localOff + 30 + u16(lv, 26) + u16(lv, 28);
    const part = blob.slice(start, start + entry.csize);
    if (entry.method === 0) return await part.text();
    if (entry.method === 8) {
      if (typeof DecompressionStream === 'undefined') {
        throw new Error('这个浏览器不支持解压 zip，请先解压，再选里面的 conversations.json');
      }
      const stream = part.stream().pipeThrough(new DecompressionStream('deflate-raw'));
      return await new Response(stream).text();
    }
    throw new Error('不支持的压缩方式 ' + entry.method + ': ' + entry.name);
  }

  // ---------- 整理 ----------
  function str(v) { return typeof v === 'string' ? v : (v == null ? '' : String(v)); }

  function resultText(content) {
    if (typeof content === 'string') return content;
    if (!Array.isArray(content)) return content == null ? '' : JSON.stringify(content, null, 2);
    return content.map(function (c) {
      if (c == null) return '';
      if (typeof c === 'string') return c;
      if (c.type === 'text') return str(c.text);
      if (c.type === 'knowledge' || c.title || c.url) {
        return [c.title, c.url, c.text].filter(Boolean).join('\n');
      }
      if (c.type === 'image') return '[图片]';
      return JSON.stringify(c, null, 2);
    }).filter(Boolean).join('\n\n');
  }

  function normBlock(b) {
    if (!b || typeof b !== 'object') return null;
    switch (b.type) {
      case 'text': return { kind: 'text', text: str(b.text) };
      case 'thinking': return { kind: 'thinking', text: str(b.thinking || b.text) };
      case 'tool_use': return { kind: 'tool_use', name: str(b.name), input: b.input == null ? {} : b.input };
      case 'tool_result': return { kind: 'tool_result', name: str(b.name), text: resultText(b.content), isError: !!b.is_error };
      case 'voice_note': return { kind: 'text', text: str(b.text || b.transcript || b.title) };
      default: {
        const raw = Object.assign({}, b);
        delete raw.start_timestamp; delete raw.stop_timestamp;
        return { kind: 'other', type: str(b.type || 'unknown'), raw: raw };
      }
    }
  }

  function normMessage(m) {
    const role = m.sender === 'human' || m.role === 'user' ? 'human' : 'assistant';
    let blocks = Array.isArray(m.content) ? m.content.map(normBlock).filter(Boolean) : [];
    blocks = blocks.filter(function (b) { return !(b.kind === 'text' && !b.text.trim()); });
    if (!blocks.length && str(m.text).trim()) blocks = [{ kind: 'text', text: str(m.text) }];
    const attachments = (m.attachments || []).map(function (a) {
      return { name: str(a.file_name || a.name), size: a.file_size || 0, content: str(a.extracted_content) };
    });
    const files = (m.files || m.files_v2 || []).map(function (f) { return str(f.file_name || f.name); }).filter(Boolean);
    return {
      id: str(m.uuid),
      role: role,
      time: str(m.created_at),
      blocks: blocks,
      attachments: attachments,
      files: files
    };
  }

  function normConversation(c) {
    const msgs = Array.isArray(c.chat_messages) ? c.chat_messages : (Array.isArray(c.messages) ? c.messages : []);
    return {
      id: str(c.uuid || c.id),
      title: str(c.name || c.title).trim() || '(无标题)',
      summary: str(c.summary),
      created: str(c.created_at),
      updated: str(c.updated_at || c.created_at),
      messages: msgs.map(normMessage)
    };
  }

  function normProject(p) {
    return {
      id: str(p.uuid),
      name: str(p.name).trim() || '(无名项目)',
      description: str(p.description),
      instructions: str(p.prompt_template),
      created: str(p.created_at),
      updated: str(p.updated_at || p.created_at),
      docs: (p.docs || []).map(function (d) { return { name: str(d.filename || d.name), content: str(d.content) }; })
    };
  }

  function emptyData() { return { conversations: [], projects: [], memories: [], unknown: [] }; }

  // 合并多次导入（按 id 去重；更新时间较新的优先，时间相同时消息多的优先）
  function merge(target, add) {
    function better(x, old) {
      if (!old) return true;
      const tx = str(x.updated), to = str(old.updated);
      if (tx !== to) return tx > to;
      const nx = x.messages ? x.messages.length : (x.docs ? x.docs.length : 0);
      const no = old.messages ? old.messages.length : (old.docs ? old.docs.length : 0);
      return nx > no;
    }
    function mergeList(key) {
      const map = new Map();
      let anon = 0;
      target[key].concat(add[key]).forEach(function (x) {
        const k = x.id || ('anon' + (anon++));
        if (better(x, map.get(k))) map.set(k, x);
      });
      target[key] = Array.from(map.values());
    }
    mergeList('conversations');
    mergeList('projects');
    add.memories.forEach(function (m) { if (target.memories.indexOf(m) < 0) target.memories.push(m); });
    target.unknown = (target.unknown || []).concat(add.unknown || []);
    target.conversations.sort(function (a, b) { return a.updated < b.updated ? 1 : a.updated > b.updated ? -1 : 0; });
    return target;
  }

  // ---------- 识别各种数据 ----------
  function isObj(v) { return v && typeof v === 'object' && !Array.isArray(v); }
  function isConv(o) { return isObj(o) && Array.isArray(o.chat_messages); }
  function isProject(o) { return isObj(o) && (Array.isArray(o.docs) || 'prompt_template' in o) && !('chat_messages' in o); }
  function isMemory(o) { return isObj(o) && ('conversations_memory' in o || 'project_memories' in o); }
  // Claude Code 会话记录（jsonl 的一行）
  function isCodeLine(o) { return isObj(o) && isObj(o.message) && (o.message.role === 'user' || o.message.role === 'assistant'); }

  function memoryTexts(m) {
    const out = [];
    if (m.conversations_memory) out.push('【全局记忆】\n' + str(m.conversations_memory));
    const pm = m.project_memories;
    if (isObj(pm)) Object.keys(pm).forEach(function (k) { out.push('【项目记忆 ' + k + '】\n' + str(pm[k])); });
    return out;
  }

  // 认不出结构的记忆数据：把里面的长文本都取出来
  function looseTexts(v, out, key) {
    if (typeof v === 'string') { if (v.trim() && !/(^|_)(id|uuid|type|kind|status|created_at|updated_at|timestamp|date|time)$/i.test(key || '')) out.push(v); return out; }
    if (Array.isArray(v)) { v.forEach(function (x) { looseTexts(x, out, key); }); return out; }
    if (isObj(v)) Object.keys(v).forEach(function (k) { looseTexts(v[k], out, k); });
    return out;
  }

  function blockText0(c) {
    if (typeof c === 'string') return c;
    if (Array.isArray(c)) {
      const t = c.find(function (b) { return b && b.type === 'text' && b.text; });
      return t ? t.text : '';
    }
    return '';
  }

  // 一组 Claude Code 记录行 → 一个对话
  function codeSession(lines, fileName) {
    const msgs = [];
    let title = '', first = '', last = '';
    lines.forEach(function (o, i) {
      if (o && o.type === 'summary' && o.summary && !title) title = str(o.summary);
      if (!isCodeLine(o)) return;
      const m = o.message;
      let content = typeof m.content === 'string' ? [{ type: 'text', text: m.content }] : (Array.isArray(m.content) ? m.content : []);
      const onlyResults = content.length && content.every(function (b) { return b && b.type === 'tool_result'; });
      const sender = m.role === 'user' && !onlyResults ? 'human' : 'assistant';
      const t = str(o.timestamp);
      if (t && (!first || t < first)) first = t;
      if (t && t > last) last = t;
      if (sender === 'human' && !title) {
        const tx = blockText0(content).replace(/\s+/g, ' ').trim();
        if (tx && tx.charAt(0) !== '<') title = tx.slice(0, 60);
      }
      msgs.push({ uuid: str(o.uuid || i), sender: sender, created_at: t, content: content });
    });
    if (!msgs.length) return null;
    const sid = str((lines.find(function (o) { return o && o.sessionId; }) || {}).sessionId) || fileName;
    return normConversation({
      uuid: 'code:' + sid, name: '[Code] ' + (title || fileName), created_at: first, updated_at: last || first, chat_messages: msgs
    });
  }

  // 把一个解析好的值分门别类放进 data，返回认出了几项
  function absorb(data, v, hint, fileName) {
    let n = 0;
    if (Array.isArray(v)) {
      if (v.some(isCodeLine)) {
        // 可能混有多个会话
        const groups = new Map();
        const def = (v.find(function (o) { return o && o.sessionId; }) || {}).sessionId || '_';
        v.forEach(function (o) { const k = (o && o.sessionId) || def; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(o); });
        groups.forEach(function (ls) { const c = codeSession(ls, fileName); if (c) { data.conversations.push(c); n++; } });
        return n;
      }
      v.forEach(function (x) { n += absorb(data, x, hint, fileName); });
      if (!n && hint === 'memories') { const t = looseTexts(v, []); if (t.length) { data.memories = data.memories.concat(t); n = t.length; } }
      return n;
    }
    if (!isObj(v)) return 0;
    if (isConv(v)) { data.conversations.push(normConversation(v)); return 1; }
    if (isProject(v)) { data.projects.push(normProject(v)); return 1; }
    if (isMemory(v)) { data.memories = data.memories.concat(memoryTexts(v)); return 1; }
    ['conversations', 'projects', 'memories', 'items', 'data'].forEach(function (k) {
      if (Array.isArray(v[k])) n += absorb(data, v[k], hint, fileName);
    });
    if (!n && hint === 'memories') { const t = looseTexts(v, []); if (t.length) { data.memories = data.memories.concat(t); n = t.length; } }
    return n;
  }

  function hintOf(name) {
    const s = (name || '').toLowerCase();
    if (s.indexOf('memor') >= 0) return 'memories';
    if (s.indexOf('project') >= 0) return 'projects';
    if (s.indexOf('code') >= 0) return 'code';
    if (s.indexOf('conversation') >= 0) return 'conversations';
    return '';
  }

  // 文本 → 值（json 或 jsonl）
  function parseText(text) {
    text = text.replace(/^﻿/, '');
    try { return JSON.parse(text); } catch (e) {
      const out = [];
      text.split(/\r?\n/).forEach(function (line) {
        line = line.trim();
        if (!line) return;
        try { out.push(JSON.parse(line)); } catch (e2) {}
      });
      if (!out.length) throw new Error('不是 JSON');
      return out;
    }
  }

  function absorbText(data, text, entryName, outerName) {
    let v;
    try { v = parseText(text); } catch (e) { data.unknown.push(entryName + '（无法解析）'); return 0; }
    const hint = hintOf(entryName) || hintOf(outerName);
    const base = entryName.split('/').pop().replace(/\.(json|jsonl|ndjson)$/i, '');
    const n = absorb(data, v, hint, base);
    if (!n) data.unknown.push((outerName ? outerName + ' › ' : '') + entryName);
    return n;
  }
  function absorbJson(data, json, fileName) { return absorb(data, json, hintOf(fileName), fileName) ? 'ok' : null; }

  const MAX_ENTRY = 450 * 1048576;

  // 读一个文件（zip / json / jsonl），返回整理好的数据
  async function parseFile(blob, fileName, onProgress) {
    const data = emptyData();
    const name = fileName || blob.name || '';
    const head = await sliceBuf(blob, 0, 4);
    const isZip = head[0] === 0x50 && head[1] === 0x4b && head[2] === 3 && head[3] === 4;
    if (isZip) {
      const entries = (await listZip(blob)).filter(function (e) {
        const n = e.name.toLowerCase();
        return /\.(json|jsonl|ndjson)$/.test(n) && n.indexOf('__macosx/') !== 0 && n.split('/').pop().charAt(0) !== '.';
      });
      for (let i = 0; i < entries.length; i++) {
        const e = entries[i];
        if (e.usize > MAX_ENTRY) { data.unknown.push(name + ' › ' + e.name + '（太大，跳过）'); continue; }
        if (onProgress) onProgress(name + '：读取 ' + (i + 1) + '/' + entries.length + ' ' + e.name);
        absorbText(data, await readZipEntry(blob, e), e.name, name);
      }
      if (!entries.length) data.unknown.push(name + '（里面没有 json）');
    } else {
      if (onProgress) onProgress('读取 ' + name);
      absorbText(data, await blob.text(), name, '');
    }
    return data;
  }

  const api = {
    listZip: listZip, readZipEntry: readZipEntry, parseFile: parseFile,
    normConversation: normConversation, emptyData: emptyData, merge: merge, absorbJson: absorbJson, absorbText: absorbText
  };
  root.ClaudeExport = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
