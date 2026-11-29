import assert from 'node:assert/strict'; import { progressLine as p } from '../src/progress.mjs'
const ctx = {}
assert.match(p({ type: 'tool_call', callId: '1', tool: 'write', input: { file_path: '/h/p/f2c.py' } }, ctx), /Writing `p\/f2c.py`/)
assert.match(p({ type: 'tool_result', callId: '1', status: 'completed', result: 'Created file' }, ctx), /Saved/)
assert.match(p({ type: 'tool_call', callId: '2', tool: 'bash', input: { command: 'python3 -m unittest', description: 'Run tests' } }, ctx), /Running: `python3 -m unittest`/)
assert.match(p({ type: 'tool_result', callId: '2', status: 'completed', result: '[stderr]\n.\nRan 1 test in 0.000s\n\nOK\n' }, ctx), /Tests passed \(1 run\)/)
assert.match(p({ type: 'tool_result', callId: '2', status: 'completed', result: 'Ran 2 tests\nFAILED (failures=1)' }, ctx), /Tests failed/)
assert.match(p({ type: 'tool_result', callId: '2', status: 'error', result: 'Error: bad args' }, ctx), /failed: bad args/)
assert.match(p({ type: 'info', text: 'agent stopped without TASK COMPLETE - continuing (1/3)' }, ctx), /🔄/)
assert.equal(p({ type: 'thinking', text: 'x' }, ctx), null)
assert.match(p({ type: 'tool_result', callId: '2', status: 'completed', result: 'Error: disk full\n[exit code: 0]' }, ctx), /exit 0/)
console.log('progress tests passed')
