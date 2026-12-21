import { constants } from 'node:fs'
import { access, mkdir, readFile, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { join } from 'node:path'

const directory = process.env.JOURNAL_DATA_DIR ?? './data'
const entry = join(directory, 'entry.txt')
const port = Number(process.env.JOURNAL_PORT ?? 7419)
await mkdir(directory, { recursive: true })

createServer(async (request, response) => {
  response.setHeader('Content-Type', 'text/plain; charset=utf-8')
  try {
    if (request.method === 'GET' && request.url === '/') {
      response.end('Counter Journal')
    } else if (request.method === 'GET' && request.url === '/readyz') {
      await access(directory, constants.R_OK | constants.W_OK)
      response.end('ready')
    } else if (request.method === 'GET' && request.url === '/entry') {
      response.end(await readFile(entry))
    } else if (request.method === 'PUT' && request.url === '/entry') {
      let body = ''
      request.setEncoding('utf8')
      for await (const chunk of request) {
        body += chunk
        if (body.length > 4096) {
          response.writeHead(413).end()
          return
        }
      }
      await writeFile(entry, body)
      response.writeHead(204).end()
    } else {
      response.writeHead(404).end()
    }
  } catch (error) {
    if (request.url === '/entry' && request.method === 'GET' && error.code === 'ENOENT') {
      response.end('')
    } else {
      response.writeHead(503).end('Journal data unavailable')
    }
  }
}).listen(port, '0.0.0.0')
