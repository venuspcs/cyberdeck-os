import assert from 'node:assert'; import { dshPatchYaml, isAdminTask, wrapTask } from '../src/dsh.mjs'
const proj = { name: 'p', skills: [] }, ep = { baseURL: 'http://x/v1', providerId: 'ollama' }
assert.match(dshPatchYaml(proj, ep, 'm', { noSubagents: true }), /id: tool-subagent\n  disabled: true/)
assert.doesNotMatch(dshPatchYaml(proj, ep, 'm', { noSubagents: false }), /tool-subagent/)
assert(isAdminTask('Run a security audit of the computer')); assert(!isAdminTask('add a password field to login.html')); assert(!isAdminTask('write a snake game'))
assert(!isAdminTask('fix the server crash')); assert(!isAdminTask('add a security check')); assert(!isAdminTask('write audit logging'))
assert.match(wrapTask('audit', proj, true), /Never run sudo/); assert.doesNotMatch(wrapTask('make x', proj, false), /Never run sudo/)
console.log('PASS safety (subagent disable, admin detection, no-sudo rules)')
const cat = await import('../src/catalog.mjs')
process.env.AIME_CATALOG_OFFLINE = '1'; assert.equal((await cat.refresh({})).online, false)
const html = `<ul><li class="x"><a href="/library/newcoder"><h2 title="newcoder"></h2><span class="bg-indigo-50 px-2">tools</span><span class="bg-indigo-50 px-2">thinking</span><p class="mt-1 line-clamp-2 text">A 14B coding model.</p><span class="bg-[#ddf4ff] px-2">14b</span><span class="bg-[#ddf4ff] px-2">30b</span></a><span title="Updated October 13, 2026">1mo</span></li></ul>`
const [e] = cat.parseLibraryHtml(html); assert.equal(e.name, 'newcoder'); assert.deepEqual(e.sizes.map(x => x[0]), ['14b', '30b']); assert(e.tags.includes('code') && e.tags.includes('tools') && e.tags.includes('reason')); assert.equal(e.updated, '2026-10-13')
const mem = { ramAvailGB: 12, ramTotalGB: 23, vramFreeGB: 0, reclaimGB: 0 }
const sug = cat.suggest({ cls: { type: 'code' }, installed: [{ model: 'qwen2.5-coder:7b' }], nodes: [{ node: 'a', nodeMem: mem, maxParamsB: 8 }, { node: 'b', nodeMem: { ramAvailGB: 40, ramTotalGB: 64, vramFreeGB: 20, reclaimGB: 0 } }], cfg: {}, bestStrength: 3.38 })
assert(sug.length && sug[0].fits.find(f => f.node === 'a').ok === false && sug[0].fits.find(f => f.node === 'b').ok === true, 'suggestions are marked fits / does not fit per node')
assert(!cat.suggest({ cls: { type: 'code' }, installed: [], nodes: [{ node: 'a', nodeMem: mem }], cfg: {}, excluded: () => true, bestStrength: 0 }).length, 'excluded models are never suggested')
console.log('PASS catalog (offline skip, library parser, fits per node, exclusions)')
