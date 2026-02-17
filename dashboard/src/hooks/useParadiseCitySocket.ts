"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { io, Socket } from "socket.io-client";

interface UseParadiseCitySocketOptions {
  onBuildingsUpdate?: (buildings: Record<string, any>) => void;
  onEventsUpdate?: (events: any[]) => void;
  onStatusUpdate?: (status: any) => void;
  onNewEvent?: (event: any) => void;
  onConnect?: () => void;
  onDisconnect?: () => void;
  onError?: (error: Error) => void;
}

/**
 * Hook for connecting to Paradise City Flask-SocketIO backend
 * Provides real-time updates for buildings, events, and system status
 */
export function useParadiseCitySocket(options: UseParadiseCitySocketOptions = {}) {
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const socketRef = useRef<Socket | null>(null);
  const optionsRef = useRef(options);

  // Keep options ref up to date
  useEffect(() => {
    optionsRef.current = options;
  }, [options]);

  const connect = useCallback(() => {
    const socketUrl = process.env.NEXT_PUBLIC_FLASK_BACKEND_URL || "http://localhost:5000";
    
    try {
      const socket = io(socketUrl, {
        transports: ["websocket", "polling"], // Fallback to polling if websocket fails
        reconnection: true,
        reconnectionAttempts: 5,
        reconnectionDelay: 1000,
        reconnectionDelayMax: 5000,
        timeout: 10000,
      });

      socketRef.current = socket;

      socket.on("connect", () => {
        console.log("[ParadiseCity] Socket.IO connected");
        setIsConnected(true);
        setError(null);
        optionsRef.current.onConnect?.();
      });

      socket.on("disconnect", (reason) => {
        console.log("[ParadiseCity] Socket.IO disconnected:", reason);
        setIsConnected(false);
        optionsRef.current.onDisconnect?.();
      });

      socket.on("connect_error", (err) => {
        console.error("[ParadiseCity] Socket.IO connection error:", err.message);
        const error = new Error(`Socket.IO connection failed: ${err.message}`);
        setError(error);
        optionsRef.current.onError?.(error);
      });

      // Listen for building updates
      socket.on("buildings_update", (data) => {
        optionsRef.current.onBuildingsUpdate?.(data);
      });

      socket.on("building_update", (data) => {
        // Single building update - merge with existing
        optionsRef.current.onBuildingsUpdate?.({ [data.id || data.building_id]: data });
      });

      // Listen for events
      socket.on("events_update", (data) => {
        optionsRef.current.onEventsUpdate?.(data);
      });

      socket.on("new_event", (data) => {
        optionsRef.current.onNewEvent?.(data);
      });

      // Listen for city state updates
      socket.on("city_state_update", (data) => {
        optionsRef.current.onStatusUpdate?.(data);
      });

      // Initial data on connection
      socket.on("init_data", (data) => {
        if (data.buildings) {
          optionsRef.current.onBuildingsUpdate?.(data.buildings);
        }
        if (data.events) {
          optionsRef.current.onEventsUpdate?.(data.events);
        }
        if (data.status) {
          optionsRef.current.onStatusUpdate?.(data.status);
        }
      });

    } catch (err) {
      console.error("[ParadiseCity] Failed to create Socket.IO connection:", err);
      setError(err instanceof Error ? err : new Error(String(err)));
    }
  }, []);

  const disconnect = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.disconnect();
      socketRef.current = null;
    }
  }, []);

  const emit = useCallback((event: string, data?: any) => {
    if (socketRef.current?.connected) {
      socketRef.current.emit(event, data);
    } else {
      console.warn("[ParadiseCity] Socket not connected, cannot emit:", event);
    }
  }, []);

  // Connect on mount
  useEffect(() => {
    connect();
    return () => disconnect();
  }, [connect, disconnect]);

  return {
    isConnected,
    error,
    emit,
    reconnect: connect,
    socket: socketRef.current,
  };
}

/**
 * Hook that combines Socket.IO with REST API fallback
 * Uses Socket.IO when available, falls back to polling
 */
export function useParadiseCityRealtime(options: UseParadiseCitySocketOptions = {}) {
  const [buildings, setBuildings] = useState<Record<string, any>>({});
  const [events, setEvents] = useState<any[]>([]);
  const [status, setStatus] = useState<any>(null);
  const [isUsingFallback, setIsUsingFallback] = useState(false);

  const handleBuildingsUpdate = useCallback((newBuildings: Record<string, any>) => {
    setBuildings(prev => ({ ...prev, ...newBuildings }));
  }, []);

  const handleEventsUpdate = useCallback((newEvents: any[]) => {
    setEvents(newEvents);
  }, []);

  const handleNewEvent = useCallback((event: any) => {
    setEvents(prev => [event, ...prev].slice(0, 100));
  }, []);

  const handleStatusUpdate = useCallback((newStatus: any) => {
    setStatus(newStatus);
  }, []);

  const handleError = useCallback(() => {
    setIsUsingFallback(true);
  }, []);

  const { isConnected, error, reconnect } = useParadiseCitySocket({
    onBuildingsUpdate: handleBuildingsUpdate,
    onEventsUpdate: handleEventsUpdate,
    onNewEvent: handleNewEvent,
    onStatusUpdate: handleStatusUpdate,
    onError: handleError,
  });

  // Fallback polling when Socket.IO fails
  useEffect(() => {
    if (!isConnected && isUsingFallback) {
      // Poll every 5 seconds as fallback
      const pollBuildings = async () => {
        try {
          const res = await fetch("/api/buildings");
          if (res.ok) {
            const data = await res.json();
            if (data.buildings) {
              setBuildings(data.buildings);
            }
          }
        } catch (err) {
          console.error("[ParadiseCity] Polling error:", err);
        }
      };

      const interval = setInterval(pollBuildings, 5000);
      pollBuildings(); // Initial poll

      return () => clearInterval(interval);
    }
  }, [isConnected, isUsingFallback]);

  return {
    buildings,
    events,
    status,
    isConnected,
    isUsingFallback,
    error,
    reconnect,
  };
}
