// AIME 2.0: tests for the 2.0 fixes.
import assert from 'node:assert/strict'
import fs from 'node:fs'
const { readOnlyJob } = await import('../src/guard.mjs')
const { commandBlocked, unfilledPlaceholder } = await import('../src/commandpolicy.mjs')
const { parseHfModels, hfSearchTerms, hfRepoId, rowsFromCatalog } = await import('../src/discover.mjs')

// chat (scratch) jobs can write; read-only only when asked
assert.equal(readOnlyJob('scratch', undefined), false)
assert.equal(readOnlyJob('', undefined), false)
assert.equal(readOnlyJob('demo', true), true)

// unfilled placeholders are refused, real commands are not
for (const c of ['cd <project-dir>', 'git clone <repo-url>', 'cat <file>', 'cd ""', 'npm install {{package}}', 'export KEY=YOUR_API_KEY'])
  assert.equal(commandBlocked(c), 'unfilled placeholder', c)
for (const c of ['cd "my project"', 'ls -la', 'echo "<div>hi</div>" > index.html', 'python3 app.py', 'npm install express', 'git clone https://github.com/a/b'])
  assert.equal(commandBlocked(c), '', c)
assert.equal(unfilledPlaceholder('sort < input.txt'), false)

// Hugging Face: search results without siblings (the plain search API) are kept when tagged gguf
const plain = parseHfModels([
  { id: 'unsloth/Inkling-2-Mini-GGUF', tags: ['gguf', 'moe'], pipeline_tag: 'image-text-to-text' },
  { id: 'unsloth/Qwen4-35B-A3B-GGUF', tags: ['gguf', 'qwen'] },
  { id: 'org/not-gguf', siblings: [{ rfilename: 'readme.md' }] },
])
assert.deepEqual(plain.map(e => e.name), ['unsloth/Inkling-2-Mini-GGUF', 'unsloth/Qwen4-35B-A3B-GGUF'])
assert.deepEqual(hfSearchTerms('qwen 4'), ['qwen 4', 'qwen4'])
assert.equal(hfRepoId('unsloth/Inkling-2-Mini-GGUF'), 'unsloth/Inkling-2-Mini-GGUF')
assert.equal(hfRepoId('hf.co/unsloth/Qwen4-35B-A3B-GGUF:Q4_K_M'), 'unsloth/Qwen4-35B-A3B-GGUF')
assert.equal(hfRepoId('qwen 4'), '')
// typed names find them, "qwen 4" matches qwen4, unrelated rows stay out
const byName = q => rowsFromCatalog([...plain, { name: 'molmo3', tags: ['vision'], sizes: [['7b', 7, 4.5]] }], { query: q }).map(r => r.model)
assert.deepEqual(byName('unsloth/Inkling-2-Mini-GGUF'), ['unsloth/Inkling-2-Mini-GGUF'])
assert.deepEqual(byName('Qwen4-35B-A3B-GGUF'), ['unsloth/Qwen4-35B-A3B-GGUF'])
assert.deepEqual(byName('qwen 4'), ['unsloth/Qwen4-35B-A3B-GGUF'])
assert.deepEqual(byName('inkling 2 mini'), ['unsloth/Inkling-2-Mini-GGUF'])

// the X API code is gone
assert.equal(fs.existsSync(new URL('../src/x', import.meta.url)), false)
assert.equal(fs.existsSync(new URL('../src/xgate.mjs', import.meta.url)), false)
const pkg = JSON.parse(fs.readFileSync(new URL('../package.json', import.meta.url)))
assert.equal(pkg.version, '2.0.3')
console.log('PASS aime 2.0 (node)')
