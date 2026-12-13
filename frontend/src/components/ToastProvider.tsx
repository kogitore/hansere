import { createToaster, Toast, ToastDescription, ToastRegion, ToastTitle } from '@ui-sdk/react/toast'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

function makeToaster() {
  return createToaster()
}

type AppToaster = ReturnType<typeof makeToaster>

const ToastContext = createContext<AppToaster | null>(null)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toaster] = useState(() => createToaster())
  useEffect(() => () => toaster.dismiss(), [toaster])
  return (
    <ToastContext.Provider value={toaster}>
      {children}
      <ToastRegion toaster={toaster}>
        {() => (
          <Toast>
            <ToastTitle />
            <ToastDescription />
          </Toast>
        )}
      </ToastRegion>
    </ToastContext.Provider>
  )
}

export function useToaster(): AppToaster {
  const toaster = useContext(ToastContext)
  if (toaster === null) throw new Error('Toast provider is missing')
  return toaster
}
