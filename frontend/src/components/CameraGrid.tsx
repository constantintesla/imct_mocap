import { useMemo } from 'react'
import { motion } from 'framer-motion'
import { Video, VideoOff, User } from 'lucide-react'
import { useStore } from '../store'

interface CameraGridProps {
  compact?: boolean
}

function CameraView({ cameraId, compact }: { cameraId: string; compact?: boolean }) {
  const { frames, poses2D, cameras } = useStore()
  
  const frame = frames[cameraId]
  const poses = poses2D[cameraId] || []
  const camera = cameras.find(c => c.id === cameraId)
  
  // Generate SVG overlay for skeleton
  const skeletonOverlay = useMemo(() => {
    if (!frame || poses.length === 0) return null
    
    const connections = [
      [11, 12], [11, 13], [13, 15], [12, 14], [14, 16],
      [11, 23], [12, 24], [23, 24],
      [23, 25], [25, 27], [24, 26], [26, 28],
      [0, 11], [0, 12]
    ]
    
    return (
      <svg 
        className="absolute inset-0 w-full h-full pointer-events-none"
        viewBox={`0 0 ${frame.width} ${frame.height}`}
        preserveAspectRatio="xMidYMid meet"
      >
        {poses.map((pose, poseIdx) => (
          <g key={poseIdx}>
            {/* Draw bones */}
            {connections.map(([startIdx, endIdx], connIdx) => {
              const start = pose.keypoints_2d[startIdx]
              const end = pose.keypoints_2d[endIdx]
              
              if (!start || !end || start.confidence < 0.3 || end.confidence < 0.3) {
                return null
              }
              
              return (
                <line
                  key={connIdx}
                  x1={start.x * frame.width}
                  y1={start.y * frame.height}
                  x2={end.x * frame.width}
                  y2={end.y * frame.height}
                  className="skeleton-bone"
                />
              )
            })}
            
            {/* Draw joints */}
            {pose.keypoints_2d.map((kp, kpIdx) => {
              if (kp.confidence < 0.3) return null
              
              return (
                <circle
                  key={kpIdx}
                  cx={kp.x * frame.width}
                  cy={kp.y * frame.height}
                  r={compact ? 3 : 5}
                  className="skeleton-joint"
                />
              )
            })}
            
            {/* Draw bbox */}
            {pose.bbox && (
              <rect
                x={pose.bbox[0] * frame.width}
                y={pose.bbox[1] * frame.height}
                width={(pose.bbox[2] - pose.bbox[0]) * frame.width}
                height={(pose.bbox[3] - pose.bbox[1]) * frame.height}
                fill="none"
                stroke="#00ff88"
                strokeWidth={2}
                strokeDasharray="5,5"
                opacity={0.5}
              />
            )}
          </g>
        ))}
      </svg>
    )
  }, [frame, poses, compact])
  
  return (
    <div className="relative bg-mocap-dark rounded-lg overflow-hidden h-full">
      {/* Camera label */}
      <div className="absolute top-2 left-2 z-10 flex items-center gap-2 px-2 py-1 bg-black/60 rounded text-xs">
        {camera?.is_running ? (
          <Video className="w-3 h-3 text-mocap-accent" />
        ) : (
          <VideoOff className="w-3 h-3 text-gray-500" />
        )}
        <span className="font-mono">{cameraId}</span>
        {poses.length > 0 && (
          <span className="flex items-center gap-1 text-mocap-accent">
            <User className="w-3 h-3" />
            {poses.length}
          </span>
        )}
      </div>
      
      {/* Frame info */}
      {frame && (
        <div className="absolute top-2 right-2 z-10 px-2 py-1 bg-black/60 rounded text-xs font-mono text-gray-400">
          #{frame.frame_id}
        </div>
      )}
      
      {/* Video frame */}
      {frame?.image_base64 ? (
        <img
          src={`data:image/jpeg;base64,${frame.image_base64}`}
          alt={`Camera ${cameraId}`}
          className="w-full h-full object-contain"
        />
      ) : (
        <div className="w-full h-full flex items-center justify-center">
          <div className="text-center text-gray-600">
            <VideoOff className="w-8 h-8 mx-auto mb-2" />
            <p className="text-xs">No signal</p>
          </div>
        </div>
      )}
      
      {/* Skeleton overlay */}
      {skeletonOverlay}
    </div>
  )
}

export function CameraGrid({ compact }: CameraGridProps) {
  const { cameras } = useStore()
  
  const gridCols = compact 
    ? cameras.length <= 2 ? 1 : 2
    : cameras.length <= 2 ? 2 : cameras.length <= 4 ? 2 : 3
  
  return (
    <div 
      className={`grid gap-2 h-full p-2`}
      style={{
        gridTemplateColumns: `repeat(${gridCols}, 1fr)`,
        gridAutoRows: cameras.length <= 2 ? '1fr' : 'minmax(0, 1fr)'
      }}
    >
      {cameras.map((camera) => (
        <motion.div
          key={camera.id}
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          className="h-full"
        >
          <CameraView cameraId={camera.id} compact={compact} />
        </motion.div>
      ))}
      
      {cameras.length === 0 && (
        <div className="col-span-full flex items-center justify-center text-gray-600">
          <div className="text-center">
            <Video className="w-12 h-12 mx-auto mb-2 opacity-50" />
            <p>No cameras configured</p>
            <p className="text-sm">Add cameras in the left panel</p>
          </div>
        </div>
      )}
    </div>
  )
}

