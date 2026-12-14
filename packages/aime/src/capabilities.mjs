// 2.5.0: what AIME can do versus paid/free agents (and Artex, REA), so the gap to 3.0 is visible.
export const CAPABILITIES = [
  { id: 'chat', name: 'Chat with local models', status: 'yes', since: '1.0' },
  { id: 'code', name: 'Coding jobs that write, run and check files', status: 'yes', since: '2.0' },
  { id: 'verify', name: 'Checks its own work (stubs, placeholders, real runs)', status: 'yes', since: '2.0.3' },
  { id: 'peers', name: 'Linked computers share models and jobs', status: 'yes', since: '1.0' },
  { id: 'memory', name: 'Remembers saved notes in every chat', status: 'yes', since: '1.0.7' },
  { id: 'voice', name: 'Voice in/out (JARVIS Mode)', status: 'yes', since: '1.0.8' },
  { id: 'vision', name: 'Sees screenshots and photos', status: 'partial', since: '1.0.8' },
  { id: 'bots', name: 'Starter bots (Scam Hunter, Local News, Stocks, Crypto, X Drafts)', status: 'yes', since: '2.0' },
  { id: 'library', name: 'Offline library: music, video, ebooks, ZIMs, notes, maps', status: 'yes', since: '2.5' },
  { id: 'faststore', name: 'NVMe/SSD/Optane plans for big and MoE models, disk chat cache', status: 'yes', since: '2.6' },
  { id: 'roles', name: 'Role-based peer jobs (ARM64/Jetson ready)', status: 'yes', since: '2.7' },
  { id: 'rea', name: 'Multi-agent planning like REA (planner, workers, reviewer; Bots tab > Team)', status: 'partial', since: '2.8.4', replaces: 'REA' },
  { id: 'research', name: 'Deep research over the offline library and the web', status: 'yes', since: '2.6' },
  { id: 'security', name: 'Security check of your own computer and home network (open ports, firewall, SSH settings; logs)', status: 'yes', since: '2.8.5', replaces: 'Artex' },
  { id: 'media', name: 'Play music/video, read ebooks inside AIME', status: 'yes', since: '2.6' },
  { id: 'images', name: 'Make images locally (engine and model downloaded in the app)', status: 'yes', since: '2.8.5' },
  { id: 'browser', name: 'Drives a browser for the user (asks before each step)', status: 'yes', since: '2.8.5' }
]
export function capabilitySummary(list = CAPABILITIES) {
  const c = { yes: 0, partial: 0, planned: 0 }; for (const x of list) c[x.status]++
  return { ...c, total: list.length }
}
