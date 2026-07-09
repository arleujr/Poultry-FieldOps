const DEFAULT_MAX_BYTES = 1_500_000
const DEFAULT_MAX_DIMENSION = 1_600

function optimizedName(name: string): string {
  const stem = name.replace(/\.[^.]+$/, '') || 'photo'
  return `${stem}-optimized.webp`
}

export async function optimizeImageForUpload(
  file: File,
  maxBytes = DEFAULT_MAX_BYTES,
  maxDimension = DEFAULT_MAX_DIMENSION,
): Promise<File> {
  if (!file.type.startsWith('image/') || file.size <= maxBytes) return file

  const bitmap = await createImageBitmap(file)
  try {
    const scale = Math.min(1, maxDimension / Math.max(bitmap.width, bitmap.height))
    const width = Math.max(1, Math.round(bitmap.width * scale))
    const height = Math.max(1, Math.round(bitmap.height * scale))
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const context = canvas.getContext('2d')
    if (!context) return file
    context.drawImage(bitmap, 0, 0, width, height)
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/webp', 0.82))
    if (!blob || blob.size >= file.size) return file
    return new File([blob], optimizedName(file.name), { type: blob.type, lastModified: file.lastModified })
  } finally {
    bitmap.close()
  }
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
