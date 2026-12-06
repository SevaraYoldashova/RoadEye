import { useState } from 'react'
import { ImageOff } from 'lucide-react'
import type { Detection } from '../lib/types'
import { bboxToStyle } from '../lib/validation'
import { categoryColor } from '../lib/categories'
import { formatPercent } from '../lib/format'
import { Segmented } from './ui'

/**
 * Image viewer with an Original / Annotated toggle. On "Original" the detections are drawn
 * client-side from normalised bboxes; "Annotated" shows the server-rendered image as-is.
 */
export default function BboxImage({
  originalUrl,
  annotatedUrl,
  detections,
  activeIndex,
  onActive,
  alt,
}: {
  originalUrl: string | null
  annotatedUrl: string | null
  detections: Detection[]
  activeIndex: number | null
  onActive: (i: number | null) => void
  alt: string
}) {
  const [view, setView] = useState<'original' | 'annotated'>('original')
  const [failed, setFailed] = useState<string | null>(null)
  const showAnnotated = view === 'annotated' && annotatedUrl
  const src = showAnnotated ? annotatedUrl : originalUrl
  return (
    <div>
      {annotatedUrl && originalUrl && (
        <div className="mb-3">
          <Segmented
            label="Image view"
            value={view}
            onChange={setView}
            options={[
              { value: 'original', label: 'Original + boxes' },
              { value: 'annotated', label: 'Annotated by server' },
            ]}
          />
        </div>
      )}
      {!src || failed === src ? (
        <div className="flex h-56 flex-col items-center justify-center rounded-lg bg-canvas text-sm text-ink-500">
          <ImageOff className="mb-2 h-6 w-6 text-ink-300" aria-hidden />
          {src ? 'The image could not be loaded.' : 'No image stored for this report.'}
        </div>
      ) : (
        <div className="flex justify-center rounded-lg bg-ink/5">
          <div className="relative inline-block max-w-full">
            <img
              src={src}
              alt={alt}
              className="block max-h-[68vh] max-w-full rounded-lg object-contain"
              onError={() => setFailed(src)}
            />
            {!showAnnotated && (
              <div className="absolute inset-0" role="group" aria-label="Detected regions">
                {detections.map((d, i) => {
                  const c = categoryColor(d.category)
                  const active = activeIndex === i
                  return (
                    <div
                      key={i}
                      tabIndex={0}
                      role="img"
                      aria-label={`${d.category_label}, ${formatPercent(d.confidence)} confidence`}
                      onMouseEnter={() => onActive(i)}
                      onMouseLeave={() => onActive(null)}
                      onFocus={() => onActive(i)}
                      onBlur={() => onActive(null)}
                      className="absolute rounded-sm outline-none transition-[background-color,box-shadow] focus-visible:ring-2 focus-visible:ring-white"
                      style={{
                        ...bboxToStyle(d.bbox),
                        border: `2px solid ${c}`,
                        backgroundColor: active ? `${c}40` : `${c}14`,
                        boxShadow: active ? `0 0 0 2px #fff, 0 0 0 4px ${c}` : undefined,
                        zIndex: active ? 2 : 1,
                      }}
                    >
                      <span
                        className={`pointer-events-none absolute -top-[22px] left-[-2px] whitespace-nowrap rounded px-1.5 py-0.5 text-2xs font-semibold text-white ${
                          active ? 'opacity-100' : 'opacity-0'
                        } transition-opacity`}
                        style={{ backgroundColor: c }}
                      >
                        {d.category_label} {formatPercent(d.confidence)}
                      </span>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
