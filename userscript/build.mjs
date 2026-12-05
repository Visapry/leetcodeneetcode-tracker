import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';

const header = `// ==UserScript==
// @name         LeetCode + NeetCode Revision Tracker
// @namespace    leetcode-tracker
// @version      0.1.0
// @description  Logs accepted LeetCode / NeetCode solves with active time to a local backend
// @match        https://leetcode.com/*
// @match        https://neetcode.io/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_xmlhttpRequest
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @connect      localhost
// @connect      127.0.0.1
// @run-at       document-start
// ==/UserScript==
`;
await build({ entryPoints: ['src/main.js'], bundle: true, format: 'iife', outfile: '.bundle.tmp.js', logLevel: 'warning' });
writeFileSync('leetcode-tracker.user.js', header + '\n' + readFileSync('.bundle.tmp.js', 'utf8'));
console.log('built leetcode-tracker.user.js');
