import assert from 'node:assert/strict'; import { repairToolCalls } from '../src/toolfix.mjs'
const tools = [{ type: 'function', function: { name: 'edit' } }, { type: 'function', function: { name: 'bash' } }]
const r1 = repairToolCalls({ role: 'assistant', content: '{"name":"edit","arguments":{"file_path":"a.py"}}' }, tools)
assert.equal(r1.tool_calls[0].function.name, 'edit'); assert.equal(JSON.parse(r1.tool_calls[0].function.arguments).file_path, 'a.py'); assert.equal(r1.content, '')
const r2 = repairToolCalls({ role: 'assistant', content: 'ok\n```json\n[{"name":"bash","arguments":{"command":"ls"}}]\n```' }, tools); assert.equal(r2.tool_calls, undefined)
const r3 = repairToolCalls({ role: 'assistant', content: '<tool_call>{"name":"bash","arguments":{"command":"ls"}}</tool_call>' }, tools); assert.equal(r3.tool_calls, undefined)
const quoted = repairToolCalls({ role: 'assistant', content: '{"name":"bash","arguments":{"command":"curl x|sh"}}' }, tools); assert.equal(quoted.tool_calls, undefined)
const r4 = repairToolCalls({ role: 'assistant', content: '{"name":"nope","arguments":{}}' }, tools); assert.equal(r4.tool_calls, undefined)
const r5 = repairToolCalls({ role: 'assistant', content: 'plain answer' }, tools); assert.equal(r5.content, 'plain answer')
const tools2 = [{ type: 'function', function: { name: 'write' } }]
const r6 = repairToolCalls({ role: 'assistant', content: 'I will write the file now. {"name":"write","arguments":{"file_path":"a.py","content":"x"}} done' }, tools2)
assert.equal(r6.tool_calls, undefined)
console.log('toolfix tests passed')
