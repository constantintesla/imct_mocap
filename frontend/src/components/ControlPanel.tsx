import { useState } from 'react'
import { motion } from 'framer-motion'
import { 
  Play, 
  Square, 
  Circle, 
  Download,
  Settings,
  Sliders,
  Activity,
  Users,
  Zap,
  Eye
} from 'lucide-react'
import { useStore } from '../store'
import { ReconstructionQuality } from './ReconstructionQuality'

export function ControlPanel() {
  const [exportFormat, setExportFormat] = useState('bvh')
  const [exportName, setExportName] = useState('capture')
  const [isExporting, setIsExporting] = useState(false)
  
  const {
    isCapturing,
    isRecording,
    systemStatus,
    startCapture,
    stopCapture,
    startRecording,
    stopRecording,
    exportRecording,
    poses3D
  } = useStore()
  
  const handleExport = async () => {
    setIsExporting(true)
    try {
      const filename = await exportRecording(exportFormat, exportName)
      // Trigger download
      window.open(`/api/export/download/${filename}`, '_blank')
    } catch (e) {
      console.error('Export failed:', e)
    }
    setIsExporting(false)
  }
  
  return (
    <>
      {/* Capture Control */}
      <div className="panel-header flex items-center gap-2">
        <Zap className="w-4 h-4" />
        <span>CAPTURE CONTROL</span>
      </div>
      
      <div className="p-4 border-b border-mocap-border">
        <div className="grid grid-cols-2 gap-3 mb-4">
          {!isCapturing ? (
            <motion.button
              whileTap={{ scale: 0.95 }}
              onClick={startCapture}
              className="col-span-2 flex items-center justify-center gap-2 px-4 py-3 bg-mocap-accent text-mocap-dark rounded-lg font-medium hover:bg-mocap-accent-dim transition-colors"
            >
              <Play className="w-5 h-5" />
              START CAPTURE
            </motion.button>
          ) : (
            <>
              <motion.button
                whileTap={{ scale: 0.95 }}
                onClick={stopCapture}
                className="flex items-center justify-center gap-2 px-4 py-3 bg-mocap-error text-white rounded-lg font-medium hover:bg-mocap-error/80 transition-colors"
              >
                <Square className="w-5 h-5" />
                STOP
              </motion.button>
              
              {!isRecording ? (
                <motion.button
                  whileTap={{ scale: 0.95 }}
                  onClick={startRecording}
                  className="flex items-center justify-center gap-2 px-4 py-3 bg-mocap-warning text-white rounded-lg font-medium hover:bg-mocap-warning/80 transition-colors"
                >
                  <Circle className="w-5 h-5 fill-current" />
                  RECORD
                </motion.button>
              ) : (
                <motion.button
                  whileTap={{ scale: 0.95 }}
                  onClick={stopRecording}
                  className="flex items-center justify-center gap-2 px-4 py-3 bg-mocap-error text-white rounded-lg font-medium recording-indicator"
                >
                  <Circle className="w-5 h-5 fill-current" />
                  RECORDING
                </motion.button>
              )}
            </>
          )}
        </div>
        
        {/* Stats */}
        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="bg-mocap-dark rounded-lg p-2">
            <div className="text-xs text-gray-500 mb-1">FRAMES</div>
            <div className="text-lg font-mono text-mocap-accent">
              {systemStatus?.capture?.frames || 0}
            </div>
          </div>
          <div className="bg-mocap-dark rounded-lg p-2">
            <div className="text-xs text-gray-500 mb-1">TRACKED</div>
            <div className="text-lg font-mono text-mocap-accent flex items-center justify-center gap-1">
              <Users className="w-4 h-4" />
              {poses3D.length}
            </div>
          </div>
          <div className="bg-mocap-dark rounded-lg p-2">
            <div className="text-xs text-gray-500 mb-1">FPS</div>
            <div className="text-lg font-mono text-mocap-accent">
              {(systemStatus?.capture?.fps || 0).toFixed(1)}
            </div>
          </div>
        </div>
      </div>
      
      {/* Export Section */}
      <div className="panel-header flex items-center gap-2">
        <Download className="w-4 h-4" />
        <span>EXPORT</span>
      </div>
      
      <div className="p-4 border-b border-mocap-border space-y-3">
        <div>
          <label className="block text-xs text-gray-400 mb-1">Filename</label>
          <input
            type="text"
            value={exportName}
            onChange={e => setExportName(e.target.value)}
            className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
            placeholder="capture_001"
          />
        </div>
        
        <div>
          <label className="block text-xs text-gray-400 mb-1">Format</label>
          <div className="grid grid-cols-2 gap-2">
            {['bvh', 'glb'].map((format) => (
              <button
                key={format}
                onClick={() => setExportFormat(format)}
                className={`px-3 py-2 rounded-lg text-sm uppercase transition-colors ${
                  exportFormat === format
                    ? 'bg-mocap-accent text-mocap-dark'
                    : 'bg-mocap-dark border border-mocap-border hover:border-mocap-accent/50'
                }`}
              >
                {format}
              </button>
            ))}
          </div>
        </div>
        
        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={handleExport}
          disabled={isExporting}
          className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-mocap-surface-light border border-mocap-border rounded-lg hover:border-mocap-accent transition-colors disabled:opacity-50"
        >
          <Download className="w-4 h-4" />
          {isExporting ? 'Exporting...' : 'Export Recording'}
        </motion.button>
      </div>
      
      {/* 3D Quality Panel */}
      <div className="panel-header flex items-center gap-2">
        <Eye className="w-4 h-4" />
        <span>3D QUALITY</span>
      </div>
      
      <div className="p-4 border-b border-mocap-border">
        <ReconstructionQuality />
      </div>
      
      {/* Detection Settings */}
      <div className="panel-header flex items-center gap-2">
        <Sliders className="w-4 h-4" />
        <span>DETECTION</span>
      </div>
      
      <div className="p-4 space-y-4 flex-1 overflow-y-auto">
        <div>
          <div className="flex justify-between items-center mb-2">
            <label className="text-xs text-gray-400">Confidence Threshold</label>
            <span className="text-xs text-mocap-accent">0.5</span>
          </div>
          <input
            type="range"
            min="0"
            max="1"
            step="0.1"
            defaultValue="0.5"
            className="w-full h-2 bg-mocap-dark rounded-lg appearance-none cursor-pointer accent-mocap-accent"
          />
        </div>
        
        <div>
          <div className="flex justify-between items-center mb-2">
            <label className="text-xs text-gray-400">Smoothing Window</label>
            <span className="text-xs text-mocap-accent">5 frames</span>
          </div>
          <input
            type="range"
            min="1"
            max="15"
            step="1"
            defaultValue="5"
            className="w-full h-2 bg-mocap-dark rounded-lg appearance-none cursor-pointer accent-mocap-accent"
          />
        </div>
        
        <div>
          <div className="flex justify-between items-center mb-2">
            <label className="text-xs text-gray-400">Min Cameras for 3D</label>
            <span className="text-xs text-mocap-accent">2</span>
          </div>
          <input
            type="range"
            min="2"
            max="8"
            step="1"
            defaultValue="2"
            className="w-full h-2 bg-mocap-dark rounded-lg appearance-none cursor-pointer accent-mocap-accent"
          />
        </div>
        
        <div className="pt-2">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              defaultChecked
              className="w-4 h-4 rounded bg-mocap-dark border-mocap-border accent-mocap-accent"
            />
            <span className="text-xs text-gray-400">Bone length constraints</span>
          </label>
        </div>
        
        <div>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              defaultChecked
              className="w-4 h-4 rounded bg-mocap-dark border-mocap-border accent-mocap-accent"
            />
            <span className="text-xs text-gray-400">RANSAC triangulation</span>
          </label>
        </div>
      </div>
    </>
  )
}

