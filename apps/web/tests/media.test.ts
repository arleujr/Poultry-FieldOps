import { describe, expect, it } from 'vitest'
import { formatFileSize, optimizeImageForUpload } from '@/services/media'

describe('media preparation', () => {
  it('keeps small images and audio unchanged', async () => {
    const image = new File(['small'], 'photo.jpg', { type: 'image/jpeg' })
    const audio = new File(['audio'], 'note.ogg', { type: 'audio/ogg' })
    await expect(optimizeImageForUpload(image)).resolves.toBe(image)
    await expect(optimizeImageForUpload(audio)).resolves.toBe(audio)
  })

  it('formats file sizes for field feedback', () => {
    expect(formatFileSize(512)).toBe('512 B')
    expect(formatFileSize(2048)).toBe('2.0 KB')
    expect(formatFileSize(2 * 1024 * 1024)).toBe('2.0 MB')
  })
})
