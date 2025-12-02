import { useStore } from '../store'
import { Activity, HardDrive, Cpu, Clock } from 'lucide-react'

export function StatusBar() {
  const { systemStatus, isCapturing, isRecording } = useStore()
  
  const formatTime = () => {
    const now = new Date()
    return now.toLocaleTimeString('en-US', { hour12: false })
  }
  
  return (
    <footer className="h-8 bg-mocap-surface border-t border-mocap-border flex items-center justify-between px-4 text-xs">
      <div className="flex items-center gap-6">
        {/* Status */}
        <div className="flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${
            isRecording 
              ? 'bg-mocap-error recording-indicator' 
              : isCapturing 
                ? 'bg-mocap-accent' 
                : 'bg-gray-600'
          }`} />
          <span className="text-gray-400">
            {isRecording ? 'RECORDING' : isCapturing ? 'CAPTURING' : 'IDLE'}
          </span>
        </div>
        
        {/* Cameras */}
        <div className="flex items-center gap-2 text-gray-500">
          <span>Cameras:</span>
          <span className="text-mocap-accent">
            {systemStatus?.cameras?.active || 0}/{systemStatus?.cameras?.configured || 0}
          </span>
        </div>
        
        {/* WebSocket connections */}
        <div className="flex items-center gap-2 text-gray-500">
          <span>WS Clients:</span>
          <span className="text-mocap-accent">
            {systemStatus?.websocket?.all || 0}
          </span>
        </div>
      </div>
      
      <div className="flex items-center gap-6">
        {/* Performance */}
        <div className="flex items-center gap-2 text-gray-500">
          <Cpu className="w-3 h-3" />
          <span>GPU: CUDA</span>
        </div>
        
        {/* Frames processed */}
        <div className="flex items-center gap-2 text-gray-500">
          <Activity className="w-3 h-3" />
          <span>{(systemStatus?.capture?.frames || 0).toLocaleString()} frames</span>
        </div>
        
        {/* Time */}
        <div className="flex items-center gap-2 text-gray-500">
          <Clock className="w-3 h-3" />
          <span className="font-mono">{formatTime()}</span>
        </div>
      </div>
    </footer>
  )
}

