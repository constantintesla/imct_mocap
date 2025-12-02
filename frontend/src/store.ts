import { create } from 'zustand'

interface Camera {
  id: string
  name: string
  is_running: boolean
  frame_count: number
  fps: number
  width: number
  height: number
  protocol: string
}

interface Keypoint2D {
  x: number
  y: number
  confidence: number
  name: string
}

interface Keypoint3D {
  x: number
  y: number
  z: number
  confidence: number
  name: string
}

interface Pose {
  person_id: number
  keypoints_2d: Keypoint2D[]
  keypoints_3d?: Keypoint3D[]
  bbox?: number[]
}

interface FrameData {
  camera_id: string
  frame_id: number
  timestamp: number
  image_base64?: string
  width: number
  height: number
}

interface SystemStatus {
  cameras: {
    configured: number
    active: number
  }
  capture: {
    running: boolean
    recording: boolean
    frames: number
    fps?: number
  }
  websocket: Record<string, number>
}

interface Store {
  // Cameras
  cameras: Camera[]
  selectedCamera: string | null
  setCameras: (cameras: Camera[]) => void
  selectCamera: (id: string | null) => void
  
  // Demo mode
  demoMode: boolean
  setDemoMode: (enabled: boolean) => void
  
  // Frames
  frames: Record<string, FrameData>
  setFrame: (cameraId: string, frame: FrameData) => void
  
  // Poses
  poses2D: Record<string, Pose[]>  // camera_id -> poses
  poses3D: Pose[]
  setPoses2D: (cameraId: string, poses: Pose[]) => void
  setPoses3D: (poses: Pose[]) => void
  
  // Capture state
  isCapturing: boolean
  isRecording: boolean
  setCapturing: (value: boolean) => void
  setRecording: (value: boolean) => void
  
  // System status
  systemStatus: SystemStatus | null
  setSystemStatus: (status: SystemStatus) => void
  fetchSystemStatus: () => Promise<void>
  
  // API functions
  fetchCameras: () => Promise<void>
  addCamera: (camera: Partial<Camera>) => Promise<void>
  removeCamera: (id: string) => Promise<void>
  startCamera: (id: string) => Promise<void>
  stopCamera: (id: string) => Promise<void>
  startAllCameras: () => Promise<void>
  stopAllCameras: () => Promise<void>
  
  // Capture controls
  startCapture: () => Promise<void>
  stopCapture: () => Promise<void>
  startRecording: () => Promise<void>
  stopRecording: () => Promise<void>
  
  // Export
  exportRecording: (format: string, name: string) => Promise<string>
}

export const useStore = create<Store>((set, get) => ({
  // Initial state
  cameras: [],
  selectedCamera: null,
  frames: {},
  poses2D: {},
  poses3D: [],
  isCapturing: false,
  isRecording: false,
  systemStatus: null,
  demoMode: false,

  // Setters
  setCameras: (cameras) => set({ cameras }),
  selectCamera: (id) => set({ selectedCamera: id }),
  setDemoMode: (enabled) => set({ demoMode: enabled }),
  setFrame: (cameraId, frame) => set((state) => ({
    frames: { ...state.frames, [cameraId]: frame }
  })),
  setPoses2D: (cameraId, poses) => set((state) => ({
    poses2D: { ...state.poses2D, [cameraId]: poses }
  })),
  setPoses3D: (poses) => set({ poses3D: poses }),
  setCapturing: (value) => set({ isCapturing: value }),
  setRecording: (value) => set({ isRecording: value }),
  setSystemStatus: (status) => set({ systemStatus: status }),

  // API functions
  fetchSystemStatus: async () => {
    try {
      const res = await fetch('/api/status')
      const data = await res.json()
      set({ systemStatus: data })
    } catch (e) {
      console.error('Failed to fetch status:', e)
    }
  },

  fetchCameras: async () => {
    try {
      const res = await fetch('/api/cameras/')
      const data = await res.json()
      set({ cameras: data.cameras })
    } catch (e) {
      console.error('Failed to fetch cameras:', e)
    }
  },

  addCamera: async (camera) => {
    try {
      await fetch('/api/cameras/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(camera)
      })
      get().fetchCameras()
    } catch (e) {
      console.error('Failed to add camera:', e)
    }
  },

  removeCamera: async (id) => {
    try {
      await fetch(`/api/cameras/${id}`, { method: 'DELETE' })
      get().fetchCameras()
    } catch (e) {
      console.error('Failed to remove camera:', e)
    }
  },

  startCamera: async (id) => {
    try {
      await fetch(`/api/cameras/${id}/start`, { method: 'POST' })
      get().fetchCameras()
    } catch (e) {
      console.error('Failed to start camera:', e)
    }
  },

  stopCamera: async (id) => {
    try {
      await fetch(`/api/cameras/${id}/stop`, { method: 'POST' })
      get().fetchCameras()
    } catch (e) {
      console.error('Failed to stop camera:', e)
    }
  },

  startAllCameras: async () => {
    try {
      await fetch('/api/cameras/start-all', { method: 'POST' })
      get().fetchCameras()
    } catch (e) {
      console.error('Failed to start all cameras:', e)
    }
  },

  stopAllCameras: async () => {
    try {
      await fetch('/api/cameras/stop-all', { method: 'POST' })
      get().fetchCameras()
    } catch (e) {
      console.error('Failed to stop all cameras:', e)
    }
  },

  startCapture: async () => {
    try {
      await fetch('/api/capture/start', { method: 'POST' })
      set({ isCapturing: true })
    } catch (e) {
      console.error('Failed to start capture:', e)
    }
  },

  stopCapture: async () => {
    try {
      await fetch('/api/capture/stop', { method: 'POST' })
      set({ isCapturing: false, isRecording: false })
    } catch (e) {
      console.error('Failed to stop capture:', e)
    }
  },

  startRecording: async () => {
    try {
      await fetch('/api/capture/record/start', { method: 'POST' })
      set({ isRecording: true })
    } catch (e) {
      console.error('Failed to start recording:', e)
    }
  },

  stopRecording: async () => {
    try {
      await fetch('/api/capture/record/stop', { method: 'POST' })
      set({ isRecording: false })
    } catch (e) {
      console.error('Failed to stop recording:', e)
    }
  },

  exportRecording: async (format, name) => {
    try {
      const res = await fetch('/api/export/recorded', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ format, name })
      })
      const data = await res.json()
      return data.filename
    } catch (e) {
      console.error('Failed to export:', e)
      throw e
    }
  }
}))

