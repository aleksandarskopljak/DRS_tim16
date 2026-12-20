import { useEffect, useState } from 'react'
import { getTrailImage } from '../api/trails'
import { tokenRevision } from '../services/token'

export function TrailPlaceholder() {
  return <div className="trails-placeholder" aria-hidden="true">
    <svg viewBox="0 0 120 64" width="120" height="64">
      <path d="M4 60 L38 18 L54 36 L72 10 L116 60 Z" fill="rgba(255,255,255,.22)" />
      <path d="M64 21 L72 10 L80 21 L76 19 L72 23 L68 19 Z" fill="#fff" />
      <path d="M32 26 L38 18 L44 25 L41 24 L38 27 L35 24 Z" fill="#fff" />
      <circle cx="98" cy="16" r="6" fill="#FFE492" />
    </svg>
  </div>
}

// The image route needs the Bearer token, so the picture is fetched as a Blob.
export function TrailImage({ id, revision, name }: { id: number; revision: number; name: string }) {
  const [url, setUrl] = useState('')
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let active = true
    let src: string | undefined
    getTrailImage(id).then(blob => {
      if (!active || tokenRevision() !== revision) return
      src = URL.createObjectURL(blob)
      setUrl(src)
    }).catch(() => {
      if (active && tokenRevision() === revision) setFailed(true)
    })
    return () => {
      active = false
      if (src) URL.revokeObjectURL(src)
    }
  }, [id, revision])
  if (failed || !url) return <div className="trails-media-state">
    <TrailPlaceholder />
    <span role={failed ? 'alert' : 'status'}>{failed ? 'Slika nije dostupna.' : 'Učitavanje slike…'}</span>
  </div>
  return <img className="trails-photo" src={url} alt={'Fotografija staze ' + name}
    onError={() => setFailed(true)} />
}
