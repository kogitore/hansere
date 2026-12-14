import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useCurrentUser } from '../app/AuthProvider.tsx'

export function ProductLink({ productId, children }: { productId: number; children: ReactNode }) {
  const user = useCurrentUser()
  if (user.role !== 'core') return children
  return <Link to={`/products/${productId}`}>{children}</Link>
}
