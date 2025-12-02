import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Camera, 
  Play, 
  Square, 
  Circle, 
  Download, 
  Settings,
  Wifi,
  WifiOff,
  Activity,
  Box
} from 'lucide-react'
import { Scene3D } from './components/Scene3D'
import { CameraPanel } from './components/CameraPanel'
import { ControlPanel } from './components/ControlPanel'
import { StatusBar } from './components/StatusBar'
import { CameraGrid } from './components/CameraGrid'
import { useStore } from './store'
import { useWebSocket } from './hooks/useWebSocket'

function App() {
  const [view, setView] = useState<'3d' | 'cameras' | 'split'>('split')
  const { isConnected, connect } = useWebSocket()
  const { systemStatus, fetchSystemStatus } = useStore()

  useEffect(() => {
    connect()
    fetchSystemStatus()
    const interval = setInterval(fetchSystemStatus, 2000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div className="h-screen w-screen flex flex-col bg-mocap-darker overflow-hidden">
      {/* Header */}
      <header className="h-14 bg-mocap-surface border-b border-mocap-border flex items-center justify-between px-6">
        <div className="flex items-center gap-4">
          <motion.div 
            className="flex items-center gap-2"
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
          >
            <Box className="w-6 h-6 text-mocap-accent" />
            <h1 className="font-display text-lg font-bold tracking-wider text-white">
              IMCT <span className="text-mocap-accent">MoCap</span>
            </h1>
          </motion.div>
          
          <div className="h-6 w-px bg-mocap-border" />
          
          {/* View toggles */}
          <div className="flex gap-1 bg-mocap-dark rounded-lg p-1">
            {(['3d', 'cameras', 'split'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                className={`px-3 py-1 rounded-md text-xs font-medium transition-all ${
                  view === v 
                    ? 'bg-mocap-accent text-mocap-dark' 
                    : 'text-gray-400 hover:text-white'
                }`}
              >
                {v.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-4">
          {/* Connection status */}
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs ${
            isConnected 
              ? 'bg-mocap-accent/10 text-mocap-accent' 
              : 'bg-mocap-error/10 text-mocap-error'
          }`}>
            {isConnected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
            {isConnected ? 'CONNECTED' : 'DISCONNECTED'}
          </div>

          {/* FPS indicator */}
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <Activity className="w-3 h-3" />
            <span>{systemStatus?.capture?.fps?.toFixed(1) || '0.0'} FPS</span>
          </div>

          <button className="p-2 rounded-lg hover:bg-mocap-surface-light transition-colors">
            <Settings className="w-5 h-5 text-gray-400" />
          </button>
        </div>
      </header>

      {/* Main content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left sidebar - Camera management */}
        <aside className="w-72 bg-mocap-surface border-r border-mocap-border flex flex-col">
          <CameraPanel />
        </aside>

        {/* Main viewport */}
        <main className="flex-1 relative grid-bg">
          <AnimatePresence mode="wait">
            {view === '3d' && (
              <motion.div
                key="3d"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="absolute inset-0"
              >
                <Scene3D />
              </motion.div>
            )}
            
            {view === 'cameras' && (
              <motion.div
                key="cameras"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="absolute inset-0 p-4"
              >
                <CameraGrid />
              </motion.div>
            )}
            
            {view === 'split' && (
              <motion.div
                key="split"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="absolute inset-0 grid grid-cols-2 gap-2 p-2"
              >
                <div className="rounded-lg overflow-hidden border border-mocap-border">
                  <Scene3D />
                </div>
                <div className="rounded-lg overflow-hidden border border-mocap-border bg-mocap-surface">
                  <CameraGrid compact />
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </main>

        {/* Right sidebar - Controls */}
        <aside className="w-80 bg-mocap-surface border-l border-mocap-border flex flex-col">
          <ControlPanel />
        </aside>
      </div>

      {/* Status bar */}
      <StatusBar />
    </div>
  )
}

export default App

