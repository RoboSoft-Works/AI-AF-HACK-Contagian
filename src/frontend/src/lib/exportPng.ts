export interface LegendItem {
  label: string
  color: string
}

/** Render the first chart SVG inside `container`, plus a legend, to a PNG download. */
export function exportPng(container: HTMLElement, filename: string, legend: LegendItem[] = []) {
  const svg = container.querySelector('svg.recharts-surface')
  if (!svg) return
  const { width, height } = svg.getBoundingClientRect()
  const clone = svg.cloneNode(true) as SVGElement
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  clone.setAttribute('width', String(width))
  clone.setAttribute('height', String(height))

  const image = new Image()
  image.onload = () => {
    const scale = 2
    const canvas = document.createElement('canvas')
    canvas.width = width * scale
    canvas.height = (height + legend.length * 18 + 8) * scale
    const ctx = canvas.getContext('2d')!
    ctx.scale(scale, scale)
    ctx.fillStyle = '#161b22'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(image, 0, 0, width, height)
    ctx.font = '12px sans-serif'
    legend.forEach((item, i) => {
      const y = height + i * 18 + 6
      ctx.fillStyle = item.color
      ctx.fillRect(12, y, 10, 10)
      ctx.fillStyle = '#e6edf3'
      ctx.fillText(item.label, 28, y + 9)
    })
    const link = document.createElement('a')
    link.download = filename
    link.href = canvas.toDataURL('image/png')
    link.click()
  }
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(clone))}`
}
