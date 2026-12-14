import { useSyncExternalStore } from 'react'
import { setThinkingEnabled, subscribeThinking, thinkingState } from './config.ts'

export function useThinkingSwitch(): {
  checked: boolean
  forced: boolean
  setChecked: (checked: boolean) => void
} {
  const state = useSyncExternalStore(subscribeThinking, thinkingState)
  return {
    checked: state === 'on',
    forced: state === 'off-build' || state === 'off-reduced-motion',
    setChecked: setThinkingEnabled,
  }
}
