import { useEffect, useRef, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { io, type Socket } from "socket.io-client";
import { tokenStore } from "../api/client";
import { useAuth } from "../auth/useAuth";

export interface RealtimeEvent {
  event_id: string;
  event_type: string;
  team_id: string;
  item_id: string;
  version: number;
  actor_id: string;
  timestamp: string;
  payload: Record<string, unknown>;
}

const REALTIME_EVENTS = [
  "task.created",
  "task.assigned",
  "task.updated",
  "task.status_changed",
  "approval.submitted",
  "approval.approved",
  "approval.rejected",
] as const;

const MAX_SEEN_EVENTS = 500;
const SOCKET_URL =
  import.meta.env.VITE_SOCKET_URL?.trim().replace(/\/+$/, "") || undefined;

export function SocketProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const seenRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    const token = tokenStore.get();
    if (!user || !token) {
      return;
    }

    const socket: Socket = io(SOCKET_URL, {
      auth: { token },
      path: "/socket.io",
      transports: ["polling", "websocket"],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 10_000,
    });

    const handleReconnect = () => {
      queryClient.invalidateQueries({ queryKey: ["items"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    };

    const handleEvent = (event: RealtimeEvent) => {
      if (!event || !event.event_id) return;
      const seen = seenRef.current;
      if (seen.has(event.event_id)) return;
      seen.add(event.event_id);
      if (seen.size > MAX_SEEN_EVENTS) {
        const oldest = seen.values().next().value;
        if (oldest) seen.delete(oldest);
      }

      queryClient.invalidateQueries({ queryKey: ["items"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      if (event.item_id) {
        queryClient.invalidateQueries({ queryKey: ["item", event.item_id] });
        queryClient.invalidateQueries({ queryKey: ["item-events", event.item_id] });
      }
    };

    socket.io.on("reconnect", handleReconnect);
    for (const eventName of REALTIME_EVENTS) {
      socket.on(eventName, handleEvent);
    }

    return () => {
      socket.io.off("reconnect", handleReconnect);
      for (const eventName of REALTIME_EVENTS) {
        socket.off(eventName, handleEvent);
      }
      socket.disconnect();
    };
  }, [user, queryClient]);

  return children;
}
