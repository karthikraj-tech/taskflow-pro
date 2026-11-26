import { createContext, useContext, useEffect, useRef, useState } from "react";
import { io } from "socket.io-client";
import { useAuth } from "./AuthContext";

const SocketContext = createContext(null);

export function SocketProvider({ children }) {
  const { user } = useAuth();
  const [socket, setSocket] = useState(null);
  const [connectionState, setConnectionState] = useState("offline"); // live | reconnecting | offline
  const [reconnectEpoch, setReconnectEpoch] = useState(0);
  const hasConnectedOnceRef = useRef(false);

  useEffect(() => {
    if (!user) {
      hasConnectedOnceRef.current = false;
      setConnectionState("offline");
      setReconnectEpoch(0);
      setSocket(null);
      return undefined;
    }

    setConnectionState("reconnecting");
    const client = io({
      withCredentials: true,
      transports: ["websocket", "polling"],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
    });

    client.on("connect", () => {
      setConnectionState("live");
      if (hasConnectedOnceRef.current) {
        setReconnectEpoch((prev) => prev + 1);
      } else {
        hasConnectedOnceRef.current = true;
      }
    });

    client.on("disconnect", () => {
      setConnectionState("reconnecting");
    });

    client.on("connect_error", () => {
      setConnectionState("reconnecting");
    });

    client.io.on("reconnect_attempt", () => {
      setConnectionState("reconnecting");
    });

    setSocket(client);

    return () => {
      client.disconnect();
      setSocket(null);
      setConnectionState("offline");
    };
  }, [user?.id]);

  return (
    <SocketContext.Provider value={{ socket, connectionState, reconnectEpoch }}>
      {children}
    </SocketContext.Provider>
  );
}

export function useSocket() {
  const ctx = useContext(SocketContext);
  if (!ctx) {
    throw new Error("useSocket must be used within a SocketProvider.");
  }
  return ctx;
}
