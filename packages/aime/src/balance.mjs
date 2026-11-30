// Split a job across paired machines. Pure: callers pass the machine list.
import { vramHolds } from './models.mjs'

const HEAVY_TEXT = /\b(refactor|architect|plan|design|implement|code|write|build|migrate|debug|feature)\b/i

export function capabilityScore(machine) {
  const discrete = machine.gpuKind === 'nvidia' || machine.gpuKind === 'amd'
  const vram = Number(machine.vramFreeGB) || 0
  const gtt = Number(machine.gttFreeGB) || 0
  const ram = Number(machine.ramFreeGB ?? machine.ramAvailGB) || 0
  const swap = !!(machine.swap?.present || machine.swap === true || machine.zram)
  const threads = Number(machine.cpuThreads) || 1
  const tps = Number(machine.tokensPerSec) || 0
  const load = Number(machine.load) || 0
  const busy = machine.busy ? 1 : 0
  let score = (discrete ? vram * 100 : Math.max(vram, gtt) * 15) + ram * 2
  if (swap) score += 20
  score += Math.min(tps, 200) * 0.4 + threads - load * 8 - busy * 40
  if (machine.powerLimitW) score += Math.min(Number(machine.powerLimitW) || 0, 350) / 50
  if ((machine.gpuTempC || 0) >= 83 || (machine.cpuTempC || 0) >= 90) score -= 25
  return +score.toFixed(1)
}

export function cappedMachine(machine) {
  const swap = !!(machine.swap?.present || machine.swap === true || machine.zram)
  const discrete = machine.gpuKind === 'nvidia' || machine.gpuKind === 'amd'
  return !discrete && !swap
}

export function machineFits(machine, step, reservedGB = 0) {
  const size = Number(step.sizeGB) || ((step.paramsB || 0) * 0.6)
  const headroom = 2 + ((step.context || 0) > 16000 ? 1 : 0)
  if (cappedMachine(machine) && (step.paramsB || 0) > 4.5) {
    return { ok: false, why: 'no discrete GPU and no swap: 4B cap, one model' }
  }
  if (machine.limits?.maxContext && (step.context || 0) > machine.limits.maxContext) {
    return { ok: false, why: `context ${step.context} is above the saved safe limit of ${machine.limits.maxContext}` }
  }
  if (machine.limits?.maxParallelModels === 1 && reservedGB > 0) {
    return { ok: false, why: 'the safe profile allows one model at a time' }
  }
  const discrete = machine.gpuKind === 'nvidia' || machine.gpuKind === 'amd'
  let vramFree = Number(machine.vramFreeGB) || 0
  let vramTotal = Number(machine.vramTotalGB) || (vramFree + reservedGB)
  if (machine.limits?.maxVramFraction && vramTotal) {
    vramTotal = vramTotal * machine.limits.maxVramFraction
    vramFree = Math.min(vramFree, vramTotal)
  }
  if (discrete && reservedGB > 0) {
    const room = vramHolds(vramTotal, [size, reservedGB], 2)
    if (!room.ok) return { ok: false, why: `${vramTotal} GB VRAM cannot hold this model and the one already on the GPU` }
    return { ok: true, why: `both models fit in ${vramTotal} GB VRAM with 2 GB headroom` }
  }
  if (discrete && vramFree && size + 0.5 <= vramFree) {
    return { ok: true, why: `fits in ${vramFree.toFixed(1)} GB free VRAM with headroom` }
  }
  const ram = Math.max(0, (Number(machine.ramFreeGB ?? machine.ramAvailGB) || 0) + (Number(machine.reclaimGB) || 0) - reservedGB)
  if (size + headroom <= ram) return { ok: true, why: `needs ${size.toFixed(1)} GB, ${ram.toFixed(1)} GB RAM free with headroom` }
  return { ok: false, why: `needs ${size.toFixed(1)} GB + ${headroom} GB headroom, only ${ram.toFixed(1)} GB RAM and ${vramFree.toFixed(1)} GB VRAM free` }
}

export function splitTask(task) {
  const text = String(task || '')
  const long = text.length > 800
  const steps = []
  if (HEAVY_TEXT.test(text) || text.length > 180) {
    steps.push({ id: 'plan', kind: 'plan', weight: 'heavy', label: 'Plan the change', paramsB: long ? 14 : 8, sizeGB: long ? 9 : 5, context: long ? 32000 : 16000, tokens: 1200, dependsOn: null })
    steps.push({ id: 'code', kind: 'code', weight: 'heavy', label: 'Write the code', paramsB: long ? 14 : 8, sizeGB: long ? 9 : 5, context: 16000, tokens: 2500, dependsOn: 'plan' })
  }
  steps.push({ id: 'test', kind: 'test', weight: 'light', label: 'Tests and lint', paramsB: 4, sizeGB: 2.5, context: 8000, tokens: 600, dependsOn: steps.some(s => s.id === 'code') ? 'code' : null })
  steps.push({ id: 'summary', kind: 'summary', weight: 'light', label: 'Summarize', paramsB: 3, sizeGB: 2, context: 4000, tokens: 300, dependsOn: steps.some(s => s.id === 'code') ? 'code' : null })
  if (/\bembed/i.test(text)) steps.push({ id: 'embed', kind: 'embed', weight: 'light', label: 'Embeddings', paramsB: 1, sizeGB: 0.4, context: 2000, tokens: 80, dependsOn: null })
  if (/\b(tts|speech|voice)\b/i.test(text)) steps.push({ id: 'tts', kind: 'tts', weight: 'light', label: 'Speech', paramsB: 1, sizeGB: 0.3, context: 1000, tokens: 60, dependsOn: null })
  return steps
}

function waitsFor(step, earlierId, known) {
  const seen = new Set()
  let cur = step.dependsOn || null
  while (cur && !seen.has(cur)) {
    if (cur === earlierId) return true
    seen.add(cur)
    cur = known.get(cur)?.dependsOn || null
  }
  return false
}

function place(step, ranked, reserved, hold) {
  const order = step.weight === 'light' ? [...ranked].reverse() : ranked
  for (const machine of order) {
    if (cappedMachine(machine) && (hold.get(machine.name) || 0) > 0) continue
    const fit = machineFits(machine, step, reserved.get(machine.name) || 0)
    if (!fit.ok) continue
    return { machine, fit, fallback: false }
  }
  const local = ranked.find(m => m.local) || ranked[0]
  if (!local) return { machine: null, fit: { ok: false, why: 'no machine' }, fallback: true }
  return { machine: local, fit: machineFits(local, step, reserved.get(local.name) || 0), fallback: true }
}

export function assignSteps(steps, machines) {
  const ranked = machines.map(m => ({ ...m, score: capabilityScore(m) })).sort((a, b) => b.score - a.score)
  const known = new Map()
  const ordered = [...steps.filter(s => s.weight === 'heavy'), ...steps.filter(s => s.weight !== 'heavy')]
  for (const step of ordered) {
    // A step that waits for an earlier one does not share the machine with it.
    // Heavy work stays on the strongest machine that can hold that model alone.
    const reserved = new Map()
    const hold = new Map()
    for (const prev of known.values()) {
      if (!prev.occupies || waitsFor(step, prev.id, known)) continue
      reserved.set(prev.node, (reserved.get(prev.node) || 0) + (Number(prev.sizeGB) || 0))
      if (cappedMachine(prev.machine)) hold.set(prev.node, (hold.get(prev.node) || 0) + 1)
    }
    const hit = place(step, ranked, reserved, hold)
    const name = hit.machine?.name || 'local'
    const occupies = !!(hit.machine && hit.fit.ok && !hit.fallback)
    known.set(step.id, {
      ...step,
      node: name,
      score: hit.machine?.score ?? 0,
      why: hit.fallback ? `no peer had room; ${name} (${hit.fit.why})` : `${hit.fit.why}; capability ${hit.machine.score}`,
      fallback: hit.fallback,
      occupies,
      machine: hit.machine,
    })
  }
  return steps.map(s => {
    const placed = known.get(s.id)
    const { occupies, machine, ...rest } = placed
    return rest
  })
}

export function planWork(task, machines) {
  const steps = assignSteps(splitTask(task), machines)
  return {
    steps,
    lines: steps.map((s, i) => `${i + 1}. ${s.label} → **${s.node}** (${s.weight}, ~${s.paramsB}B, ctx ${s.context}, ~${s.tokens} tokens) — ${s.why}`),
    assignment: steps.map(s => `${s.node}: ${s.kind}`).join('; '),
  }
}

export function fallbackToLocal(step, machines) {
  const local = machines.find(m => m.local) || machines[0]
  const fit = local ? machineFits(local, step) : { ok: false, why: 'no local machine' }
  return { ...step, node: local?.name || 'local', why: `peer timed out; local fallback (${fit.why})`, fallback: true }
}
