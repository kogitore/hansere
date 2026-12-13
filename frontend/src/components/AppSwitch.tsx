import { Switch, SwitchThumb } from '@ui-sdk/react/switch'
import type { ComponentProps } from 'react'

export function AppSwitch(props: ComponentProps<typeof Switch>) {
  return (
    <Switch {...props}>
      <SwitchThumb />
    </Switch>
  )
}
