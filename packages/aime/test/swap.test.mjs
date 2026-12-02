import assert from 'node:assert'
import { swapInfo, zramHintFor } from '../src/models.mjs'

const none = swapInfo('Filename\tType\tSize\tUsed\tPriority\n')
assert.equal(none.present, false)
assert.equal(none.zram, false)
const zram = swapInfo('Filename\tType\tSize\tUsed\tPriority\n/dev/zram0 partition 8000000 0 100\n')
assert.equal(zram.present, true)
assert.equal(zram.zram, true)
const disk = swapInfo('Filename\tType\tSize\tUsed\tPriority\n/swapfile file 8000000 0 -2\n')
assert.equal(disk.present, true)
assert.equal(disk.zram, false)
assert.equal(zramHintFor({ sizeGB: 16, fitOk: true, swap: none }), true)
assert.equal(zramHintFor({ sizeGB: 16, fitOk: true, swap: zram }), false)
assert.equal(zramHintFor({ sizeGB: 16, fitOk: true, swap: disk }), false)
assert.equal(zramHintFor({ sizeGB: 4, fitOk: true, swap: none }), false)
assert.equal(zramHintFor({ sizeGB: 4, fitOk: false, swap: none }), true)
console.log('PASS swap hint')
