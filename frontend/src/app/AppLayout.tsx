import { Outlet } from 'react-router'
import { ViewTransition } from '../thinking/index.ts'
import { ToastProvider } from '../components/ToastProvider.tsx'
import { SidePanel } from './SidePanel.tsx'
import { TopNav } from './TopNav.tsx'

export function AppLayout() {
  return (
    <ToastProvider>
      <div className="shell">
        <TopNav />
        <div className="shell-body">
          <SidePanel />
          <main className="shell-main">
            <ViewTransition>
              <Outlet />
            </ViewTransition>
          </main>
        </div>
      </div>
    </ToastProvider>
  )
}
