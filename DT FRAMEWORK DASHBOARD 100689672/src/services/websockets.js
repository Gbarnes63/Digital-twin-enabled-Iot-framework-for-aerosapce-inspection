import { io } from 'socket.io-client';

const SOCKET_URL = 'http://10.60.225.127:5002';

let socket = null;

export const websocketService = {
  connect({ onSensorUpdate, onJobCardUpdate, onCurrentJobUpdate, onVerificationStatus }) {
    if (socket?.connected) return;

    socket = io(SOCKET_URL, {
      transports: ['websocket'],
      reconnection: true,
      reconnectionDelay: 2000,
      reconnectionAttempts: Infinity,
    });

    socket.on('connect', () => {
      console.log('Socket.IO connected:', socket.id);
    });

    socket.on('sensor_update', (data) => {
      console.log(`sensor_update: ${data.type}`, {
        job_id: data.job_id,
        type: data.type,
        value: data.data.value || data.data.rms || 'N/A',
        timestamp: data.data.timestamp
      });
      onSensorUpdate?.(data);
    });

    socket.on('job_card_update', (data) => {
      console.log('job_card_update:', {
        job_id: data.job_id,
        part_state: data.part_state
      });
      onJobCardUpdate?.(data);
    });

    socket.on('current_job_update', (data) => {
      console.log('current_job_update:', data.job_id);
      onCurrentJobUpdate?.(data);
    });

    socket.on('verification_status_update', (data) => {
      console.log('verification_status_update:', data.status);
      onVerificationStatus?.(data);
    });

    socket.on('disconnect', (reason) => {
      console.warn('Socket.IO disconnected:', reason);
    });

    socket.on('connect_error', (err) => {
      console.error('Socket.IO connection error:', err.message);
    });
  },

  disconnect() {
    socket?.disconnect();
    socket = null;
  }
};
