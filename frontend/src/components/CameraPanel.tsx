import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Camera, 
  Plus, 
  Trash2, 
  Play, 
  Square, 
  RefreshCw,
  Video,
  Wifi,
  Layers,
  Settings2
} from 'lucide-react'
import { useStore } from '../store'
import { MultiCameraSetup } from './MultiCameraSetup'

interface AddCameraModalProps {
  isOpen: boolean
  onClose: () => void
}

function AddCameraModal({ isOpen, onClose }: AddCameraModalProps) {
  const [formData, setFormData] = useState({
    id: '',
    name: '',
    source: '0',
    protocol: 'usb',
    width: 1920,
    height: 1080,
    fps: 30
  })
  
  const { addCamera } = useStore()
  
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    await addCamera(formData)
    onClose()
    setFormData({
      id: '',
      name: '',
      source: '0',
      protocol: 'usb',
      width: 1920,
      height: 1080,
      fps: 30
    })
  }
  
  if (!isOpen) return null
  
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.9, opacity: 0 }}
        className="panel w-96 p-6"
        onClick={e => e.stopPropagation()}
      >
        <h3 className="font-display text-mocap-accent text-sm mb-4">ADD CAMERA</h3>
        
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs text-gray-400 mb-1">Camera ID</label>
            <input
              type="text"
              value={formData.id}
              onChange={e => setFormData({ ...formData, id: e.target.value })}
              className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
              placeholder="cam1"
              required
            />
          </div>
          
          <div>
            <label className="block text-xs text-gray-400 mb-1">Name</label>
            <input
              type="text"
              value={formData.name}
              onChange={e => setFormData({ ...formData, name: e.target.value })}
              className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
              placeholder="Front Camera"
              required
            />
          </div>
          
          <div>
            <label className="block text-xs text-gray-400 mb-1">Protocol</label>
            <select
              value={formData.protocol}
              onChange={e => setFormData({ ...formData, protocol: e.target.value })}
              className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
            >
              <option value="usb">USB Camera</option>
              <option value="rtsp">RTSP Stream</option>
              <option value="http">HTTP Stream</option>
            </select>
          </div>
          
          <div>
            <label className="block text-xs text-gray-400 mb-1">
              {formData.protocol === 'usb' ? 'Device Index' : 'Stream URL'}
            </label>
            <input
              type="text"
              value={formData.source}
              onChange={e => setFormData({ ...formData, source: e.target.value })}
              className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
              placeholder={formData.protocol === 'usb' ? '0' : 'rtsp://...'}
              required
            />
          </div>
          
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs text-gray-400 mb-1">Width</label>
              <input
                type="number"
                value={formData.width}
                onChange={e => setFormData({ ...formData, width: parseInt(e.target.value) })}
                className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">Height</label>
              <input
                type="number"
                value={formData.height}
                onChange={e => setFormData({ ...formData, height: parseInt(e.target.value) })}
                className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1">FPS</label>
              <input
                type="number"
                value={formData.fps}
                onChange={e => setFormData({ ...formData, fps: parseInt(e.target.value) })}
                className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
              />
            </div>
          </div>
          
          <div className="flex gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 px-4 py-2 bg-mocap-dark border border-mocap-border rounded-lg text-sm hover:bg-mocap-surface-light transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="flex-1 px-4 py-2 bg-mocap-accent text-mocap-dark rounded-lg text-sm font-medium hover:bg-mocap-accent-dim transition-colors"
            >
              Add Camera
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}

export function CameraPanel() {
  const [showAddModal, setShowAddModal] = useState(false)
  const [showMultiSetup, setShowMultiSetup] = useState(false)
  const { 
    cameras, 
    selectedCamera,
    fetchCameras, 
    selectCamera,
    removeCamera,
    startCamera,
    stopCamera,
    startAllCameras,
    stopAllCameras
  } = useStore()
  
  useEffect(() => {
    fetchCameras()
    const interval = setInterval(fetchCameras, 3000)
    return () => clearInterval(interval)
  }, [fetchCameras])
  
  const activeCameras = cameras.filter(c => c.is_running).length
  
  return (
    <>
      <div className="panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Camera className="w-4 h-4" />
          <span>CAMERAS</span>
        </div>
        <span className="text-xs text-gray-500">{activeCameras}/{cameras.length}</span>
      </div>
      
      <div className="p-3 border-b border-mocap-border space-y-2">
        {/* Multi-camera setup button */}
        <button
          onClick={() => setShowMultiSetup(true)}
          className="w-full flex items-center justify-center gap-2 px-3 py-2.5 bg-gradient-to-r from-mocap-accent/20 to-mocap-accent/10 border border-mocap-accent/30 text-mocap-accent rounded-lg text-xs font-medium hover:from-mocap-accent/30 hover:to-mocap-accent/20 transition-all"
        >
          <Layers className="w-4 h-4" />
          Multi-Camera Setup
        </button>
        
        <div className="flex gap-2">
          <button
            onClick={() => setShowAddModal(true)}
            className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-mocap-dark rounded-lg text-xs hover:bg-mocap-surface-light transition-colors"
          >
            <Plus className="w-3 h-3" />
            Add
          </button>
          <button
            onClick={startAllCameras}
            className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-mocap-accent/10 text-mocap-accent rounded-lg text-xs hover:bg-mocap-accent/20 transition-colors"
          >
            <Play className="w-3 h-3" />
            Start All
          </button>
          <button
            onClick={stopAllCameras}
            className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-mocap-error/10 text-mocap-error rounded-lg text-xs hover:bg-mocap-error/20 transition-colors"
          >
            <Square className="w-3 h-3" />
            Stop All
          </button>
        </div>
      </div>
      
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        <AnimatePresence>
          {cameras.map((camera) => (
            <motion.div
              key={camera.id}
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className={`p-3 rounded-lg border cursor-pointer transition-all ${
                selectedCamera === camera.id
                  ? 'bg-mocap-accent/10 border-mocap-accent'
                  : 'bg-mocap-dark border-mocap-border hover:border-mocap-accent/50'
              }`}
              onClick={() => selectCamera(camera.id)}
            >
              <div className="flex items-start justify-between mb-2">
                <div className="flex items-center gap-2">
                  <div className={`w-2 h-2 rounded-full ${
                    camera.is_running ? 'bg-mocap-accent' : 'bg-gray-600'
                  }`} />
                  <span className="font-medium text-sm">{camera.name}</span>
                </div>
                <span className="text-xs text-gray-500 font-mono">{camera.id}</span>
              </div>
              
              <div className="flex items-center gap-4 text-xs text-gray-400 mb-3">
                <span>{camera.width}×{camera.height}</span>
                <span>{camera.fps} fps</span>
                <span className="uppercase">{camera.protocol}</span>
              </div>
              
              {camera.is_running && (
                <div className="flex items-center gap-2 text-xs text-mocap-accent mb-3">
                  <Video className="w-3 h-3" />
                  <span>{camera.frame_count.toLocaleString()} frames</span>
                </div>
              )}
              
              <div className="flex gap-2">
                {camera.is_running ? (
                  <button
                    onClick={(e) => { e.stopPropagation(); stopCamera(camera.id); }}
                    className="flex-1 flex items-center justify-center gap-1 px-2 py-1.5 bg-mocap-error/10 text-mocap-error rounded text-xs hover:bg-mocap-error/20 transition-colors"
                  >
                    <Square className="w-3 h-3" />
                    Stop
                  </button>
                ) : (
                  <button
                    onClick={(e) => { e.stopPropagation(); startCamera(camera.id); }}
                    className="flex-1 flex items-center justify-center gap-1 px-2 py-1.5 bg-mocap-accent/10 text-mocap-accent rounded text-xs hover:bg-mocap-accent/20 transition-colors"
                  >
                    <Play className="w-3 h-3" />
                    Start
                  </button>
                )}
                <button
                  onClick={(e) => { e.stopPropagation(); removeCamera(camera.id); }}
                  className="px-2 py-1.5 bg-mocap-dark rounded text-xs text-gray-400 hover:text-mocap-error hover:bg-mocap-error/10 transition-colors"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        
        {cameras.length === 0 && (
          <div className="text-center py-8 text-gray-500">
            <Camera className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p className="text-sm">No cameras configured</p>
            <p className="text-xs">Click "Add" to add a camera</p>
          </div>
        )}
      </div>
      
      <AddCameraModal isOpen={showAddModal} onClose={() => setShowAddModal(false)} />
      <MultiCameraSetup isOpen={showMultiSetup} onClose={() => setShowMultiSetup(false)} />
    </>
  )
}

