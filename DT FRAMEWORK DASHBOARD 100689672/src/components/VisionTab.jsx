import React, { useState } from 'react';
import { Box, Button, Paper, Typography, CircularProgress } from '@mui/material';
import { PlayArrow, Stop } from '@mui/icons-material';

const API_BASE_URL = 'http://10.255.255.2:5001/api';

const VisionTab = () => {
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [streamUrl, setStreamUrl] = useState(null);

  const handleStartStream = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/video/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      
      if (response.ok) {
        const data = await response.json();
        setStreamUrl(data.stream_url || 'http://10.255.255.2:5003/video_feed');
        setIsStreaming(true);
        console.log('Camera stream started at:', data.stream_url);
      } else {
        setError('Failed to start livestream: ' + response.statusText);
      }
    } catch (err) {
      setError(`Connection error: ${err.message}`);
      console.error('Error starting livestream:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleStopStream = async () => {
    setIsLoading(true);
    try {
      await fetch(`${API_BASE_URL}/video/stop`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      setIsStreaming(false);
      setStreamUrl(null);
      setError(null);
      console.log('Camera stream stopped');
    } catch (err) {
      console.error('Error stopping livestream:', err);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Box sx={{ 
      display: 'flex', 
      flexDirection: 'column', 
      alignItems: 'center', 
      justifyContent: 'center',
      gap: 3,
      padding: 3,
      height: '100%',
      width: '100%'
    }}>
      {/* Control Buttons */}
      <Box sx={{ display: 'flex', gap: 2 }}>
        <Button
          variant="contained"
          color="success"
          startIcon={<PlayArrow />}
          onClick={handleStartStream}
          disabled={isStreaming || isLoading}
          size="large"
        >
          Start Livestream
        </Button>
        <Button
          variant="contained"
          color="error"
          startIcon={<Stop />}
          onClick={handleStopStream}
          disabled={!isStreaming || isLoading}
          size="large"
        >
          Stop Livestream
        </Button>
      </Box>

      {/* Loading Indicator */}
      {isLoading && (
        <CircularProgress />
      )}

      {/* Error Message */}
      {error && (
        <Paper sx={{ 
          padding: 2, 
          backgroundColor: '#ffebee',
          color: '#c62828',
          borderRadius: 1
        }}>
          <Typography variant="body2">{error}</Typography>
        </Paper>
      )}

      {/* Status Message */}
      <Typography 
        variant="body1" 
        sx={{ 
          color: isStreaming ? '#4caf50' : '#666',
          fontWeight: isStreaming ? 'bold' : 'normal'
        }}
      >
        {isStreaming ? 'Camera is LIVE' : 'Camera is OFFLINE'}
      </Typography>

      {/* Video Stream */}
      {isStreaming && streamUrl && (
        <Paper sx={{ 
          width: '100%', 
          maxWidth: '1000px',
          aspectRatio: '16/9',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: '#000',
          boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)',
          border: '1px solid #2c347f'
        }}>
          <img
            src={streamUrl}
            alt="Camera Feed"
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'contain'
            }}
            onError={(e) => {
              console.error('Error loading stream:', e);
              setError('Failed to load video stream. Make sure the camera is connected and streaming at ' + streamUrl);
            }}
          />
        </Paper>
      )}

      {/* Placeholder when not streaming */}
      {!isStreaming && !isLoading && (
        <Paper sx={{ 
          width: '100%', 
          maxWidth: '1000px',
          aspectRatio: '16/9',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: '#f5f5f5',
          boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)',
          border: '1px solid #2c347f',
          gap: 2
        }}>
          <Typography variant="h6" color="textSecondary">
            Camera feed will appear here when streaming
          </Typography>
          <Typography variant="body2" color="textSecondary">
            Click "Start Livestream" to view the camera feed from 10.255.255.2:5003
          </Typography>
        </Paper>
      )}

      
    </Box>
  );
};

export default VisionTab;
