import { LoaderCircle } from 'lucide-react'

export default function Spinner({ full, label }) {
  return (
    <div className={full ? 'spinner spinner-full' : 'spinner'}>
      <LoaderCircle className="spin" size={full ? 32 : 20} />
      {label && <span>{label}</span>}
    </div>
  )
}
