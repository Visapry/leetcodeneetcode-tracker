import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';

// Usage: node build.mjs [backend-url]   (or BACKEND_URL=https://api.example.org npm run build)
// The URL becomes the default backend and its host is added to @connect. Secrets (the API key) are never baked in.
const backend = (process.argv[2] || process.env.BACKEND_URL || 'http://localhost:8000').replace(/\/+$/, '');
const backendHost = new URL(backend).hostname;
const connects = [...new Set(['localhost', '127.0.0.1', backendHost])].map((h) => `// @connect      ${h}`).join('\n');

const header = `// ==UserScript==
// @name         LeetCode + NeetCode Revision Tracker
// @namespace    leetcode-tracker
// @version      0.2.0
// @description  Logs accepted LeetCode / NeetCode solves with active time to your tracker backend
// @match        https://leetcode.com/*
// @match        https://neetcode.io/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_xmlhttpRequest
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
${connects}
// @run-at       document-start
// ==/UserScript==
`;
await build({ entryPoints: ['src/main.js'], bundle: true, format: 'iife', outfile: '.bundle.tmp.js', logLevel: 'warning',
  define: { __DEFAULT_BACKEND__: JSON.stringify(backend) } });
writeFileSync('leetcode-tracker.user.js', header + '\n' + readFileSync('.bundle.tmp.js', 'utf8'));
console.log(`built leetcode-tracker.user.js (default backend ${backend})`);
