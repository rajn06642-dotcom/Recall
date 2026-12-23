const MAX_BYTES = 10 * 1024 * 1024
export const MAX_TEXT = 60000

async function readPdf(file) {
  const [pdf, worker] = await Promise.all([
    import('pdfjs-dist/legacy/build/pdf.mjs'),
    import('pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'),
  ])
  pdf.GlobalWorkerOptions.workerSrc = worker.default
  const task = pdf.getDocument({ data: await file.arrayBuffer(), isEvalSupported: false })
  try {
    const doc = await task.promise
    if (doc.numPages > 100) throw new Error('Please split the PDF into sections of up to 100 pages.')
    const pages = []
    const empty = []
    for (let i = 1; i <= doc.numPages; i++) {
      const page = await doc.getPage(i)
      const { items } = await page.getTextContent()
      const text = items.map(item => (item.str || '') + (item.hasEOL ? '\n' : '')).join('').trim()
      if (!text) empty.push(i)
      pages.push(text)
      page.cleanup()
    }
    return { text: pages.join('\n'), warning: empty.length ? 'No text found on pages ' + empty.join(', ') + '. Check for scanned images before analyzing.' : '' }
  } finally {
    await task.destroy()
  }
}

async function readDocx(file) {
  const { ZipReader, BlobReader } = await import('@zip.js/zip.js')
  const archive = new ZipReader(new BlobReader(file), { useWebWorkers: false })
  try {
    const entry = (await archive.getEntries()).find(e => e.filename === 'word/document.xml')
    if (!entry || entry.encrypted || entry.uncompressedSize > MAX_BYTES) throw new Error('Invalid or oversized DOCX.')
    const chunks = []
    let size = 0
    await entry.getData(new WritableStream({
      write(chunk) {
        size += chunk.length
        if (size > MAX_BYTES) throw new Error('Document too large.')
        chunks.push(chunk)
      },
    }), { checkSignature: true })
    const xml = await new Blob(chunks).text()
    if (/<!DOCTYPE/i.test(xml)) throw new Error('Unsupported document.')
    const doc = new DOMParser().parseFromString(xml, 'application/xml')
    if (doc.querySelector('parsererror')) throw new Error('Invalid XML.')
    const paragraphs = Array.from(doc.getElementsByTagNameNS('*', 'p'))
    const text = paragraphs.map(p => Array.from(p.getElementsByTagNameNS('*', '*'))
      .map(n => n.localName === 't' ? n.textContent : n.localName === 'tab' ? ' ' : ['br', 'cr'].includes(n.localName) ? '\n' : '')
      .join('')).join('\n')
    return { text }
  } finally {
    await archive.close()
  }
}

export async function readSyllabus(file) {
  if (file.size > MAX_BYTES) throw new Error('Choose a file smaller than 10 MB.')
  const ext = file.name.split('.').pop().toLowerCase()
  if (!['pdf', 'docx', 'txt', 'md'].includes(ext)) throw new Error('Choose a PDF, DOCX, TXT or Markdown file.')
  let result
  try {
    if (ext === 'pdf') result = await readPdf(file)
    else if (ext === 'docx') result = await readDocx(file)
    else result = { text: new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()) }
  } catch (error) {
    if (error.message?.startsWith('Please split')) throw error
    throw new Error('Could not read that file. Check the format, remove password protection or paste the text.')
  }
  const text = result.text.replace(/\r\n?/g, '\n').trim()
  if (!text || text.includes('\0')) throw new Error('No readable text found. Use a text-based document or run OCR on scanned pages.')
  return { ...result, text }
}
