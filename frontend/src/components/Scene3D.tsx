import { useRef, useMemo, useEffect, useState } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { 
  OrbitControls, 
  Grid, 
  Environment,
  PerspectiveCamera,
  Trail,
  Float,
  Sparkles,
  MeshTransmissionMaterial,
  useHelper
} from '@react-three/drei'
import * as THREE from 'three'
import { Play, Pause } from 'lucide-react'
import { useStore } from '../store'

// MediaPipe skeleton connections
const SKELETON_CONNECTIONS: [number, number][] = [
  // Torso
  [11, 12], // shoulders
  [11, 23], // left shoulder to hip
  [12, 24], // right shoulder to hip
  [23, 24], // hips
  
  // Left arm
  [11, 13], [13, 15],
  [15, 17], [15, 19], [15, 21], // hand
  
  // Right arm
  [12, 14], [14, 16],
  [16, 18], [16, 20], [16, 22], // hand
  
  // Left leg
  [23, 25], [25, 27], [27, 29], [27, 31],
  
  // Right leg
  [24, 26], [26, 28], [28, 30], [28, 32],
  
  // Face/head
  [0, 11], [0, 12],
]

// Joint groups for coloring
const JOINT_GROUPS = {
  head: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
  torso: [11, 12, 23, 24],
  leftArm: [11, 13, 15, 17, 19, 21],
  rightArm: [12, 14, 16, 18, 20, 22],
  leftLeg: [23, 25, 27, 29, 31],
  rightLeg: [24, 26, 28, 30, 32],
}

interface Keypoint3D {
  x: number
  y: number
  z: number
  confidence: number
  name: string
}

// Animated joint component with glow
function AnimatedJoint({ 
  position, 
  color, 
  size = 0.025,
  isKey = false 
}: { 
  position: THREE.Vector3
  color: string
  size?: number
  isKey?: boolean
}) {
  const meshRef = useRef<THREE.Mesh>(null)
  const glowRef = useRef<THREE.Mesh>(null)
  
  useFrame((state) => {
    if (meshRef.current) {
      // Subtle pulse animation
      const scale = 1 + Math.sin(state.clock.elapsedTime * 3) * 0.1
      meshRef.current.scale.setScalar(isKey ? scale : 1)
    }
    if (glowRef.current) {
      glowRef.current.scale.setScalar(1.5 + Math.sin(state.clock.elapsedTime * 2) * 0.2)
    }
  })
  
  return (
    <group position={position}>
      {/* Glow effect */}
      <mesh ref={glowRef}>
        <sphereGeometry args={[size * 2, 16, 16]} />
        <meshBasicMaterial 
          color={color} 
          transparent 
          opacity={0.15}
        />
      </mesh>
      
      {/* Main joint */}
      <mesh ref={meshRef}>
        <sphereGeometry args={[size, 16, 16]} />
        <meshStandardMaterial 
          color={color}
          emissive={color}
          emissiveIntensity={0.5}
          metalness={0.3}
          roughness={0.4}
        />
      </mesh>
    </group>
  )
}

// Animated bone with gradient
function AnimatedBone({
  start,
  end,
  color,
  thickness = 0.012
}: {
  start: THREE.Vector3
  end: THREE.Vector3
  color: string
  thickness?: number
}) {
  const meshRef = useRef<THREE.Mesh>(null)
  
  const { position, quaternion, length } = useMemo(() => {
    const direction = new THREE.Vector3().subVectors(end, start)
    const length = direction.length()
    const position = new THREE.Vector3().addVectors(start, end).multiplyScalar(0.5)
    
    const quaternion = new THREE.Quaternion()
    const up = new THREE.Vector3(0, 1, 0)
    quaternion.setFromUnitVectors(up, direction.clone().normalize())
    
    return { position, quaternion, length }
  }, [start, end])
  
  return (
    <group position={position} quaternion={quaternion}>
      {/* Main bone */}
      <mesh ref={meshRef}>
        <capsuleGeometry args={[thickness, length - thickness * 2, 8, 16]} />
        <meshStandardMaterial 
          color={color}
          emissive={color}
          emissiveIntensity={0.3}
          metalness={0.5}
          roughness={0.3}
        />
      </mesh>
      
      {/* Inner glow */}
      <mesh>
        <capsuleGeometry args={[thickness * 1.5, length - thickness * 2, 4, 8]} />
        <meshBasicMaterial 
          color={color}
          transparent
          opacity={0.1}
        />
      </mesh>
    </group>
  )
}

// Trail effect for hands
function HandTrail({ position, color }: { position: THREE.Vector3, color: string }) {
  const ref = useRef<THREE.Mesh>(null)
  const prevPos = useRef(position.clone())
  const velocityRef = useRef(0)
  
  useFrame(() => {
    if (ref.current) {
      // Calculate velocity for dynamic trail
      const velocity = position.distanceTo(prevPos.current)
      velocityRef.current = THREE.MathUtils.lerp(velocityRef.current, velocity, 0.1)
      
      ref.current.position.copy(position)
      prevPos.current.copy(position)
    }
  })
  
  return (
    <Trail
      width={0.3 + velocityRef.current * 5}
      length={6 + velocityRef.current * 20}
      color={color}
      attenuation={(t) => t * t * t}
    >
      <mesh ref={ref}>
        <sphereGeometry args={[0.008]} />
        <meshBasicMaterial transparent opacity={0} />
      </mesh>
    </Trail>
  )
}

// Energy ring effect around active skeleton
function EnergyRing({ center, active }: { center: THREE.Vector3, active: boolean }) {
  const ringRef = useRef<THREE.Mesh>(null)
  
  useFrame((state) => {
    if (ringRef.current && active) {
      ringRef.current.rotation.z = state.clock.elapsedTime * 0.5
      ringRef.current.scale.setScalar(1 + Math.sin(state.clock.elapsedTime * 2) * 0.05)
    }
  })
  
  if (!active) return null
  
  return (
    <mesh 
      ref={ringRef} 
      position={[center.x, 0.02, center.z]} 
      rotation={[-Math.PI / 2, 0, 0]}
    >
      <ringGeometry args={[0.6, 0.65, 64]} />
      <meshBasicMaterial 
        color="#00ff88" 
        transparent 
        opacity={0.3}
        side={THREE.DoubleSide}
      />
    </mesh>
  )
}

// Full skeleton component
function Skeleton3DModel({ 
  keypoints,
  personId = 0
}: { 
  keypoints: Keypoint3D[]
  personId?: number
}) {
  const groupRef = useRef<THREE.Group>(null)
  
  // Color palette for different people
  const colors = useMemo(() => {
    const palettes = [
      { primary: '#00ff88', secondary: '#00cc6a', accent: '#88ffcc' },
      { primary: '#ff6b35', secondary: '#cc5529', accent: '#ffaa88' },
      { primary: '#3366ff', secondary: '#2952cc', accent: '#88aaff' },
      { primary: '#ff33aa', secondary: '#cc2988', accent: '#ff88cc' },
    ]
    return palettes[personId % palettes.length]
  }, [personId])
  
  // Convert keypoints to Vector3
  const positions = useMemo(() => {
    return keypoints.map(kp => new THREE.Vector3(kp.x, kp.y, kp.z))
  }, [keypoints])
  
  // Calculate center for camera focus
  const center = useMemo(() => {
    if (positions.length === 0) return new THREE.Vector3(0, 1, 0)
    const sum = positions.reduce((acc, p) => acc.add(p.clone()), new THREE.Vector3())
    return sum.divideScalar(positions.length)
  }, [positions])
  
  // Smooth animation
  useFrame((state, delta) => {
    if (groupRef.current) {
      // Subtle floating animation when idle
      groupRef.current.position.y = Math.sin(state.clock.elapsedTime * 0.5) * 0.01
    }
  })
  
  if (keypoints.length === 0) return null
  
  return (
    <group ref={groupRef}>
      {/* Bones */}
      {SKELETON_CONNECTIONS.map(([startIdx, endIdx], idx) => {
        const start = positions[startIdx]
        const end = positions[endIdx]
        const startKp = keypoints[startIdx]
        const endKp = keypoints[endIdx]
        
        if (!start || !end) return null
        if (!startKp || !endKp) return null
        if (startKp.confidence < 0.3 || endKp.confidence < 0.3) return null
        
        return (
          <AnimatedBone
            key={`bone-${idx}`}
            start={start}
            end={end}
            color={colors.primary}
          />
        )
      })}
      
      {/* Joints */}
      {positions.map((pos, idx) => {
        const kp = keypoints[idx]
        if (!kp || kp.confidence < 0.3) return null
        
        // Determine if key joint (larger)
        const isKey = [0, 11, 12, 15, 16, 23, 24, 27, 28].includes(idx)
        
        return (
          <AnimatedJoint
            key={`joint-${idx}`}
            position={pos}
            color={colors.primary}
            size={isKey ? 0.03 : 0.02}
            isKey={isKey}
          />
        )
      })}
      
      {/* Hand trails */}
      {positions[15] && keypoints[15]?.confidence > 0.5 && (
        <HandTrail position={positions[15]} color={colors.accent} />
      )}
      {positions[16] && keypoints[16]?.confidence > 0.5 && (
        <HandTrail position={positions[16]} color={colors.accent} />
      )}
      
      {/* Foot trails */}
      {positions[27] && keypoints[27]?.confidence > 0.5 && (
        <HandTrail position={positions[27]} color={colors.secondary} />
      )}
      {positions[28] && keypoints[28]?.confidence > 0.5 && (
        <HandTrail position={positions[28]} color={colors.secondary} />
      )}
      
      {/* Head indicator */}
      {positions[0] && keypoints[0]?.confidence > 0.3 && (
        <group position={positions[0]}>
          <mesh position={[0, 0.08, 0]}>
            <sphereGeometry args={[0.06, 32, 32]} />
            <meshStandardMaterial
              color={colors.primary}
              emissive={colors.primary}
              emissiveIntensity={0.2}
              metalness={0.3}
              roughness={0.6}
              transparent
              opacity={0.8}
            />
          </mesh>
        </group>
      )}
      
      {/* Shadow blob on ground */}
      <mesh position={[center.x, 0.01, center.z]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.3, 32]} />
        <meshBasicMaterial color="#000000" transparent opacity={0.3} />
      </mesh>
      
      {/* Energy ring */}
      <EnergyRing center={center} active={true} />
    </group>
  )
}

// Placeholder human when no data
function PlaceholderHuman() {
  const groupRef = useRef<THREE.Group>(null)
  
  useFrame((state) => {
    if (groupRef.current) {
      groupRef.current.rotation.y = Math.sin(state.clock.elapsedTime * 0.3) * 0.2
      groupRef.current.position.y = Math.sin(state.clock.elapsedTime * 0.5) * 0.02
    }
  })
  
  return (
    <Float speed={2} rotationIntensity={0.2} floatIntensity={0.3}>
      <group ref={groupRef} position={[0, 0.9, 0]}>
        {/* Body */}
        <mesh position={[0, 0, 0]}>
          <capsuleGeometry args={[0.15, 0.5, 8, 16]} />
          <meshStandardMaterial 
            color="#1a1a25"
            wireframe
            transparent
            opacity={0.3}
          />
        </mesh>
        
        {/* Head */}
        <mesh position={[0, 0.45, 0]}>
          <sphereGeometry args={[0.12, 16, 16]} />
          <meshStandardMaterial 
            color="#1a1a25"
            wireframe
            transparent
            opacity={0.3}
          />
        </mesh>
        
        {/* Arms */}
        <mesh position={[-0.25, 0.1, 0]} rotation={[0, 0, -0.5]}>
          <capsuleGeometry args={[0.04, 0.35, 4, 8]} />
          <meshStandardMaterial color="#1a1a25" wireframe transparent opacity={0.3} />
        </mesh>
        <mesh position={[0.25, 0.1, 0]} rotation={[0, 0, 0.5]}>
          <capsuleGeometry args={[0.04, 0.35, 4, 8]} />
          <meshStandardMaterial color="#1a1a25" wireframe transparent opacity={0.3} />
        </mesh>
        
        {/* Legs */}
        <mesh position={[-0.08, -0.5, 0]}>
          <capsuleGeometry args={[0.05, 0.4, 4, 8]} />
          <meshStandardMaterial color="#1a1a25" wireframe transparent opacity={0.3} />
        </mesh>
        <mesh position={[0.08, -0.5, 0]}>
          <capsuleGeometry args={[0.05, 0.4, 4, 8]} />
          <meshStandardMaterial color="#1a1a25" wireframe transparent opacity={0.3} />
        </mesh>
        
        {/* Waiting text */}
        <Sparkles 
          count={30} 
          scale={1} 
          size={2} 
          speed={0.3} 
          color="#00ff88"
          opacity={0.5}
        />
      </group>
    </Float>
  )
}

// Enhanced ground with grid
function EnhancedGround() {
  return (
    <>
      {/* Reflective floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
        <planeGeometry args={[20, 20]} />
        <meshStandardMaterial 
          color="#0a0a0f"
          metalness={0.8}
          roughness={0.2}
        />
      </mesh>
      
      {/* Grid overlay */}
      <Grid
        position={[0, 0.001, 0]}
        args={[20, 20]}
        cellSize={0.5}
        cellThickness={0.5}
        cellColor="#1a1a25"
        sectionSize={2}
        sectionThickness={1}
        sectionColor="#00ff88"
        fadeDistance={15}
        fadeStrength={1}
        followCamera={false}
      />
      
      {/* Center marker */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.002, 0]}>
        <ringGeometry args={[0.48, 0.5, 32]} />
        <meshBasicMaterial color="#00ff88" transparent opacity={0.5} />
      </mesh>
    </>
  )
}

// Scene lighting
function SceneLighting() {
  return (
    <>
      <ambientLight intensity={0.3} />
      
      {/* Key light */}
      <directionalLight
        position={[5, 8, 5]}
        intensity={1}
        castShadow
        shadow-mapSize={[2048, 2048]}
      />
      
      {/* Fill light */}
      <directionalLight
        position={[-5, 5, -5]}
        intensity={0.4}
        color="#4488ff"
      />
      
      {/* Rim light */}
      <directionalLight
        position={[0, 3, -8]}
        intensity={0.6}
        color="#00ff88"
      />
      
      {/* Ground bounce */}
      <pointLight
        position={[0, 0.5, 0]}
        intensity={0.3}
        color="#00ff88"
        distance={3}
      />
    </>
  )
}

// Camera controls
function CameraController() {
  const { poses3D } = useStore()
  const controlsRef = useRef<any>(null)
  const { camera } = useThree()
  
  // Auto-focus on tracked person
  useEffect(() => {
    if (poses3D.length > 0 && poses3D[0].keypoints_3d) {
      const kps = poses3D[0].keypoints_3d
      const validKps = kps.filter(kp => kp.confidence > 0.3)
      
      if (validKps.length > 0) {
        const center = validKps.reduce(
          (acc, kp) => ({ x: acc.x + kp.x, y: acc.y + kp.y, z: acc.z + kp.z }),
          { x: 0, y: 0, z: 0 }
        )
        center.x /= validKps.length
        center.y /= validKps.length
        center.z /= validKps.length
        
        if (controlsRef.current) {
          controlsRef.current.target.lerp(
            new THREE.Vector3(center.x, center.y, center.z),
            0.05
          )
        }
      }
    }
  }, [poses3D])
  
  return (
    <OrbitControls
      ref={controlsRef}
      enableDamping
      dampingFactor={0.05}
      minDistance={1}
      maxDistance={10}
      maxPolarAngle={Math.PI / 2 + 0.1}
      target={[0, 1, 0]}
    />
  )
}

// Demo animation generator
function DemoSkeleton() {
  const timeRef = useRef(0)
  const [keypoints, setKeypoints] = useState<Keypoint3D[]>([])
  
  useFrame((_, delta) => {
    timeRef.current += delta
    const time = timeRef.current
    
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
      { x: -0.12, y: 0.55, z: 0 }, // 25: left knee
      { x: 0.12, y: 0.55, z: 0 },  // 26: right knee
      { x: -0.12, y: 0.1, z: 0 },  // 27: left ankle
      { x: 0.12, y: 0.1, z: 0 },   // 28: right ankle
      { x: -0.14, y: 0.05, z: -0.05 }, // 29: left heel
      { x: 0.14, y: 0.05, z: -0.05 },  // 30: right heel
      { x: -0.12, y: 0.05, z: 0.1 },   // 31: left foot index
      { x: 0.12, y: 0.05, z: 0.1 },    // 32: right foot index
    ]
    
    // Animation patterns
    const walkCycle = Math.sin(time * 2.5)
    const armSwing = Math.sin(time * 2.5 + Math.PI)
    const breathe = Math.sin(time * 1.2) * 0.015
    const headTurn = Math.sin(time * 0.8) * 0.05
    const bodyTwist = Math.sin(time * 2.5) * 0.03
    
    const animatedPose = basePose.map((pos, idx) => {
      let x = pos.x
      let y = pos.y + breathe
      let z = pos.z
      
      // Body twist during walk
      if (idx >= 11 && idx <= 22) {
        z += bodyTwist * (idx % 2 === 0 ? 1 : -1) * 0.5
      }
      
      // Walking legs
      if (idx === 25) { // left knee
        z += walkCycle * 0.12
        y += Math.max(0, walkCycle) * 0.08
      }
      if (idx === 26) { // right knee  
        z -= walkCycle * 0.12
        y += Math.max(0, -walkCycle) * 0.08
      }
      if (idx === 27 || idx === 29 || idx === 31) { // left foot
        z += walkCycle * 0.18
        y += Math.max(0, walkCycle) * 0.06
      }
      if (idx === 28 || idx === 30 || idx === 32) { // right foot
        z -= walkCycle * 0.18
        y += Math.max(0, -walkCycle) * 0.06
      }
      
      // Hip sway
      if (idx === 23) x -= walkCycle * 0.02
      if (idx === 24) x += walkCycle * 0.02
      
      // Arm swing
      if (idx === 13) { // left elbow
        z += armSwing * 0.15
        y += armSwing * 0.05
      }
      if (idx === 14) { // right elbow
        z -= armSwing * 0.15
        y -= armSwing * 0.05
      }
      if ([15, 17, 19, 21].includes(idx)) { // left hand
        z += armSwing * 0.22
        y += armSwing * 0.08
      }
      if ([16, 18, 20, 22].includes(idx)) { // right hand
        z -= armSwing * 0.22
        y -= armSwing * 0.08
      }
      
      // Shoulder movement
      if (idx === 11) y += armSwing * 0.02
      if (idx === 12) y -= armSwing * 0.02
      
      // Head movement
      if (idx <= 10) {
        x += headTurn
        y += Math.sin(time * 2.5) * 0.01
      }
      
      return {
        x,
        y,
        z,
        confidence: 0.95 + Math.random() * 0.05,
        name: `joint_${idx}`
      }
    })
    
    setKeypoints(animatedPose)
  })
  
  if (keypoints.length === 0) return null
  
  return <Skeleton3DModel keypoints={keypoints} personId={0} />
}

// Main scene
function Scene() {
  const { poses3D, demoMode } = useStore()
  
  const showDemo = demoMode || poses3D.length === 0
  
  return (
    <>
      <PerspectiveCamera makeDefault position={[2.5, 1.8, 2.5]} fov={50} />
      <CameraController />
      
      {/* Environment */}
      <color attach="background" args={['#050508']} />
      <fog attach="fog" args={['#050508', 8, 20]} />
      
      {/* Lighting */}
      <SceneLighting />
      
      {/* Ground */}
      <EnhancedGround />
      
      {/* Skeletons */}
      {poses3D.length > 0 && !demoMode ? (
        poses3D.map((pose, idx) => (
          <Skeleton3DModel
            key={pose.person_id || idx}
            keypoints={pose.keypoints_3d || []}
            personId={pose.person_id || idx}
          />
        ))
      ) : showDemo ? (
        <DemoSkeleton />
      ) : (
        <PlaceholderHuman />
      )}
      
      {/* Ambient particles */}
      <Sparkles
        count={50}
        scale={10}
        size={1}
        speed={0.2}
        color="#00ff88"
        opacity={0.3}
      />
    </>
  )
}

export function Scene3D() {
  const { poses3D, isCapturing, demoMode, setDemoMode } = useStore()
  
  return (
    <div className="w-full h-full bg-mocap-darker relative">
      <Canvas
        gl={{ 
          antialias: true,
          alpha: false,
          powerPreference: 'high-performance',
          stencil: false,
        }}
        dpr={[1, 2]}
        shadows
      >
        <Scene />
      </Canvas>
      
      {/* Status overlay */}
      <div className="absolute top-4 left-4 flex items-center gap-3">
        {isCapturing && !demoMode && (
          <div className="flex items-center gap-2 px-3 py-1.5 bg-mocap-accent/20 border border-mocap-accent/30 rounded-full">
            <div className="w-2 h-2 rounded-full bg-mocap-accent animate-pulse" />
            <span className="text-xs text-mocap-accent font-medium">LIVE</span>
          </div>
        )}
        
        {demoMode && (
          <div className="flex items-center gap-2 px-3 py-1.5 bg-purple-500/20 border border-purple-500/30 rounded-full">
            <div className="w-2 h-2 rounded-full bg-purple-500 animate-pulse" />
            <span className="text-xs text-purple-400 font-medium">DEMO</span>
          </div>
        )}
        
        {poses3D.length > 0 && !demoMode && (
          <div className="px-3 py-1.5 bg-black/40 rounded-full text-xs text-gray-400">
            {poses3D.length} person{poses3D.length > 1 ? 's' : ''} tracked
          </div>
        )}
      </div>
      
      {/* Demo mode toggle */}
      <div className="absolute top-4 right-4">
        <button
          onClick={() => setDemoMode(!demoMode)}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
            demoMode
              ? 'bg-purple-500 text-white shadow-lg shadow-purple-500/30'
              : 'bg-black/40 text-gray-400 hover:bg-black/60 hover:text-white'
          }`}
        >
          {demoMode ? (
            <>
              <Pause className="w-4 h-4" />
              Stop Demo
            </>
          ) : (
            <>
              <Play className="w-4 h-4" />
              Demo Mode
            </>
          )}
        </button>
      </div>
      
      {/* Controls hint */}
      <div className="absolute bottom-4 left-4 text-xs text-gray-600 font-mono">
        <p>🖱️ DRAG: Rotate | SCROLL: Zoom | SHIFT+DRAG: Pan</p>
      </div>
      
      {/* Joint counter */}
      <div className="absolute bottom-4 right-4 text-xs text-gray-600 font-mono">
        {demoMode ? (
          <span className="text-purple-400">33/33 joints (demo)</span>
        ) : poses3D.length > 0 && poses3D[0].keypoints_3d ? (
          <span>{poses3D[0].keypoints_3d.filter(k => k.confidence > 0.3).length}/33 joints</span>
        ) : null}
      </div>
    </div>
  )
}
