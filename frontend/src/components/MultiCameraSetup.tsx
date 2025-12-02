import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Camera, 
  Plus, 
  Search,
  Check,
  X,
  RefreshCw,
  Wifi,
  Usb,
  Globe,
  AlertTriangle,
  Sparkles
} from 'lucide-react'
import { useStore } from '../store'

interface DetectedCamera {
  index: number
  width: number
  height: number
  fps: number
  backend: string
}

interface MultiCameraSetupProps {
  isOpen: boolean
  onClose: () => void
}

export function MultiCameraSetup({ isOpen, onClose }: MultiCameraSetupProps) {
  const [detectedCameras, setDetectedCameras] = useState<DetectedCamera[]>([])
  const [selectedCameras, setSelectedCameras] = useState<Set<number>>(new Set())
  const [isScanning, setIsScanning] = useState(false)
  const [rtspUrl, setRtspUrl] = useState('')
  const [httpUrl, setHttpUrl] = useState('')
  const [setupMode, setSetupMode] = useState<'usb' | 'rtsp' | 'http'>('usb')
  
  const { addCamera, cameras } = useStore()
  
  const scanUSBCameras = async () => {
    setIsScanning(true)
    try {
      const res = await fetch('/api/cameras/detect/usb')
      const data = await res.json()
      setDetectedCameras(data)
    } catch (e) {
      console.error('Failed to scan cameras:', e)
    }
    setIsScanning(false)
  }
  
  useEffect(() => {
    if (isOpen && setupMode === 'usb') {
      scanUSBCameras()
    }
  }, [isOpen, setupMode])
  
  const toggleCamera = (index: number) => {
    const newSelected = new Set(selectedCameras)
    if (newSelected.has(index)) {
      newSelected.delete(index)
    } else {
      newSelected.add(index)
    }
    setSelectedCameras(newSelected)
  }
  
  const addSelectedCameras = async () => {
    const existingIds = new Set(cameras.map(c => c.id))
    
    for (const index of selectedCameras) {
      const cam = detectedCameras.find(c => c.index === index)
      if (!cam) continue
      
      // Generate unique ID
      let id = `cam${index}`
      let counter = 1
      while (existingIds.has(id)) {
        id = `cam${index}_${counter}`
        counter++
      }
      
      await addCamera({
        id,
        name: `Camera ${index + 1}`,
        source: String(index),
        protocol: 'usb',
        width: cam.width || 1920,
        height: cam.height || 1080,
        fps: cam.fps || 30
      })
      
      existingIds.add(id)
    }
    
    setSelectedCameras(new Set())
    onClose()
  }
  
  const addNetworkCamera = async (protocol: 'rtsp' | 'http') => {
    const url = protocol === 'rtsp' ? rtspUrl : httpUrl
    if (!url) return
    
    const existingCount = cameras.filter(c => c.protocol === protocol).length
    const id = `${protocol}${existingCount + 1}`
    
    await addCamera({
      id,
      name: `${protocol.toUpperCase()} Camera ${existingCount + 1}`,
      source: url,
      protocol,
      width: 1920,
      height: 1080,
      fps: 30
    })
    
    if (protocol === 'rtsp') setRtspUrl('')
    else setHttpUrl('')
    
    onClose()
  }
  
  if (!isOpen) return null
  
  // Calculate optimal camera count recommendation
  const totalCameras = cameras.length + selectedCameras.size
  const getRecommendation = () => {
    if (totalCameras < 2) return { color: 'text-mocap-error', text: 'Минимум 2 камеры для 3D' }
    if (totalCameras < 3) return { color: 'text-mocap-warning', text: 'Базовая 3D точность' }
    if (totalCameras < 4) return { color: 'text-yellow-500', text: 'Хорошая точность' }
    if (totalCameras < 6) return { color: 'text-mocap-accent', text: 'Отличная точность' }
    return { color: 'text-mocap-accent', text: 'Максимальная точность' }
  }
  
  const recommendation = getRecommendation()
  
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.9, opacity: 0 }}
        className="panel w-[600px] max-h-[80vh] overflow-hidden flex flex-col"
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <div className="panel-header flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Camera className="w-4 h-4" />
            <span>MULTI-CAMERA SETUP</span>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>
        
        {/* Camera count indicator */}
        <div className="p-4 border-b border-mocap-border bg-mocap-dark/50">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-400">Камер в системе:</span>
            <div className="flex items-center gap-2">
              {[...Array(8)].map((_, i) => (
                <div
                  key={i}
                  className={`w-6 h-6 rounded-full border-2 flex items-center justify-center text-xs font-bold transition-all ${
                    i < cameras.length
                      ? 'bg-mocap-accent border-mocap-accent text-mocap-dark'
                      : i < totalCameras
                        ? 'bg-mocap-accent/30 border-mocap-accent/50 text-mocap-accent'
                        : 'border-mocap-border text-gray-600'
                  }`}
                >
                  {i + 1}
                </div>
              ))}
            </div>
          </div>
          <div className={`flex items-center gap-2 text-sm ${recommendation.color}`}>
            <Sparkles className="w-4 h-4" />
            <span>{recommendation.text}</span>
          </div>
        </div>
        
        {/* Mode tabs */}
        <div className="flex border-b border-mocap-border">
          {[
            { mode: 'usb' as const, icon: Usb, label: 'USB Камеры' },
            { mode: 'rtsp' as const, icon: Wifi, label: 'RTSP Поток' },
            { mode: 'http' as const, icon: Globe, label: 'HTTP Поток' },
          ].map(({ mode, icon: Icon, label }) => (
            <button
              key={mode}
              onClick={() => setSetupMode(mode)}
              className={`flex-1 flex items-center justify-center gap-2 py-3 text-sm transition-colors ${
                setupMode === mode
                  ? 'bg-mocap-accent/10 text-mocap-accent border-b-2 border-mocap-accent'
                  : 'text-gray-400 hover:text-white hover:bg-mocap-surface-light'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </div>
        
        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4">
          {setupMode === 'usb' && (
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <span className="text-sm text-gray-400">
                  Найдено камер: {detectedCameras.length}
                </span>
                <button
                  onClick={scanUSBCameras}
                  disabled={isScanning}
                  className="flex items-center gap-2 px-3 py-1.5 bg-mocap-dark rounded-lg text-xs hover:bg-mocap-surface-light transition-colors disabled:opacity-50"
                >
                  <RefreshCw className={`w-3 h-3 ${isScanning ? 'animate-spin' : ''}`} />
                  {isScanning ? 'Сканирование...' : 'Обновить'}
                </button>
              </div>
              
              {detectedCameras.length === 0 && !isScanning ? (
                <div className="text-center py-8 text-gray-500">
                  <AlertTriangle className="w-8 h-8 mx-auto mb-2 opacity-50" />
                  <p className="text-sm">USB камеры не найдены</p>
                  <p className="text-xs">Подключите камеры и нажмите "Обновить"</p>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3">
                  {detectedCameras.map((cam) => {
                    const isSelected = selectedCameras.has(cam.index)
                    const isAlreadyAdded = cameras.some(c => 
                      c.protocol === 'usb' && c.source === String(cam.index)
                    )
                    
                    return (
                      <motion.div
                        key={cam.index}
                        whileHover={{ scale: isAlreadyAdded ? 1 : 1.02 }}
                        whileTap={{ scale: isAlreadyAdded ? 1 : 0.98 }}
                        onClick={() => !isAlreadyAdded && toggleCamera(cam.index)}
                        className={`relative p-4 rounded-lg border cursor-pointer transition-all ${
                          isAlreadyAdded
                            ? 'bg-mocap-surface-light border-mocap-border opacity-50 cursor-not-allowed'
                            : isSelected
                              ? 'bg-mocap-accent/10 border-mocap-accent'
                              : 'bg-mocap-dark border-mocap-border hover:border-mocap-accent/50'
                        }`}
                      >
                        {isSelected && (
                          <div className="absolute top-2 right-2 w-5 h-5 bg-mocap-accent rounded-full flex items-center justify-center">
                            <Check className="w-3 h-3 text-mocap-dark" />
                          </div>
                        )}
                        
                        {isAlreadyAdded && (
                          <div className="absolute top-2 right-2 text-xs text-gray-500">
                            Добавлена
                          </div>
                        )}
                        
                        <div className="flex items-center gap-3 mb-2">
                          <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${
                            isSelected ? 'bg-mocap-accent' : 'bg-mocap-surface'
                          }`}>
                            <Camera className={`w-5 h-5 ${isSelected ? 'text-mocap-dark' : 'text-gray-400'}`} />
                          </div>
                          <div>
                            <div className="font-medium">Camera {cam.index}</div>
                            <div className="text-xs text-gray-500">{cam.backend}</div>
                          </div>
                        </div>
                        
                        <div className="grid grid-cols-2 gap-2 text-xs text-gray-400">
                          <div>
                            <span className="text-gray-600">Разрешение:</span>
                            <div className="text-white">{cam.width}×{cam.height}</div>
                          </div>
                          <div>
                            <span className="text-gray-600">FPS:</span>
                            <div className="text-white">{cam.fps}</div>
                          </div>
                        </div>
                      </motion.div>
                    )
                  })}
                </div>
              )}
            </div>
          )}
          
          {setupMode === 'rtsp' && (
            <div className="space-y-4">
              <p className="text-sm text-gray-400">
                Добавьте IP камеру по RTSP протоколу для расширения системы
              </p>
              
              <div>
                <label className="block text-xs text-gray-400 mb-1">RTSP URL</label>
                <input
                  type="text"
                  value={rtspUrl}
                  onChange={e => setRtspUrl(e.target.value)}
                  className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
                  placeholder="rtsp://admin:password@192.168.1.100:554/stream"
                />
              </div>
              
              <div className="bg-mocap-dark/50 rounded-lg p-3 text-xs text-gray-500">
                <p className="font-medium text-gray-400 mb-1">Примеры URL:</p>
                <ul className="space-y-1">
                  <li>• Hikvision: rtsp://admin:pass@ip:554/Streaming/Channels/101</li>
                  <li>• Dahua: rtsp://admin:pass@ip:554/cam/realmonitor?channel=1</li>
                  <li>• Generic: rtsp://ip:554/stream</li>
                </ul>
              </div>
              
              <button
                onClick={() => addNetworkCamera('rtsp')}
                disabled={!rtspUrl}
                className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-mocap-accent text-mocap-dark rounded-lg font-medium hover:bg-mocap-accent-dim transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Plus className="w-4 h-4" />
                Добавить RTSP камеру
              </button>
            </div>
          )}
          
          {setupMode === 'http' && (
            <div className="space-y-4">
              <p className="text-sm text-gray-400">
                Добавьте камеру по HTTP/MJPEG потоку
              </p>
              
              <div>
                <label className="block text-xs text-gray-400 mb-1">HTTP URL</label>
                <input
                  type="text"
                  value={httpUrl}
                  onChange={e => setHttpUrl(e.target.value)}
                  className="w-full bg-mocap-dark border border-mocap-border rounded-lg px-3 py-2 text-sm focus:border-mocap-accent focus:outline-none"
                  placeholder="http://192.168.1.100:8080/video"
                />
              </div>
              
              <button
                onClick={() => addNetworkCamera('http')}
                disabled={!httpUrl}
                className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-mocap-accent text-mocap-dark rounded-lg font-medium hover:bg-mocap-accent-dim transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Plus className="w-4 h-4" />
                Добавить HTTP камеру
              </button>
            </div>
          )}
        </div>
        
        {/* Footer */}
        {setupMode === 'usb' && selectedCameras.size > 0 && (
          <div className="p-4 border-t border-mocap-border bg-mocap-surface">
            <button
              onClick={addSelectedCameras}
              className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-mocap-accent text-mocap-dark rounded-lg font-medium hover:bg-mocap-accent-dim transition-colors"
            >
              <Plus className="w-4 h-4" />
              Добавить {selectedCameras.size} камер{selectedCameras.size === 1 ? 'у' : selectedCameras.size < 5 ? 'ы' : ''}
            </button>
          </div>
        )}
      </motion.div>
    </motion.div>
  )
}

