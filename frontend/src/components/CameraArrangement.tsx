import { useMemo } from 'react'
import { motion } from 'framer-motion'
import { Camera, User, ArrowRight } from 'lucide-react'
import { useStore } from '../store'

interface CameraArrangementProps {
  compact?: boolean
}

export function CameraArrangement({ compact }: CameraArrangementProps) {
  const { cameras } = useStore()
  
  const activeCameras = cameras.filter(c => c.is_running)
  const numCameras = activeCameras.length
  
  // Calculate camera positions in a circle
  const cameraPositions = useMemo(() => {
    return activeCameras.map((cam, idx) => {
      const angle = (idx / Math.max(numCameras, 1)) * Math.PI * 2 - Math.PI / 2
      const radius = compact ? 35 : 45
      return {
        id: cam.id,
        name: cam.name,
        x: 50 + Math.cos(angle) * radius,
        y: 50 + Math.sin(angle) * radius,
        angle: (angle * 180 / Math.PI) + 90 // Point towards center
      }
    })
  }, [activeCameras, numCameras, compact])
  
  // Suggested positions for optimal coverage
  const suggestedPositions = useMemo(() => {
    const optimal = 4
    const current = numCameras
    const needed = optimal - current
    
    if (needed <= 0) return []
    
    const suggestions = []
    for (let i = 0; i < Math.min(needed, 4 - current); i++) {
      // Find gaps in current coverage
      const existingAngles = cameraPositions.map((_, idx) => (idx / numCameras) * 360)
      const targetAngle = (current + i) / optimal * 360
      
      const radius = compact ? 35 : 45
      const angleRad = (targetAngle - 90) * Math.PI / 180
      
      suggestions.push({
        x: 50 + Math.cos(angleRad) * radius,
        y: 50 + Math.sin(angleRad) * radius,
        label: `Камера ${current + i + 1}`
      })
    }
    
    return suggestions
  }, [numCameras, cameraPositions, compact])
  
  const size = compact ? 120 : 180
  
  return (
    <div className="flex flex-col items-center">
      <svg 
        width={size} 
        height={size} 
        viewBox="0 0 100 100"
        className="overflow-visible"
      >
        {/* Coverage area */}
        <circle
          cx="50"
          cy="50"
          r={compact ? 38 : 48}
          fill="none"
          stroke="currentColor"
          strokeWidth="0.5"
          strokeDasharray="2,2"
          className="text-mocap-border"
        />
        
        {/* Capture zone */}
        <circle
          cx="50"
          cy="50"
          r="15"
          fill="rgba(0, 255, 136, 0.1)"
          stroke="currentColor"
          strokeWidth="1"
          className="text-mocap-accent/30"
        />
        
        {/* Subject in center */}
        <g transform="translate(50, 50)">
          <circle r="8" fill="rgba(0, 255, 136, 0.2)" />
          <User className="w-4 h-4 text-mocap-accent" x="-6" y="-6" />
        </g>
        
        {/* Camera field of view lines */}
        {cameraPositions.map((pos, idx) => (
          <g key={`fov-${pos.id}`}>
            <line
              x1={pos.x}
              y1={pos.y}
              x2="50"
              y2="50"
              stroke="currentColor"
              strokeWidth="1"
              strokeDasharray="3,3"
              className="text-mocap-accent/30"
            />
          </g>
        ))}
        
        {/* Suggested camera positions */}
        {suggestedPositions.map((pos, idx) => (
          <g key={`suggested-${idx}`} transform={`translate(${pos.x}, ${pos.y})`}>
            <motion.circle
              r="6"
              fill="none"
              stroke="currentColor"
              strokeWidth="1"
              strokeDasharray="2,2"
              className="text-gray-600"
              initial={{ opacity: 0.3 }}
              animate={{ opacity: [0.3, 0.6, 0.3] }}
              transition={{ duration: 2, repeat: Infinity }}
            />
            <text
              y="12"
              textAnchor="middle"
              className="text-[4px] fill-gray-600"
            >
              +
            </text>
          </g>
        ))}
        
        {/* Active cameras */}
        {cameraPositions.map((pos, idx) => (
          <g 
            key={pos.id} 
            transform={`translate(${pos.x}, ${pos.y})`}
          >
            <motion.g
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ delay: idx * 0.1 }}
            >
              {/* Camera background */}
              <circle
                r="7"
                className="fill-mocap-accent"
              />
              
              {/* Camera icon placeholder */}
              <circle
                r="3"
                className="fill-mocap-dark"
              />
              
              {/* Camera number */}
              <text
                y="1"
                textAnchor="middle"
                dominantBaseline="middle"
                className="text-[5px] fill-mocap-dark font-bold"
              >
                {idx + 1}
              </text>
            </motion.g>
          </g>
        ))}
      </svg>
      
      {/* Legend */}
      <div className="flex items-center gap-4 mt-2 text-[10px] text-gray-500">
        <div className="flex items-center gap-1">
          <div className="w-2 h-2 rounded-full bg-mocap-accent" />
          <span>Активна</span>
        </div>
        {suggestedPositions.length > 0 && (
          <div className="flex items-center gap-1">
            <div className="w-2 h-2 rounded-full border border-dashed border-gray-600" />
            <span>Рекомендуется</span>
          </div>
        )}
      </div>
      
      {/* Coverage info */}
      <div className="text-xs text-center mt-2">
        <span className="text-gray-400">Покрытие: </span>
        <span className={
          numCameras >= 4 ? 'text-mocap-accent' :
          numCameras >= 3 ? 'text-green-400' :
          numCameras >= 2 ? 'text-yellow-400' :
          'text-mocap-error'
        }>
          {numCameras >= 4 ? '360°' :
           numCameras >= 3 ? '270°' :
           numCameras >= 2 ? '180°' :
           numCameras >= 1 ? '90°' : '0°'}
        </span>
      </div>
    </div>
  )
}

