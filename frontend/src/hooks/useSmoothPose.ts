import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

interface Keypoint3D {
  x: number
  y: number
  z: number
  confidence: number
  name: string
}

/**
 * Hook for smooth interpolation of pose data
 * Provides butter-smooth animations between pose updates
 */
export function useSmoothPose(
  keypoints: Keypoint3D[],
  smoothing: number = 0.15 // 0 = instant, 1 = very slow
) {
  const smoothedRef = useRef<THREE.Vector3[]>([])
  const velocitiesRef = useRef<THREE.Vector3[]>([])
  
  // Initialize smoothed positions
  if (smoothedRef.current.length !== keypoints.length) {
    smoothedRef.current = keypoints.map(kp => new THREE.Vector3(kp.x, kp.y, kp.z))
    velocitiesRef.current = keypoints.map(() => new THREE.Vector3())
  }
  
  // Update smoothed positions each frame
  useFrame((_, delta) => {
    keypoints.forEach((kp, idx) => {
      if (kp.confidence < 0.3) return
      
      const target = new THREE.Vector3(kp.x, kp.y, kp.z)
      const current = smoothedRef.current[idx]
      const velocity = velocitiesRef.current[idx]
      
      if (!current || !velocity) return
      
      // Spring-damper interpolation for natural movement
      const stiffness = 1 - smoothing
      const damping = 0.8
      
      const force = target.clone().sub(current).multiplyScalar(stiffness * 60)
      velocity.add(force.multiplyScalar(delta))
      velocity.multiplyScalar(damping)
      current.add(velocity.clone().multiplyScalar(delta))
    })
  })
  
  return smoothedRef.current
}

/**
 * Generate demo pose data for testing
 */
export function useDemoPose(enabled: boolean = false) {
  const timeRef = useRef(0)
  
  const generatePose = (time: number): Keypoint3D[] => {
    // Base T-pose positions (MediaPipe 33 points format)
    const basePose = [
      { x: 0, y: 1.7, z: 0 },      // 0: nose
      { x: -0.03, y: 1.72, z: 0 }, // 1: left eye inner
      { x: -0.05, y: 1.72, z: 0 }, // 2: left eye
      { x: -0.07, y: 1.72, z: 0 }, // 3: left eye outer
      { x: 0.03, y: 1.72, z: 0 },  // 4: right eye inner
      { x: 0.05, y: 1.72, z: 0 },  // 5: right eye
      { x: 0.07, y: 1.72, z: 0 },  // 6: right eye outer
      { x: -0.1, y: 1.7, z: 0 },   // 7: left ear
      { x: 0.1, y: 1.7, z: 0 },    // 8: right ear
      { x: -0.02, y: 1.65, z: 0 }, // 9: mouth left
      { x: 0.02, y: 1.65, z: 0 },  // 10: mouth right
      { x: -0.2, y: 1.45, z: 0 },  // 11: left shoulder
      { x: 0.2, y: 1.45, z: 0 },   // 12: right shoulder
      { x: -0.35, y: 1.2, z: 0 },  // 13: left elbow
      { x: 0.35, y: 1.2, z: 0 },   // 14: right elbow
      { x: -0.45, y: 0.95, z: 0 }, // 15: left wrist
      { x: 0.45, y: 0.95, z: 0 },  // 16: right wrist
      { x: -0.47, y: 0.9, z: 0 },  // 17: left pinky
      { x: 0.47, y: 0.9, z: 0 },   // 18: right pinky
      { x: -0.48, y: 0.92, z: 0 }, // 19: left index
      { x: 0.48, y: 0.92, z: 0 },  // 20: right index
      { x: -0.46, y: 0.93, z: 0 }, // 21: left thumb
      { x: 0.46, y: 0.93, z: 0 },  // 22: right thumb
      { x: -0.1, y: 1.0, z: 0 },   // 23: left hip
      { x: 0.1, y: 1.0, z: 0 },    // 24: right hip
      { x: -0.1, y: 0.55, z: 0 },  // 25: left knee
      { x: 0.1, y: 0.55, z: 0 },   // 26: right knee
      { x: -0.1, y: 0.1, z: 0 },   // 27: left ankle
      { x: 0.1, y: 0.1, z: 0 },    // 28: right ankle
      { x: -0.12, y: 0.05, z: -0.05 }, // 29: left heel
      { x: 0.12, y: 0.05, z: -0.05 },  // 30: right heel
      { x: -0.1, y: 0.05, z: 0.1 },    // 31: left foot index
      { x: 0.1, y: 0.05, z: 0.1 },     // 32: right foot index
    ]
    
    // Animation patterns
    const walkCycle = Math.sin(time * 3) * 0.3
    const armSwing = Math.sin(time * 3) * 0.4
    const breathe = Math.sin(time * 1.5) * 0.02
    const headBob = Math.sin(time * 3) * 0.02
    
    return basePose.map((pos, idx) => {
      let x = pos.x
      let y = pos.y + breathe
      let z = pos.z
      
      // Walking animation
      if (idx === 25) { // left knee
        z += walkCycle * 0.15
        y += Math.abs(walkCycle) * 0.05
      }
      if (idx === 26) { // right knee
        z -= walkCycle * 0.15
        y += Math.abs(-walkCycle) * 0.05
      }
      if (idx === 27 || idx === 29 || idx === 31) { // left foot
        z += walkCycle * 0.2
      }
      if (idx === 28 || idx === 30 || idx === 32) { // right foot
        z -= walkCycle * 0.2
      }
      
      // Arm swing
      if (idx === 13) { // left elbow
        z -= armSwing * 0.1
      }
      if (idx === 14) { // right elbow
        z += armSwing * 0.1
      }
      if (idx === 15 || idx === 17 || idx === 19 || idx === 21) { // left hand
        z -= armSwing * 0.15
      }
      if (idx === 16 || idx === 18 || idx === 20 || idx === 22) { // right hand
        z += armSwing * 0.15
      }
      
      // Head movement
      if (idx <= 10) {
        y += headBob
        x += Math.sin(time * 0.5) * 0.02
      }
      
      return {
        x,
        y,
        z,
        confidence: 0.95,
        name: `joint_${idx}`
      }
    })
  }
  
  useFrame((_, delta) => {
    if (enabled) {
      timeRef.current += delta
    }
  })
  
  return enabled ? generatePose(timeRef.current) : []
}

