/**
 * WebSocket service for real-time sensor data
 */

import io from 'socket.io-client';

class WebSocketService {
  constructor() {
    this.socket = null;
    this.isConnected = false;
    this.listeners = {};
  }

  connect() {
    if (this.socket) {
      return;
    }

    this.socket = io('http://localhost:5002', {
      transports: ['websocket', 'polling'],
    });

    this.socket.on('connect', () => {
      console.log('Connected to WebSocket server');
      this.isConnected = true;
    });

    this.socket.on('disconnect', () => {
      console.log('Disconnected from WebSocket server');
      this.isConnected = false;
    });

    this.socket.on('temperature', (data) => {
      this.notifyListeners('temperature', data);
    });

    this.socket.on('vibration', (data) => {
      this.notifyListeners('vibration', data);
    });

    this.socket.on('job_card_update', (data) => {
      this.notifyListeners('job_card_update', data);
    });

    this.socket.on('validation_result', (data) => {
      this.notifyListeners('validation_result', data);
    });

    this.socket.on('connect_error', (error) => {
      console.error('WebSocket connection error:', error);
    });
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
      this.isConnected = false;
    }
  }

  on(event, callback) {
    if (!this.listeners[event]) {
      this.listeners[event] = [];
    }
    this.listeners[event].push(callback);
  }

  off(event, callback) {
    if (this.listeners[event]) {
      this.listeners[event] = this.listeners[event].filter(cb => cb !== callback);
    }
  }

  notifyListeners(event, data) {
    if (this.listeners[event]) {
      this.listeners[event].forEach(callback => callback(data));
    }
  }
}

export const wsService = new WebSocketService();