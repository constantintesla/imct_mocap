import { useEffect, useRef, useCallback, useState } from 'react'
import { useStore } from '../store'

interface WebSocketMessage {
  type: string
  data: any
  timestamp: number
}

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null)
  const [isConnected, setIsConnected] = useState(false)
  const reconnectTimeoutRef = useRef<number | null>(null)
  
  const { setFrame, setPoses2D, setPoses3D } = useStore()

  const handleMessage = useCallback((event: MessageEvent) => {
    try {
      const message: WebSocketMessage = JSON.parse(event.data)
      
      switch (message.type) {
        case 'frame':
          setFrame(message.data.camera_id, message.data)
          break
          
        case 'pose_2d':
          setPoses2D(message.data.camera_id, message.data.poses)
          break
          
        case 'pose_3d':
          setPoses3D(message.data.poses)
          break
          
        case 'status':
          // Handle status updates
          break
          
        case 'error':
          console.error('WebSocket error:', message.data.message)
          break
      }
    } catch (e) {
      console.error('Failed to parse WebSocket message:', e)
    }
  }, [setFrame, setPoses2D, setPoses3D])

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return
    }

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws`
    
    try {
      wsRef.current = new WebSocket(wsUrl)
      
      wsRef.current.onopen = () => {
        console.log('WebSocket connected')
        setIsConnected(true)
        
        // Subscribe to all streams
        wsRef.current?.send(JSON.stringify({
          type: 'subscribe',
          stream: 'all'
        }))
      }
      
      wsRef.current.onclose = () => {
        console.log('WebSocket disconnected')
        setIsConnected(false)
        
        // Attempt reconnect after 3 seconds
        reconnectTimeoutRef.current = window.setTimeout(() => {
          connect()
        }, 3000)
      }
      
      wsRef.current.onerror = (error) => {
        console.error('WebSocket error:', error)
      }
      
      wsRef.current.onmessage = handleMessage
    } catch (e) {
      console.error('Failed to connect WebSocket:', e)
    }
  }, [handleMessage])

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
    }
    
    if (wsRef.current) {
      wsRef.current.close()
      wsRef.current = null
    }
    
    setIsConnected(false)
  }, [])

  const send = useCallback((data: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data))
    }
  }, [])

  useEffect(() => {
    return () => {
      disconnect()
    }
  }, [disconnect])

  return { isConnected, connect, disconnect, send }
}

