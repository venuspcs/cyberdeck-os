import assert from 'node:assert'
import { parsePeerInput } from '../src/guard.mjs'
import { keyFingerprint, readPacket, helloPacket, herePacket } from '../src/peerscan.mjs'

const ip = (a, b, c, d) => [a, b, c, d].join('.')
const a = ip(10, 1, 1, 20), c = ip(192, 168, 0, 5), d = ip(10, 0, 0, 2)
assert.equal(parsePeerInput(a), 'https://' + a + ':8766')
assert.equal(parsePeerInput(a + ':9000'), 'https://' + a + ':9000')
assert.equal(parsePeerInput('https://' + c + ':8766'), 'https://' + c + ':8766')
assert.throws(() => parsePeerInput('8.8.8.8'), /local network/)
assert.throws(() => parsePeerInput('https://example.com:8766'), /LAN IP/)
assert.throws(() => parsePeerInput('http://' + d + ':8766'), /https/)
assert.equal(keyFingerprint('same-code'), keyFingerprint('same-code'))
assert.notEqual(keyFingerprint('same-code'), keyFingerprint('other-code'))
assert.equal(keyFingerprint(''), '')
const hello = readPacket(helloPacket('ab12'))
assert.equal(hello.op, 'hello'); assert.equal(hello.n, 'ab12'); assert.equal(hello.aime, 1)
const here = readPacket(herePacket({ name: 'desk', port: 8766, fp: 'abcd1234', n: 'ab12' }))
assert.equal(here.op, 'here'); assert.equal(here.name, 'desk'); assert.equal(here.fp, 'abcd1234')
assert.equal(JSON.stringify(here).includes('same-code'), false)
console.log('PASS peers (LAN address check, no key in discovery packets)')
