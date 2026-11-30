import assert from 'node:assert'
import { parsePeerInput } from '../src/guard.mjs'
import { keyFingerprint, readPacket, helloPacket, herePacket } from '../src/peerscan.mjs'

assert.equal(parsePeerInput('10.1.1.20'), 'https://10.1.1.20:8766')
assert.equal(parsePeerInput('10.1.1.20:9000'), 'https://10.1.1.20:9000')
assert.equal(parsePeerInput('https://192.168.0.5:8766'), 'https://192.168.0.5:8766')
assert.throws(() => parsePeerInput('8.8.8.8'), /local network/)
assert.throws(() => parsePeerInput('https://example.com:8766'), /LAN IP/)
assert.throws(() => parsePeerInput('http://10.0.0.2:8766'), /https/)
assert.equal(keyFingerprint('same-code'), keyFingerprint('same-code'))
assert.notEqual(keyFingerprint('same-code'), keyFingerprint('other-code'))
assert.equal(keyFingerprint(''), '')
const hello = readPacket(helloPacket('ab12'))
assert.equal(hello.op, 'hello'); assert.equal(hello.n, 'ab12'); assert.equal(hello.aime, 1)
const here = readPacket(herePacket({ name: 'desk', port: 8766, fp: 'abcd1234', n: 'ab12' }))
assert.equal(here.op, 'here'); assert.equal(here.name, 'desk'); assert.equal(here.fp, 'abcd1234')
assert.equal(JSON.stringify(here).includes('same-code'), false)
console.log('PASS peers (LAN address check, no key in discovery packets)')
