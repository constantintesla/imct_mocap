import { useMemo } from 'react'
import { motion } from 'framer-motion'
import { 
  Eye, 
  EyeOff, 
  Activity,
  TrendingUp,
  AlertCircle,
  CheckCircle2,
  Camera
} from 'lucide-react'
import { useStore } from '../store'
import { CameraArrangement } from './CameraArrangement'

interface JointQuality {
  name: string
  camerasVisible: number
  confidence: number
  error: number
}

export function ReconstructionQuality() {
  const { poses3D, cameras, systemStatus } = useStore()
  
  // Calculate quality metrics
  const metrics = useMemo(() => {
    const activeCameras = cameras.filter(c => c.is_running).length
    
    if (poses3D.length === 0) {
      return {
        overallQuality: 0,
        avgConfidence: 0,
        avgCamerasPerJoint: 0,
        visibleJoints: 0,
        totalJoints: 33,
        activeCameras,
        joints: [] as JointQuality[]
      }
    }
    
    // Analyze first pose (primary tracked person)
    const pose = poses3D[0]
    const joints: JointQuality[] = []
    let totalConfidence = 0
    let visibleCount = 0
    
    if (pose.keypoints_3d) {
      pose.keypoints_3d.forEach((kp, idx) => {
        const isVisible = kp.confidence > 0.3
        if (isVisible) {
          visibleCount++
          totalConfidence += kp.confidence
        }
        
        joints.push({
          name: kp.name || `Joint ${idx}`,
          camerasVisible: isVisible ? Math.min(activeCameras, Math.ceil(kp.confidence * activeCameras)) : 0,
          confidence: kp.confidence,
          error: (1 - kp.confidence) * 10 // Approximate error in cm
        })
      })
    }
    
    const avgConfidence = visibleCount > 0 ? totalConfidence / visibleCount : 0
    const avgCamerasPerJoint = joints.reduce((sum, j) => sum + j.camerasVisible, 0) / Math.max(joints.length, 1)
    
    // Overall quality score (0-100)
    const qualityFactors = [
      Math.min(activeCameras / 4, 1) * 30,  // Camera count (max 30 points for 4+ cameras)
      avgConfidence * 40,                    // Confidence (max 40 points)
      (visibleCount / 33) * 30              // Joint visibility (max 30 points)
    ]
    const overallQuality = Math.round(qualityFactors.reduce((a, b) => a + b, 0))
    
    return {
      overallQuality,
      avgConfidence,
      avgCamerasPerJoint,
      visibleJoints: visibleCount,
      totalJoints: 33,
      activeCameras,
      joints: joints.sort((a, b) => b.confidence - a.confidence)
    }
  }, [poses3D, cameras])
  
  // Quality level
  const getQualityLevel = (quality: number) => {
    if (quality >= 80) return { label: 'Отличное', color: 'text-mocap-accent', bg: 'bg-mocap-accent' }
    if (quality >= 60) return { label: 'Хорошее', color: 'text-green-400', bg: 'bg-green-400' }
    if (quality >= 40) return { label: 'Среднее', color: 'text-yellow-400', bg: 'bg-yellow-400' }
    if (quality >= 20) return { label: 'Низкое', color: 'text-orange-400', bg: 'bg-orange-400' }
    return { label: 'Критическое', color: 'text-mocap-error', bg: 'bg-mocap-error' }
  }
  
  const qualityLevel = getQualityLevel(metrics.overallQuality)
  
  // Key body parts for quick view
  const keyParts = [
    { name: 'Голова', indices: [0, 1, 2, 3, 4, 5, 6, 7, 8] },
    { name: 'Торс', indices: [11, 12, 23, 24] },
    { name: 'Левая рука', indices: [11, 13, 15, 17, 19, 21] },
    { name: 'Правая рука', indices: [12, 14, 16, 18, 20, 22] },
    { name: 'Левая нога', indices: [23, 25, 27, 29, 31] },
    { name: 'Правая нога', indices: [24, 26, 28, 30, 32] },
  ]
  
  return (
    <div className="space-y-4">
      {/* Overall quality gauge */}
      <div className="panel p-4">
        <div className="flex items-center justify-between mb-3">
          <span className="text-xs text-gray-400 uppercase tracking-wider">Качество 3D</span>
          <span className={`text-xs font-medium ${qualityLevel.color}`}>
            {qualityLevel.label}
          </span>
        </div>
        
        {/* Quality bar */}
        <div className="h-3 bg-mocap-dark rounded-full overflow-hidden mb-3">
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${metrics.overallQuality}%` }}
            transition={{ duration: 0.5, ease: 'easeOut' }}
            className={`h-full ${qualityLevel.bg} rounded-full`}
          />
        </div>
        
        <div className="grid grid-cols-3 gap-2 text-center text-xs">
          <div className="bg-mocap-dark rounded-lg p-2">
            <div className="text-gray-500 mb-1">Камер</div>
            <div className="flex items-center justify-center gap-1 text-white">
              <Camera className="w-3 h-3 text-mocap-accent" />
              {metrics.activeCameras}
            </div>
          </div>
          <div className="bg-mocap-dark rounded-lg p-2">
            <div className="text-gray-500 mb-1">Точность</div>
            <div className="text-white">{(metrics.avgConfidence * 100).toFixed(0)}%</div>
          </div>
          <div className="bg-mocap-dark rounded-lg p-2">
            <div className="text-gray-500 mb-1">Точек</div>
            <div className="text-white">{metrics.visibleJoints}/{metrics.totalJoints}</div>
          </div>
        </div>
      </div>
      
      {/* Camera coverage visualization */}
      <div className="panel p-4">
        <div className="flex items-center justify-between mb-3">
          <span className="text-xs text-gray-400 uppercase tracking-wider">Покрытие камерами</span>
        </div>
        
        <div className="space-y-2">
          {keyParts.map((part) => {
            const partJoints = metrics.joints.filter((_, idx) => part.indices.includes(idx))
            const avgVisibility = partJoints.length > 0
              ? partJoints.reduce((sum, j) => sum + j.camerasVisible, 0) / partJoints.length
              : 0
            const avgConfidence = partJoints.length > 0
              ? partJoints.reduce((sum, j) => sum + j.confidence, 0) / partJoints.length
              : 0
            
            return (
              <div key={part.name} className="flex items-center gap-3">
                <div className="w-24 text-xs text-gray-400">{part.name}</div>
                
                {/* Camera visibility dots */}
                <div className="flex gap-1">
                  {[...Array(metrics.activeCameras || 4)].map((_, i) => (
                    <div
                      key={i}
                      className={`w-2 h-2 rounded-full transition-colors ${
                        i < avgVisibility
                          ? 'bg-mocap-accent'
                          : 'bg-mocap-border'
                      }`}
                    />
                  ))}
                </div>
                
                {/* Confidence bar */}
                <div className="flex-1 h-2 bg-mocap-dark rounded-full overflow-hidden">
                  <div
                    className="h-full bg-mocap-accent rounded-full transition-all"
                    style={{ width: `${avgConfidence * 100}%` }}
                  />
                </div>
                
                <span className="text-xs text-gray-500 w-10 text-right">
                  {(avgConfidence * 100).toFixed(0)}%
                </span>
              </div>
            )
          })}
        </div>
      </div>
      
      {/* Recommendations */}
      {metrics.activeCameras < 3 && (
        <div className="panel p-4 border-mocap-warning/30 bg-mocap-warning/5">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-mocap-warning flex-shrink-0 mt-0.5" />
            <div>
              <div className="text-sm font-medium text-mocap-warning mb-1">
                Рекомендация
              </div>
              <p className="text-xs text-gray-400">
                Добавьте больше камер для улучшения точности 3D реконструкции. 
                Оптимально использовать 4-6 камер, расположенных вокруг зоны захвата.
              </p>
            </div>
          </div>
        </div>
      )}
      
      {metrics.activeCameras >= 4 && metrics.overallQuality >= 70 && (
        <div className="panel p-4 border-mocap-accent/30 bg-mocap-accent/5">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="w-5 h-5 text-mocap-accent flex-shrink-0 mt-0.5" />
            <div>
              <div className="text-sm font-medium text-mocap-accent mb-1">
                Отличная конфигурация
              </div>
              <p className="text-xs text-gray-400">
                Система работает с оптимальным количеством камер. 
                Качество 3D реконструкции находится на высоком уровне.
              </p>
            </div>
          </div>
        </div>
      )}
      
      {/* Camera arrangement visualization */}
      <div className="panel p-4">
        <div className="text-xs text-gray-400 uppercase tracking-wider mb-3 text-center">
          Расположение камер
        </div>
        <CameraArrangement compact />
      </div>
    </div>
  )
}

