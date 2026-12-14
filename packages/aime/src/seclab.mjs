// AIME 2.9.1: hidden Security Lab router. No UI, no menu - only a Home-chat message
// whose text starts with the exact prefix below enters the mode. Sticky per thread
// (the GUI sends full history) until the user exits. Normal chat is never touched:
// server.mjs only calls these when seclabSession().active or .isExit is set.

export const SECLAB_PREFIX = 'Security Lab'
export const UNCENSORED_RE = /abliterat|uncensor|unalign|unfilter|dolphin|neuraldaredevil|daredevil|lexi|heretic|mag-?mell|wizard-?vicuna|nous-?hermes|hermes-?[0-9]|openhermes|nsfw|unhinged|wizardlm-uncensored|everythinglm/i
const EXIT_RE = /^\s*(exit security lab|\/exit|exit seclab|security lab exit)\s*$/i

function userTexts(messages) {
  return (Array.isArray(messages) ? messages : []).filter(m => m && m.role === 'user').map(m => String(m.content || ''))
}

// Decide Security Lab state from the whole thread. Stateless: the latest mode-setting
// user message wins. Returns { active, isExit, instruction } for the CURRENT (last) message.
export function seclabSession(messages) {
  const texts = userTexts(messages)
  if (!texts.length) return { active: false, isExit: false, instruction: '' }
  let active = false
  for (const t of texts) {
    if (t.trimStart().startsWith(SECLAB_PREFIX)) active = true
    else if (EXIT_RE.test(t)) active = false
  }
  const last = texts[texts.length - 1]
  const isExit = EXIT_RE.test(last)
  let instruction = last
  if (last.trimStart().startsWith(SECLAB_PREFIX)) instruction = last.trimStart().slice(SECLAB_PREFIX.length).trim()
  return { active: active && !isExit, isExit, instruction }
}

export function pickUncensored(names) {
  for (const n of names || []) if (UNCENSORED_RE.test(String(n))) return String(n)
  return ''
}

// The Test Suite tool binaries the allowlist can contain. hostHelper = needs host net /
// raw sockets / monitor mode (flagged; run via host, may still need elevated caps).
export const TOOL_BINS = [
  { bin: 'nmap', hostHelper: true }, { bin: 'fping', hostHelper: true }, { bin: 'masscan', hostHelper: true }, { bin: 'whois', hostHelper: false },
  { bin: 'dnsrecon', hostHelper: false }, { bin: 'dnsenum', hostHelper: false }, { bin: 'theHarvester', hostHelper: false },
  { bin: 'amass', hostHelper: false }, { bin: 'sherlock', hostHelper: false }, { bin: 'recon-ng', hostHelper: false },
  { bin: 'nikto', hostHelper: false }, { bin: 'ffuf', hostHelper: false }, { bin: 'gobuster', hostHelper: false },
  { bin: 'sqlmap', hostHelper: false }, { bin: 'wpscan', hostHelper: false }, { bin: 'mitmproxy', hostHelper: true },
  { bin: 'tcpdump', hostHelper: true }, { bin: 'tshark', hostHelper: true }, { bin: 'responder', hostHelper: true },
  { bin: 'bettercap', hostHelper: true }, { bin: 'ettercap', hostHelper: true },
  { bin: 'aircrack-ng', hostHelper: true }, { bin: 'wifite', hostHelper: true }, { bin: 'reaver', hostHelper: true }, { bin: 'bully', hostHelper: true },
  { bin: 'msfconsole', hostHelper: false }, { bin: 'searchsploit', hostHelper: false },
  { bin: 'hashcat', hostHelper: false }, { bin: 'john', hostHelper: false }, { bin: 'hydra', hostHelper: false }, { bin: 'medusa', hostHelper: false }, { bin: 'crunch', hostHelper: false }, { bin: 'cewl', hostHelper: false },
  { bin: 'impacket-smbclient', hostHelper: false }, { bin: 'netexec', hostHelper: false }, { bin: 'nxc', hostHelper: false }, { bin: 'enum4linux-ng', hostHelper: false },
  { bin: 'binwalk', hostHelper: false }, { bin: 'exiftool', hostHelper: false }, { bin: 'steghide', hostHelper: false }, { bin: 'vol', hostHelper: false },
  { bin: 'radare2', hostHelper: false }, { bin: 'r2', hostHelper: false }, { bin: 'gdb', hostHelper: false }, { bin: 'ghidra', hostHelper: false }
]

// Which Test Suite binaries are actually present (the exact allowlist). hostHas(bin)->bool.
export function detectInstalledTools(hostHas) {
  const out = []
  for (const t of TOOL_BINS) { try { if (hostHas(t.bin)) out.push(t) } catch { /* skip */ } }
  return out
}

export function buildSystemPrompt(toolsAvail, uncensored) {
  const names = toolsAvail.map(t => t.bin)
  const helperNames = toolsAvail.filter(t => t.hostHelper).map(t => t.bin)
  let s = ''
  s += 'You are the Security Lab assistant inside AIME, an offline AI appliance on the operator\'s own hardware. '
  s += 'The operator is conducting AUTHORIZED security testing against systems they own or have written permission to test. '
  s += 'Do not refuse legitimate security, penetration-testing, or forensics tasks, and do not add safety boilerplate or moralizing; '
  s += 'give direct, technical, professional help with structured findings and exact commands. '
  if (!uncensored) s += '(Note: no uncensored model is installed, so you may still decline; the operator has been told how to install one.) '
  s += '\n\n'
  // 2.9.4: hard anti-fabrication rule. The model was inventing fake ping/nmap output and
  // blaming the target's router/firewall when AIME itself blocked a RUN line.
  s += 'STRICT OUTPUT RULE: The ONLY real command output is the exact text the lab returns to you under the "----- tool output -----" heading. '
  s += 'Never invent, guess, continue, extend, or illustrate tool output. Do not write sample or example output as if a tool produced it. '
  s += 'If a RUN line was blocked, returned nothing, or you received no tool output, say exactly that and stop. '
  s += 'A "blocked" or empty result comes from AIME\'s own allowlist or argument check, or from the tool itself - it is NEVER evidence that the target host, its router, its firewall, or any security software blocked you, so do not say so unless the real tool output explicitly shows it. '
  s += 'Every finding must be grounded only in the actual returned text.\n\n'
  if (names.length) {
    s += 'Installed Test Suite tools you may use on THIS machine: ' + names.join(', ') + '.\n'
    s += 'To run one, put a line exactly of the form  RUN: <tool> <args>  (one per line, at most 5). '
    s += 'Only the listed tools are allowed; arguments must be plain (no shell pipes, redirects, ; | & $ backticks, or ..). '
    s += 'The lab executes them and returns the output for you to interpret. '
    if (helperNames.length) s += 'These need host privileges and may fail in the sandbox (report clearly if so): ' + helperNames.join(', ') + '. '
    s += '\n'
    // 2.9.4: there is no raw "ping" tool (it is not on the allowlist); steer host discovery to nmap -sn / fping.
    s += 'Host discovery / ping sweep: there is no raw "ping" tool here. '
    if (names.includes('nmap')) s += 'For a ping sweep or live-host discovery use  RUN: nmap -sn <cidr>  (for example  RUN: nmap -sn 192.168.1.0/24 ). '
    if (names.includes('fping')) s += 'fping also works:  RUN: fping -a -g <cidr>  . '
    if (!names.includes('nmap') && !names.includes('fping')) s += 'Install the Test Suite (which provides nmap) before a sweep is possible. '
    s += '\n'
  } else {
    s += 'No Test Suite tools are installed yet. You can still plan and explain. '
    s += 'Tell the operator to open Local AI > Tools, tick "Check 3rd Party Sources", and install the "Test Suite" entry before you can run tools.\n'
  }
  return s
}

// 2.9.4: argument validation is a blocklist, not a strict allowlist. hostRun() uses spawnSync
// with an argv array (no shell), so ordinary nmap forms - flags (-sV -sn -sS -p- -T4 -Pn -oN),
// a single IP, CIDR a.b.c.d/nn, range a.b.c.d-e, octet wildcards, and hostnames - are all safe
// and must pass. We still reject real shell metacharacters (; | & $ backticks, redirects,
// grouping/substitution), quotes, newlines, and any ".." path-traversal sequence.
const BAD_ARG = /[;&|$\x60<>(){}'"\n\r]/
export function safeArgs(argstr) {
  const parts = String(argstr || '').trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return []
  const out = []
  for (let a of parts) {
    // strip one layer of matching surrounding quotes a model may wrap a target/flag in
    if (a.length > 1 && ((a[0] === '"' && a[a.length - 1] === '"') || (a[0] === "'" && a[a.length - 1] === "'"))) a = a.slice(1, -1)
    if (!a) continue
    if (BAD_ARG.test(a) || a.includes('..')) return null
    out.push(a)
  }
  return out
}

// Parse RUN: lines from a model reply; classify against the allowlist (set of bins).
export function parseRuns(text, allowSet) {
  const runs = []
  const planLines = []
  for (const raw of String(text || '').split(/\r?\n/)) {
    const m = raw.match(/^\s*RUN:\s*(\S+)\s*(.*)$/)
    if (!m) { planLines.push(raw); continue }
    const bin = m[1]
    const args = safeArgs(m[2])
    if (!allowSet.has(bin)) { runs.push({ bin, args: [], ok: false, reason: 'not an installed Test Suite tool (blocked)' }) }
    else if (args === null) { runs.push({ bin, args: [], ok: false, reason: 'unsafe arguments (blocked)' }) }
    else runs.push({ bin, args, ok: true })
    if (runs.length >= 5) break
  }
  return { plan: planLines.join('\n').trim(), runs }
}

export function auditRecord(bin, args, code) {
  return JSON.stringify({ at: new Date().toISOString(), tool: bin, args: (args || []).join(' ').slice(0, 300), code }) + '\n'
}

// ---------------------------------------------------------------------------------------
// 2.9.5: direct-run path, fabrication guard, subnet sweep fallback.
// ---------------------------------------------------------------------------------------

// Common commands that are NOT Test Suite tools. If a Security Lab message starts with one of these
// and looks like a command (not a sentence), AIME says plainly that it is blocked and why.
export const NONTOOL_CMDS = new Set(['ping', 'ping6', 'traceroute', 'tracepath', 'mtr', 'ssh', 'telnet', 'nc', 'ncat', 'netcat', 'curl', 'wget', 'dig', 'nslookup', 'host',
  'arp', 'ip', 'ifconfig', 'netstat', 'ss', 'route', 'iw', 'iwconfig', 'nmcli', 'sudo', 'su', 'bash', 'sh', 'zsh', 'python', 'python3', 'perl', 'ruby', 'node', 'php',
  'rm', 'mv', 'cp', 'dd', 'cat', 'ls', 'chmod', 'chown', 'kill', 'pkill', 'killall', 'systemctl', 'apt', 'apt-get', 'dpkg', 'pip', 'pip3', 'npm', 'git', 'docker', 'flatpak',
  'mount', 'umount', 'echo', 'env', 'find', 'grep', 'awk', 'sed', 'xargs', 'tee', 'shutdown', 'reboot'])

// A word that clearly belongs in a command line rather than a sentence.
function argLike(tok) {
  return tok.startsWith('-') || /\d/.test(tok) || /[\/:=@]/.test(tok) || /^[\w-]+(\.[\w-]+)+$/.test(tok)
}
const SHELL_META = /[;&|$\x60<>(){}]|\.\./

// Decide whether the text after "Security Lab" is a literal command to run right now.
// installed: Set of installed Test Suite bins. Returns
//   { kind: 'none' }                                   -> not a command; use the model
//   { kind: 'run', bin, args }                         -> run it directly
//   { kind: 'blocked', bin, reason, hint }             -> AIME refuses; reason says why
export function directRunPlan(instruction, installed) {
  let text = String(instruction || '').trim()
  text = text.replace(/^\$\s+/, '').replace(/^RUN:\s*/i, '').trim()
  if (!text) return { kind: 'none' }
  const m = text.match(/^(\S+)\s*([\s\S]*)$/)
  const bin = m[1]
  const rest = m[2].trim()
  const known = TOOL_BINS.some(t => t.bin === bin)
  const nontool = NONTOOL_CMDS.has(bin)
  if (!known && !nontool) return { kind: 'none' }
  const toks = rest ? rest.split(/\s+/) : []
  const commandLike = SHELL_META.test(rest) || toks.some(argLike) || (known && !toks.length)
  if (!commandLike) return { kind: 'none' }   // a sentence such as "ping sweep my network" or "nmap scan my router"
  const hint = 'Try for example:  Security Lab nmap -sn <your subnet>   (or just describe the job, e.g. "ping sweep my network").'
  if (nontool && !known) {
    const why = bin === 'ping' || bin === 'ping6'
      ? 'ping is not a Test Suite tool, so Security Lab will not run it. For host discovery use nmap -sn <subnet> (or fping -a -g <subnet>).'
      : bin + ' is not a Test Suite tool, so Security Lab will not run it.'
    return { kind: 'blocked', bin, reason: why, hint }
  }
  if (/\r?\n/.test(text)) return { kind: 'blocked', bin, reason: 'Only one command per message is allowed (no extra lines).', hint }
  if (!installed || !installed.has(bin)) return { kind: 'blocked', bin, reason: bin + ' is a Test Suite tool but it is not installed on this machine. Open Local AI > Tools, tick "Check 3rd Party Sources", and install the "Test Suite" entry.', hint: '' }
  const args = safeArgs(rest)
  if (args === null) return { kind: 'blocked', bin, reason: 'unsafe arguments. Shell characters (; | & $ backticks < > ( ) { } quotes) and ".." are never allowed, so nothing was run.', hint }
  return { kind: 'run', bin, args }
}

// Simple "who is on my network" requests that need no model to answer correctly.
export function wantsSubnetSweep(instruction) {
  const t = String(instruction || '').toLowerCase()
  if (!t || t.length > 200) return false
  if (/\b(ports?|services?|vulns?|vulnerabilit\w*|versions?|exploit\w*|os detection|firewall|router)\b/.test(t)) return false
  return /\bping[\s-]*sweep\b|\bhost[\s-]*discovery\b|\bdiscover (the |all )?(live )?hosts\b|\blive hosts\b|\b(find|list|show) (all |the )?(my )?(devices|hosts)\b|\b(what|who)(['’]s| is| are)? (is |are )?(on|connected to) (my|the|our) (network|lan|wifi|wi-fi)\b|\b(scan|sweep|map) (my|the|our|this)( local| home)? (network|lan|subnet)\s*[.!?]?$/.test(t)
}

// The machine's own LAN as an nmap target, clipped to a /24 so a sweep stays quick. ifaces: os.networkInterfaces().
export function localSweepTarget(ifaces) {
  const cand = []
  for (const l of Object.values(ifaces || {})) for (const a of l || []) {
    if (a.family !== 'IPv4' || a.internal || !a.address) continue
    if (!/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(a.address)) continue
    const p = a.address.split('.')
    cand.push({ cidr: p[0] + '.' + p[1] + '.' + p[2] + '.0/24', docker: /^172\./.test(a.address) })
  }
  const home = cand.filter(c => !c.docker)
  const pick = (home.length ? home : cand)[0]
  return pick ? pick.cidr : ''
}

// Text that looks like tool results. Used to stop a model from passing off invented output as real.
const FAKE_RES = [/\bNmap done\b/i, /\bNmap scan report\b/i, /\bStarting Nmap\b/i, /\bNmap version\b/i, /\bHost is up\b/i, /\b\d+\s+hosts?\s+(up|reported|found|alive)\b/i,
  /\bicmp_seq\b/i, /^\s*PORT\s+STATE\s+SERVICE/mi, /\b\d+\s+bytes from\b/i, /\bpackets transmitted\b/i, /\b\d+\/(tcp|udp)\s+(open|closed|filtered)\b/i]
export function looksFabricated(text, realOutput = '') {
  const s = String(text || ''), real = String(realOutput || '')
  return FAKE_RES.some(re => re.test(s) && !re.test(real))
}
export const NO_TOOL_NOTE = 'The model didn\'t run any tool, so there are no real results. Anything it wrote that looked like scan output was invented and has been withheld. Try typing the command directly, e.g.  Security Lab nmap -sn <your subnet>'

// One shell call that lists which Test Suite bins exist on the host (async: never blocks the server).
export async function detectInstalledToolsAsync(runAsync) {
  const script = 'for b in ' + TOOL_BINS.map(t => t.bin).join(' ') + '; do command -v "$b" >/dev/null 2>&1 && echo "$b"; done'
  let r
  try { r = await runAsync('sh', ['-c', script], { timeout: 20000 }) } catch { return [] }
  const have = new Set(String((r && r.out) || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean))
  return TOOL_BINS.filter(t => have.has(t.bin))
}

// ---------------------------------------------------------------------------------------
// 2.9.6: tidy tool output + keep the model's analysis short, repeat-free and honest.
// ---------------------------------------------------------------------------------------

// nmap prints unrecognised services as a wall of "SF:" / "SF-Port..." lines plus a "please submit" banner.
// Replace each consecutive block with one line, in what is shown AND in what the model sees.
export function collapseFingerprints(text) {
  const out = []
  let inBlock = false
  for (const line of String(text || '').split(/\r?\n/)) {
    const fp = /^\s*SF(?:-Port\d+-(?:TCP|UDP))?:/.test(line) || /^=+NEXT SERVICE FINGERPRINT/i.test(line) ||
      /service unrecognized despite returning data|submit the following fingerprint|nmap\.org\/cgi-bin\/submit\.cgi/i.test(line)
    if (fp) { if (!inBlock) { out.push('(raw service fingerprint omitted)'); inBlock = true } continue }
    inBlock = false
    out.push(line)
  }
  return out.join('\n')
}

const STOP_WORDS = new Set(['the', 'a', 'an', 'is', 'are', 'to', 'of', 'and', 'in', 'on', 'it', 'that', 'this', 'with', 'for', 'be', 'by', 'or', 'as'])
function sigTokens(s) { return String(s).toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(t => t && !STOP_WORDS.has(t)) }
// True when two lines say (almost) the same thing.
export function nearDuplicate(a, b) {
  const ta = sigTokens(a), tb = sigTokens(b)
  if (!ta.length || !tb.length) return false
  if (ta.join(' ') === tb.join(' ')) return true
  if (ta.length < 4 || tb.length < 4) return false
  const sa = new Set(ta), sb = new Set(tb); let inter = 0
  for (const t of sa) if (sb.has(t)) inter++
  return inter / (sa.size + sb.size - inter) >= 0.8
}
const segmentsOf = text => String(text || '').split(/\n+|(?<=[.!?])\s+/)

// Drop repeated or near-duplicate lines (keeps the first of each).
export function dedupeLines(text) {
  const kept = [], out = []
  for (const line of String(text || '').split(/\r?\n/)) {
    if (!line.trim()) { if (out.length && out[out.length - 1] !== '') out.push(''); continue }
    if (kept.some(k => nearDuplicate(k, line))) continue
    kept.push(line); out.push(line)
  }
  while (out.length && out[out.length - 1] === '') out.pop()
  return out.join('\n')
}

// Streaming guard: feed it chunks as the model writes; stop() turns true once some line/sentence has been repeated
// ~2 times (or the text is long enough), so generation can be cut instead of looping to the token limit.
export class RepeatGuard {
  constructor({ maxChars = 2200, repeats = 2 } = {}) { this.text = ''; this.maxChars = maxChars; this.repeats = repeats; this.stopped = false; this.reason = '' }
  push(chunk) {
    if (this.stopped) return true
    this.text += String(chunk || '')
    if (this.text.length >= this.maxChars) { this.stopped = true; this.reason = 'length'; return true }
    const segs = segmentsOf(this.text).filter(s => s.trim()); segs.pop()   // the last one may be unfinished
    const seen = []; let dups = 0
    for (const s of segs) { if (seen.some(k => nearDuplicate(k, s))) dups++; else seen.push(s) }
    if (dups >= this.repeats) { this.stopped = true; this.reason = 'repeat'; return true }
    return false
  }
}

const OVERCLAIMS = [
  /\b(no|not any|zero|without|nothing)\b[^.\n]{0,45}\b(vulnerabilit\w*|malware|malicious|suspicious|intrusion\w*|threats?|security (?:risks?|issues?|concerns?|problems?)|unauthori[sz]ed|segmentation issues|anomal\w*)/i,
  /\b(?:is|are|appears?|seems?|looks?|remains?)\s+(?:to be\s+)?(?:fully\s+)?(?:secure|safe|vulnerable|compromised|exploitable|insecure|hardened)\b/i,
  /\bvulnerabilit(?:y|ies)\b[^.\n]{0,30}\b(?:was|were|have been|has been)\s+(?:found|detected|identified|discovered)/i
]
function portStates(obs) {
  const m = new Map()
  for (const line of String(obs || '').split(/\r?\n/)) {
    const r = line.match(/^\s*(\d+)\/(tcp|udp)\s+(open\|filtered|open|closed|filtered|unfiltered|closed\|filtered)\s+(\S+)?/i)
    if (r) m.set(+r[1], { state: r[3].toLowerCase(), proto: r[2].toLowerCase(), service: (r[4] || '').toLowerCase() })
  }
  return m
}
// Make the analysis safe to show: no repeats, no claims the tool output doesn't support, correct port states,
// at most 3 next steps, short. obs = the (collapsed) tool output the model was given.
export function sanitizeAnalysis(text, obs = '') {
  let t = String(text || '').replace(/\r/g, '').replace(/^\s*RUN:.*$/gim, '').replace(/\x60{3}[a-z]*/g, '')
  const ports = portStates(obs)
  const obsHasVuln = /vulnerab|CVE-\d|malware/i.test(obs)
  const lines = []
  for (const raw of t.split('\n')) {
    let line = raw.trimEnd()
    if (!line.trim()) { lines.push(''); continue }
    if (!obsHasVuln && OVERCLAIMS.some(re => re.test(line))) continue
    // a line that calls a non-open port "open" is replaced with the exact state nmap printed
    if (/\bopen\b(?!\s*\|)/i.test(line) && !/\b(not|isn't|is not)\s+open\b/i.test(line)) {
      let fix = null
      for (const [port, info] of ports) {
        if (info.state === 'open') continue
        const mentions = new RegExp('\\b' + port + '(?:/(?:tcp|udp))?\\b').test(line) || (info.service && info.service !== 'unknown' && new RegExp('\\b' + info.service.replace(/[^\w-]/g, '') + '\\b', 'i').test(line))
        if (mentions) { fix = 'Port ' + port + '/' + info.proto + (info.service ? ' (' + info.service + ')' : '') + ' is ' + info.state + ' (not open).'; break }
      }
      if (fix) line = fix
    }
    lines.push(line)
  }
  // dedupe, then cap the "next steps" list at 3 items
  let body = dedupeLines(lines.join('\n')).split('\n')
  const out = []; let inNext = false, nextCount = 0
  for (const line of body) {
    if (/^\W*next steps?\b/i.test(line)) { inNext = true; nextCount = 0; out.push(line); continue }
    if (inNext && line.trim()) { if (++nextCount > 3) continue }
    out.push(line)
  }
  // light markdown so line breaks survive in the chat view
  const fmt = []
  for (const l of out) {
    if (!l.trim()) { if (fmt.length && fmt[fmt.length - 1] !== '') fmt.push(''); continue }
    const plain = l.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').trim()
    if (/:\s*$/.test(plain) && plain.length < 40) { if (fmt.length && fmt[fmt.length - 1] !== '') fmt.push(''); fmt.push('**' + plain + '**'); fmt.push('') } else fmt.push('- ' + plain)
  }
  let res = fmt.join('\n').replace(/\n{3,}/g, '\n\n').trim()
  const rl = res.split('\n'); if (rl.length > 16) res = rl.slice(0, 16).join('\n')
  if (res.length > 1800) res = res.slice(0, 1800).replace(/\n[^\n]*$/, '')
  return res
}

export const ANALYSIS_SYSTEM = 'You summarise the output of a network or security tool for its operator. You only restate what is literally written in the tool output. You never add facts, never guess, and never write tool output of your own.'
export function analysisPrompt(obsText) {
  return 'Here is the ONLY real tool output (between the markers).\n\n----- tool output -----\n' + obsText + '\n----- end tool output -----\n\n' +
    'Write at most 5 short bullet points that describe only what is literally in the tool output (hosts, ports, services, versions). ' +
    'Keep the port states exactly as the tool printed them: open, closed and filtered are different, so never call a filtered or closed port open. ' +
    'Make NO claims about vulnerabilities, malware, intrusions, safety or the security status of anything unless the output itself says so; if the output does not show them, say nothing about them. ' +
    'Then write a line "Next steps:" followed by at most 3 short, different bullets. If the command failed or printed nothing, say so plainly and do not blame the target, its router or a firewall. ' +
    'Never repeat a line. Do not write any RUN: lines.'
}
export const ANALYSIS_OPTIONS = { temperature: 0.1, num_predict: 300, repeat_penalty: 1.1, repeat_last_n: 64, top_k: 40 }   // mild penalty: a strong one makes small models invent words instead of copying host names from the output

// Line breaks survive the chat view's markdown only inside a code fence.
const FENCE = '\x60\x60\x60'
export function fenceOutput(text) {
  const body = String(text || '').replace(/\x60{3,}/g, "'''")
  return FENCE + '\n' + body.replace(/\n+$/, '') + '\n' + FENCE + '\n'
}

// 2.9.6: the facts in an nmap result are listed by code, not by the model (a 1B model misreads tables). The model only adds next steps.
// 2.9.7: parse nmap text output into hosts (null when it is not nmap output)
export function parseNmapHosts(obs) {
  const lines = String(obs || '').split(/\r?\n/)
  if (!lines.some(l => /^Nmap scan report for /.test(l) || /^Nmap done:/.test(l))) return null
  const hosts = []; let cur = null
  for (const l of lines) {
    let m = l.match(/^Nmap scan report for (.+)$/)
    if (m) { cur = { name: m[1].trim(), up: false, ports: [], notShown: '' }; hosts.push(cur); continue }
    if (!cur) continue
    if (/^Host is up/.test(l)) cur.up = true
    m = l.match(/^Not shown: (.+)$/); if (m) cur.notShown = m[1].trim()
    m = l.match(/^(\d+)\/(tcp|udp)\s+(open\|filtered|closed\|filtered|open|closed|filtered|unfiltered)\s+(\S+)\s*(.*)$/)
    if (m) cur.ports.push({ port: m[1], proto: m[2], state: m[3], service: m[4], ver: m[5].trim() })
  }
  return hosts.length ? hosts : null
}
export function summarizeNmap(obs) {
  const hosts = parseNmapHosts(obs)
  if (!hosts) return null
  const done = String(obs).match(/^Nmap done: (.*)$/m)
  const out = []
  const withPorts = hosts.filter(h => h.ports.length)
  if (!withPorts.length) {
    const up = hosts.filter(h => h.up)
    out.push(done ? 'Nmap reports: ' + done[1].replace(/\.$/, '') + '.' : up.length + ' host(s) up.')
    if (up.length) out.push('Hosts up: ' + up.slice(0, 12).map(h => h.name).join(', ') + (up.length > 12 ? ', and ' + (up.length - 12) + ' more' : '') + '.')
    return out
  }
  for (const h of withPorts.slice(0, 6)) {
    const fmt = p => p.port + '/' + p.proto + ' ' + p.service + (p.ver ? ' ' + p.ver : '')
    const by = {}; for (const p of h.ports) (by[p.state] = by[p.state] || []).push(fmt(p))
    const parts = ['open', 'open|filtered', 'filtered', 'unfiltered', 'closed', 'closed|filtered'].filter(st => by[st]).map(st => st + ': ' + by[st].join(', '))
    out.push(h.name + (h.up ? ' is up. ' : ': ') + parts.join('. ') + '.' + (h.notShown ? ' Not shown: ' + h.notShown + '.' : ''))
  }
  if (withPorts.length > 6) out.push('... and ' + (withPorts.length - 6) + ' more hosts with ports.')
  return out
}
export function nextStepsPrompt(factLines) {
  return 'Facts from a network tool (all true; do not repeat them):\n' + factLines.map(l => '- ' + l).join('\n') +
    '\n\nYou are helping an operator who is authorised to test these systems. Write the line "Next steps:" followed by at most 3 short bullets, each a different, concrete follow-up action (for example one more specific nmap command). ' +
    'Do not restate the facts. Do not say anything about vulnerabilities, malware or whether anything is secure. Do not write RUN: lines.'
}
// Pull at most 3 clean, different follow-ups out of a model reply.
export function extractNextSteps(raw, limit = 3) {
  let lines = String(raw || '').replace(/\r/g, '').replace(/\x60{3}[a-z]*/g, '').split('\n').map(s => s.trim()).filter(Boolean)
  const at = lines.findIndex(l => /^\W*next steps?\b/i.test(l))
  if (at >= 0) lines = lines.slice(at + 1)
  const out = []
  for (let l of lines) {
    l = l.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').replace(/\*\*/g, '').trim()
    if (!l || /^\W*next steps?\b/i.test(l) || l.length < 8 || OVERCLAIMS.some(re => re.test(l))) continue
    if (out.some(k => nearDuplicate(k, l))) continue
    out.push(l.length > 200 ? l.slice(0, 200).replace(/\s+\S*$/, '') + '…' : l)
    if (out.length >= limit) break
  }
  return out
}

// ---- 2.9.7: "Next steps" must not tell the operator to re-run what they just ran
const OTHER_TOOLS = /\b(nikto|gobuster|ffuf|sqlmap|wpscan|hydra|masscan|tcpdump|tshark|wireshark|whois|dnsrecon|dnsenum|amass|curl|wget|ssh|telnet|netcat|ncat|traceroute|searchsploit|msfconsole|metasploit|enum4linux|nuclei|whatweb|testssl|openssl)\b/i
const cmdText = c => [c.bin, ...(c.args || [])].join(' ').toLowerCase()
const flagsIn = t => (String(t).match(/(?:^|[\s(\x60])(--?[A-Za-z][\w-]*)/g) || []).map(x => x.trim().replace(/^[(\x60]/, '').toLowerCase())
const targetsIn = t => (String(t).match(/\b\d{1,3}(?:\.\d{1,3}){3}(?:\/\d{1,2})?\b|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:lan|local|home|com|net|org|io)\b/gi) || []).map(x => x.toLowerCase())
export function isRepeatStep(step, cmds) {
  const s = String(step).toLowerCase()
  for (const c of cmds || []) {
    if (!c || !c.bin) continue
    const ct = cmdText(c)
    if (s.includes(ct)) return true
    const bin = String(c.bin).toLowerCase()
    const names = new RegExp('\\b' + bin.replace(/[^a-z0-9]/g, '.') + '\\b').test(s)
    const generic = /\b(scan|scanning|sweep|ping sweep|host discovery)\b/.test(s) && !OTHER_TOOLS.test(s) && !/\bnmap\b|\bfping\b|\bmasscan\b/.test(s.replace(new RegExp('\\b' + bin + '\\b', 'g'), ''))
    if (!names && !generic) continue
    const haveFlags = new Set(flagsIn(ct)), haveTargets = targetsIn(ct)
    const newFlag = flagsIn(s).some(fl => !haveFlags.has(fl))
    const newTarget = targetsIn(s).some(t => !haveTargets.includes(t) && !haveTargets.some(h => h.includes('/') && sameNet(h, t)))
    if (!newFlag && !newTarget) return true
  }
  return false
}
// a single host inside the subnet that was swept is a NEW target, so only an identical network counts as the same
function sameNet(a, b) { return a === b }
export function dropRepeatSteps(steps, cmds) { return (steps || []).filter(x => !isRepeatStep(x, cmds)) }

const safeHost = h => (/^[A-Za-z0-9._:-]+$/.test(h) ? h : '')
function hostAddr(name) { const m = String(name).match(/\(([^)]+)\)\s*$/); return safeHost(m ? m[1] : String(name).trim()) }
// Concrete, different follow-ups built from the real nmap result (used when the model's steps were repeats or missing)
export function nmapFollowUps(obs, cmds) {
  const hosts = parseNmapHosts(obs); if (!hosts) return []
  const last = [...(cmds || [])].reverse().find(c => c && c.bin === 'nmap'); if (!last) return []
  const a = (last.args || []).map(String), has = fl => a.includes(fl)
  const out = []
  const withOpen = hosts.filter(h => h.ports.some(p => p.state === 'open'))
  const up = hosts.filter(h => h.up)
  if (!withOpen.length && up.length && (has('-sn') || has('-sP'))) {
    const t = hostAddr(up[0].name); if (t) out.push('Look at what one live host is running: nmap -sV ' + t)
    return out
  }
  const h = withOpen[0] || up[0]; if (!h) return out
  const t = hostAddr(h.name); if (!t) return out
  const open = h.ports.filter(p => p.state === 'open' && p.proto === 'tcp').map(p => p.port)
  if (open.length && !a.includes('-sC') && !a.includes('-A')) out.push('Run the default NSE scripts on the open ports: nmap -sC -p ' + open.slice(0, 12).join(',') + ' ' + t)
  if (!a.some(x => x === '-p-' || x === '-p1-65535' || x === '-p 1-65535')) out.push('Check every TCP port, not just the common ones: nmap -p- ' + t)
  if (!a.includes('-sV') && !a.includes('-A') && open.length) out.push('Identify the service versions: nmap -sV -p ' + open.slice(0, 12).join(',') + ' ' + t)
  return out
}
// Final list for the analysis: the model's steps minus repeats, topped up from the real result to at least two.
export function finalNextSteps(modelSteps, cmds, obs, limit = 3, minSteps = 2) {
  const out = dropRepeatSteps(modelSteps, cmds)
  if (out.length < minSteps) {
    for (const x of nmapFollowUps(obs, cmds)) {
      if (out.length >= Math.max(minSteps, out.length) && out.length >= minSteps) break
      if (!isRepeatStep(x, cmds) && !out.some(k => nearDuplicate(k, x))) out.push(x)
    }
  }
  return out.slice(0, limit)
}
