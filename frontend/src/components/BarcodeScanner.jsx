// Live barcode scanner.
//
// Why the old one didn't work: its <video> element only appeared AFTER the camera started,
// so the camera stream was attached to nothing and no frames were ever read.
// Here the <video> is always on the page (just hidden until the camera runs).
//
// How it reads barcodes, about 6 times a second:
//   1. If the browser has a built-in BarcodeDetector (Chrome on Android/Mac), use it — fast and accurate.
//   2. Otherwise copy the middle of the video frame onto a canvas and decode it with ZXing.
// A code must be read twice in a row and pass the EAN/UPC check digit before we accept it.
import { useEffect, useRef, useState } from 'react'
import { Camera, CameraOff } from 'lucide-react'
import {
  BarcodeFormat, BinaryBitmap, DecodeHintType, HTMLCanvasElementLuminanceSource, HybridBinarizer, MultiFormatReader,
} from '@zxing/library'
import { useApp } from '../AppContext'

const FORMATS = [BarcodeFormat.EAN_13, BarcodeFormat.EAN_8, BarcodeFormat.UPC_A, BarcodeFormat.UPC_E]
const NATIVE_FORMATS = ['ean_13', 'ean_8', 'upc_a', 'upc_e']
const SCAN_EVERY_MS = 160

// GS1 check digit — rejects most misreads
export function checksumOk(code) {
  if (!/^\d+$/.test(code) || ![8, 12, 13, 14].includes(code.length)) return false
  const digits = code.split('').map(Number)
  const check = digits.pop()
  const sum = digits.reverse().reduce((acc, d, i) => acc + d * (i % 2 === 0 ? 3 : 1), 0)
  return (10 - (sum % 10)) % 10 === check
}

function makeZxingReader() {
  const hints = new Map()
  hints.set(DecodeHintType.POSSIBLE_FORMATS, FORMATS)
  hints.set(DecodeHintType.TRY_HARDER, true)
  const reader = new MultiFormatReader()
  reader.setHints(hints)
  return reader
}

function decodeCanvas(reader, canvas) {
  try {
    const bitmap = new BinaryBitmap(new HybridBinarizer(new HTMLCanvasElementLuminanceSource(canvas)))
    return reader.decode(bitmap).getText()
  } catch {
    return null   // no barcode in this frame — normal
  }
}

async function makeNativeDetector() {
  if (!('BarcodeDetector' in window)) return null
  try {
    const supported = await window.BarcodeDetector.getSupportedFormats()
    const formats = NATIVE_FORMATS.filter((f) => supported.includes(f))
    return formats.length ? new window.BarcodeDetector({ formats }) : null
  } catch {
    return null
  }
}

// Decode a barcode from a photo file (used for "Upload a photo of the barcode")
export async function decodeImageFile(file) {
  const bitmap = await createImageBitmap(file)
  const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height))
  const reader = makeZxingReader()
  // try the photo as-is, then rotated 90° (barcode printed sideways)
  for (const rotate of [false, true]) {
    const canvas = document.createElement('canvas')
    const w = Math.round(bitmap.width * scale)
    const h = Math.round(bitmap.height * scale)
    canvas.width = rotate ? h : w
    canvas.height = rotate ? w : h
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (rotate) {
      ctx.translate(h, 0)
      ctx.rotate(Math.PI / 2)
    }
    ctx.drawImage(bitmap, 0, 0, w, h)
    const text = decodeCanvas(reader, canvas)
    if (text && checksumOk(text)) return text
  }
  return null
}

export default function BarcodeScanner({ onDetected, disabled }) {
  const { t } = useApp()
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const timerRef = useRef(null)
  const lastReadRef = useRef('')
  const [status, setStatus] = useState('idle')   // idle | starting | scanning | error
  const [error, setError] = useState('')

  const stop = () => {
    clearTimeout(timerRef.current)
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
    lastReadRef.current = ''
    setStatus('idle')
  }

  // Always release the camera when leaving the page
  useEffect(() => stop, [])

  const start = async () => {
    setError('')
    if (!window.isSecureContext) {
      setError(t('cameraNeedsHttps'))
      setStatus('error')
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError(t('cameraMissing'))
      setStatus('error')
      return
    }
    setStatus('starting')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } },
      })
      streamRef.current = stream
      const video = videoRef.current
      video.srcObject = stream
      await video.play()
      setStatus('scanning')
      scanLoop(video, await makeNativeDetector())
    } catch (err) {
      stop()
      const messages = { NotAllowedError: 'cameraDenied', SecurityError: 'cameraDenied', NotFoundError: 'cameraMissing', OverconstrainedError: 'cameraMissing', NotReadableError: 'cameraBusy' }
      setError(t(messages[err?.name] || 'cameraError'))
      setStatus('error')
    }
  }

  const scanLoop = (video, nativeDetector) => {
    const reader = makeZxingReader()
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d', { willReadFrequently: true })

    const tick = async () => {
      if (!streamRef.current) return
      let text = null
      if (video.readyState >= 2 && video.videoWidth) {
        if (nativeDetector) {
          try {
            const found = await nativeDetector.detect(video)
            text = found[0]?.rawValue || null
          } catch { /* ignore and fall back below */ }
        }
        if (!text) {
          // Only the middle of the frame (where the guide box is) — faster and fewer false reads
          const cropW = video.videoWidth * 0.8
          const cropH = video.videoHeight * 0.5
          const scale = Math.min(1, 960 / cropW)
          canvas.width = Math.round(cropW * scale)
          canvas.height = Math.round(cropH * scale)
          ctx.drawImage(video, (video.videoWidth - cropW) / 2, (video.videoHeight - cropH) / 2, cropW, cropH, 0, 0, canvas.width, canvas.height)
          text = decodeCanvas(reader, canvas)
        }
      }
      if (text && checksumOk(text)) {
        if (text === lastReadRef.current) {    // same code twice in a row -> accept
          navigator.vibrate?.(80)
          stop()
          onDetected(text)
          return
        }
        lastReadRef.current = text
      }
      timerRef.current = setTimeout(tick, SCAN_EVERY_MS)
    }
    tick()
  }

  const live = status === 'scanning' || status === 'starting'

  return (
    <div className="scanner">
      <div className={`viewfinder ${live ? 'live' : ''}`}>
        {/* The video element is ALWAYS rendered — that's the fix. */}
        <video ref={videoRef} playsInline muted autoPlay />
        {live && <div className="guide"><span className="laser" /></div>}
        {!live && (
          <button className="btn btn-primary btn-lg viewfinder-start" onClick={start} disabled={disabled}>
            <Camera size={20} /> {t('startCamera')}
          </button>
        )}
      </div>
      {live && (
        <div className="scanner-bar">
          <span>{t('pointAtBarcode')}</span>
          <button className="btn btn-ghost btn-sm" onClick={stop}><CameraOff size={16} /> {t('stopCamera')}</button>
        </div>
      )}
      {error && <div className="alert alert-warn">{error}</div>}
    </div>
  )
}
