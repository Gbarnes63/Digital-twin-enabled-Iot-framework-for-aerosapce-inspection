import React, { useState } from 'react';
import { Box, Paper, Typography, Button } from '@mui/material';
import GraphTile from './GraphTile';
import TwinGraph from './TwinGraph';
import LogList from './LogList';
import { dummyData } from '../data/dummyData';
import { apiService } from '../services/api';

const Tile = ({ title, value, status, sx }) => (
  <Paper
    sx={{
      padding: 2,
      textAlign: 'center',
      boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)',
      border: '1px solid #2c347f',
      ...sx,
    }}
  >
    <Typography variant="h6">{title}</Typography>
    <Typography variant="h4" sx={{ color: status === 'good' ? '#4caf50' : status === 'bad' ? '#e53935' : status === 'pending' ? '#ff9800' : 'inherit' }}>
      {value}
    </Typography>
  </Paper>
);

const AttributesTile = ({ attributes }) => (
  <Paper sx={{ padding: 2, height: '100%', boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)' }}>
    <Typography variant="h6">Job Card</Typography>
    {Object.entries(attributes).map(([key, value]) => (
      <Box key={key} sx={{ display: 'flex', justifyContent: 'space-between', marginBottom: 1 }}>
        <Typography variant="body2">{key}:</Typography>
        <Typography variant="body2">{value}</Typography>
      </Box>
    ))}
  </Paper>
);

const TilesGrid = ({ tabValue, jobCard, sensorData = null }) => {
  const [streamUrl, setStreamUrl] = useState(null);
  const [visionLoading, setVisionLoading] = useState(false);

  if (tabValue === 4) { // Logs
    return <LogList />;
  }

  const getTopTiles = () => {
    const tData = sensorData?.temperature ?? dummyData.tempData.map(d => ({ value: d.value }));
    const vData = sensorData?.vibration ?? dummyData.vibData.map(d => ({ value: d.value }));

    const compute = (arr) => {
      if (!arr || arr.length === 0) return { min: null, max: null, mean: null, current: null };
      const vals = arr.map(d => Number(d.value ?? d.v || d));
      const min = Math.min(...vals);
      const max = Math.max(...vals);
      const mean = vals.reduce((s, v) => s + v, 0) / vals.length;
      const current = vals[vals.length - 1];
      return { min, max, mean, current };
    };

    if (tabValue === 0) {
      const stats = compute(tData);
      return [
        { title: 'Min', value: stats.min != null ? `${stats.min.toFixed(1)}°C` : '--', status: 'good' },
        { title: 'Max', value: stats.max != null ? `${stats.max.toFixed(1)}°C` : '--', status: stats.max > 25 ? 'bad' : 'good' },
        { title: 'Mean', value: stats.mean != null ? `${stats.mean.toFixed(1)}°C` : '--', status: stats.mean > 25 ? 'bad' : 'good' },
        { title: 'Current', value: stats.current != null ? `${stats.current.toFixed(1)}°C` : '--', status: stats.current > 25 ? 'bad' : 'good' },
      ];
    } else if (tabValue === 1) {
      const stats = compute(vData);
      const safeThreshold = 5.0;
      return [
        { title: 'Current Vib RMS', value: stats.current != null ? `${stats.current.toFixed(2)} m/s²` : '--', status: stats.current <= safeThreshold ? 'good' : 'bad' },
        { title: 'Avg Vib RMS', value: stats.mean != null ? `${stats.mean.toFixed(2)} m/s²` : '--', status: stats.mean <= safeThreshold ? 'good' : 'bad' },
        { title: 'Max Vib RMS', value: stats.max != null ? `${stats.max.toFixed(2)} m/s²` : '--', status: stats.max <= safeThreshold ? 'good' : 'bad' },
        { title: 'Min Vib RMS', value: stats.min != null ? `${stats.min.toFixed(2)} m/s²` : '--', status: stats.min <= safeThreshold ? 'good' : 'bad' },
      ];
    } else {
      const verificationLabel = jobCard?.part_state || dummyData.partState || 'no_job';
      const verStatus = verificationLabel === 'validated' ? 'good' : verificationLabel === 'failed' ? 'bad' : 'pending';
      return [
        { title: 'Current Temp', value: `${dummyData.currentTemp}°C` },
        { title: 'Current Vib', value: `${dummyData.currentVib} m/s²` },
        { title: 'Verification', value: verificationLabel.toString().toUpperCase(), status: verStatus },
        { title: 'Job ID', value: jobCard?.job_id || dummyData.attributes['Job ID'] || '--' },
      ];
    }
  };

  const topTiles = getTopTiles();

  const getRightTile = () => {
    if (tabValue === 2) { // Twin graph
      return <TwinGraph />;
    } else if (tabValue === 3) { // Enable vision
      return (
        <Paper sx={{ padding: 2, height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
          <Typography variant="h6" sx={{ marginBottom: 2 }}>Enable Vision</Typography>
          <Button variant="contained" onClick={async () => {
            try {
              setVisionLoading(true);
              const res = await apiService.startLivestream();
              if (res?.stream_url) setStreamUrl(res.stream_url);
            } catch (e) { console.error(e); }
            setVisionLoading(false);
          }}>{visionLoading ? 'Starting...' : 'Start Livestream'}</Button>
          {streamUrl && (
            <Box sx={{ marginTop: 2 }}>
              <a href={streamUrl} target="_blank" rel="noreferrer">{streamUrl}</a>
            </Box>
          )}
        </Paper>
      );
    } else {
      return <GraphTile tabValue={tabValue} />;
    }
  };

  if (tabValue === 2) {
    return (
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: '1fr 3fr',
          gap: 2,
          padding: 2,
          flex: 1,
          minHeight: 0,
          overflow: 'auto',
        }}
      >
        <AttributesTile attributes={dummyData.attributes} />
        <TwinGraph />
      </Box>
    );
  }

  if (tabValue === 3) {
    return (
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: '1fr 3fr',
          gap: 2,
          padding: 2,
          flex: 1,
          minHeight: 0,
          overflow: 'auto',
        }}
      >
        <AttributesTile attributes={dummyData.attributes} />
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
          {getRightTile()}
        </Box>
      </Box>
    );
  }

  return (
    <Box
      sx={{
        display: 'grid',
        gridTemplateColumns: 'repeat(4, 1fr)',
        gridTemplateRows: '1fr 3fr',
        gap: 2,
        padding: 2,
        flex: 1,
        minHeight: 0,
        overflow: 'auto',
      }}
    >
      {topTiles.map((tile, index) => (
        <Tile key={index} title={tile.title} value={tile.value} status={tile.status} sx={{ gridColumn: 'span 1', gridRow: 1 }} />
      ))}
      <AttributesTile attributes={dummyData.attributes} sx={{ gridColumn: '1 / 2', gridRow: '2 / 3' }} />
      <Box sx={{ gridColumn: '2 / 5', gridRow: '2 / 3' }}>
        {getRightTile()}
      </Box>
    </Box>
  );
};

export default TilesGrid;