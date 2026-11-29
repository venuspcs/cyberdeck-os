// Minimal Ollama stand-in: /api/tags, /api/version, /v1/chat/completions (stream + non-stream)
import http from 'node:http'
const port = +process.argv[2], models = process.argv.slice(3)
http.createServer((req, res) => {
  if (req.url === '/api/version') return res.end('{"version":"mock"}')
  if (req.url === '/api/tags') return res.end(JSON.stringify({ models: models.map(name => ({ name, size: 1, details: { parameter_size: '?' }, capabilities: ['completion', 'tools'] })) }))
  let b = ''; req.on('data', d => b += d); req.on('end', () => {
    const j = JSON.parse(b || '{}')
    if (req.url === '/api/pull') { res.writeHead(200); res.write(JSON.stringify({ status: 'pulling', total: 100, completed: 50 }) + '\n'); res.write(JSON.stringify({ status: 'pulling', total: 100, completed: 100 }) + '\n'); models.push(j.model); return res.end(JSON.stringify({ status: 'success' }) + '\n') }
    const text = `mock@${port} answered as ${j.model}`
    if (j.stream) { res.writeHead(200, { 'content-type': 'text/event-stream' }); res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: text } }] })}\n\n`); return res.end('data: [DONE]\n\n') }
    res.end(JSON.stringify({ choices: [{ message: { role: 'assistant', content: text } }] }))
  })
}).listen(port)
