import React, { useState } from 'react';
import { Box, Paper, Typography, Button } from '@mui/material';
import GraphTile from './GraphTile';
import TwinGraph from './TwinGraph';
import VisionTab from './VisionTab';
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
  <Paper sx={{ padding: 2, height: '100%', boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)', border: '1px solid #2c347f', overflow: 'auto' }}>
    <Typography variant="h6" sx={{ marginBottom: 1.5 }}>Job Card </Typography>
    {attributes ? Object.entries(attributes).map(([key, value]) => (
      <Box key={key} sx={{ display: 'flex', justifyContent: 'space-between', marginBottom: 1 }}>
        <Typography variant="body2" sx={{ fontWeight: 500, color: '#6b7280' }}>{key}:</Typography>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>{value || '-'}</Typography>
      </Box>
    )) : (
      <Typography variant="body2" color="textSecondary">No active job detected in Twin</Typography>
    )}
  </Paper>
);

const TilesGrid = ({ tabValue, jobCard, sensorData = { temperature: [], vibration: [] }, verificationStatus }) => {
  // Log sensor data changes
  React.useEffect(() => {
    console.log('sensorData changed:', {
      temp_count: sensorData?.temperature?.length || 0,
      vib_count: sensorData?.vibration?.length || 0,
      latest_temp: sensorData?.temperature?.[sensorData.temperature.length - 1],
      latest_vib: sensorData?.vibration?.[sensorData.vibration.length - 1],
    });
  }, [sensorData]);

  const getJobCardAttributes = () => {
    if (!jobCard) return null;
    return {
      'Twin ID': jobCard.id,
      'Job ID': jobCard.job_id,
      'Status': jobCard.status?.toUpperCase(),
      'Part State': jobCard.part_state?.toUpperCase(),
      'Customer': jobCard.customer_name,
      'Shelf': jobCard.shelf_position,
      'Last Update': jobCard.timestamp ? new Date(jobCard.timestamp).toLocaleTimeString() : '-',
    };
  };

  const computeStats = (arr, label = 'data') => {
    if (!arr || arr.length === 0) {
      console.log(`${label} array is empty`);
      return { min: null, max: null, mean: null, current: null };
    }
    
    const vals = arr.map(d => Number(d.value ?? d.rms ?? d.v ?? d));

    console.log(`${label} computation:`, {
      array_length: arr.length,
      raw_values: arr.slice(-3).map(d => ({ value: d.value, rms: d.rms, v: d.v })),
      numeric_values: vals.slice(-3),
    });
    
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const mean = vals.reduce((s, v) => s + v, 0) / vals.length;
    const current = vals[vals.length - 1];
    
    console.log(`${label} stats:`, { min, max, mean, current });
    return { min, max, mean, current };
  };

  const tempStats = computeStats(sensorData?.temperature || [], 'TEMPERATURE');
  const vibStats = computeStats(sensorData?.vibration || [], 'VIBRATION');

  const getTempTiles = () => [
    { title: 'Min', value: tempStats.min != null ? `${tempStats.min.toFixed(1)}°C` : '--', status: 'good' },
    { title: 'Max', value: tempStats.max != null ? `${tempStats.max.toFixed(1)}°C` : '--', status: tempStats.max > 25 ? 'bad' : 'good' },
    { title: 'Mean', value: tempStats.mean != null ? `${tempStats.mean.toFixed(1)}°C` : '--', status: tempStats.mean > 25 ? 'bad' : 'good' },
    { title: 'Current', value: tempStats.current != null ? `${tempStats.current.toFixed(1)}°C` : '--', status: tempStats.current > 25 ? 'bad' : 'good' },
  ];

  const getVibrationTiles = () => [
    { title: 'Min RMS', value: vibStats.min != null ? `${vibStats.min.toFixed(3)}` : '--', status: 'good' },
    { title: 'Max RMS', value: vibStats.max != null ? `${vibStats.max.toFixed(3)}` : '--', status: vibStats.max > 5 ? 'bad' : 'good' },
    { title: 'Mean RMS', value: vibStats.mean != null ? `${vibStats.mean.toFixed(3)}` : '--', status: vibStats.mean > 5 ? 'bad' : 'good' },
    { title: 'Current RMS', value: vibStats.current != null ? `${vibStats.current.toFixed(3)}` : '--', status: vibStats.current > 5 ? 'bad' : 'good' },
  ];

  const getTopTiles = () => {
    const verificationLabel = jobCard?.part_state || verificationStatus || 'no_job';
    const verStatus = verificationLabel === 'validated' || verificationLabel === 'pass'
      ? 'good'
      : verificationLabel === 'failed'
      ? 'bad'
      : 'pending';

    if (tabValue === 0) return getTempTiles();
    if (tabValue === 1) return getVibrationTiles();
    // For other tabs, show summary
    return [
      { title: 'Temperature', value: tempStats.current != null ? `${tempStats.current.toFixed(1)}°C` : '--', status: tempStats.current > 25 ? 'bad' : 'good' },
      { title: 'Vibration (RMS)', value: vibStats.current != null ? `${vibStats.current.toFixed(2)}` : '--', status: vibStats.current > 5 ? 'bad' : 'good' },
      { title: 'Verification', value: verificationLabel.toString().toUpperCase(), status: verStatus },
      { title: 'Job ID', value: jobCard?.job_id || '--', status: null },
    ];
  };

  const topTiles = getTopTiles();
  const jobCardAttributes = getJobCardAttributes();

  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gridTemplateRows: 'auto 1fr', gap: 2, padding: 2, height: '100%' }}>
      {topTiles.map((tile, index) => (
        <Tile key={index} {...tile} />
      ))}
      <Box sx={{ gridColumn: '1 / 2' }}>
        <AttributesTile attributes={jobCardAttributes} />
      </Box>
      <Box sx={{ gridColumn: '2 / 5' }}>
        {tabValue === 0 ? (
          <GraphTile type="temp" sensorData={sensorData} />
        ) : tabValue === 1 ? (
          <GraphTile type="vib" sensorData={sensorData} />
        ) : tabValue === 2 ? (
          <TwinGraph />
        ) : tabValue === 3 ? (
          <VisionTab />
        ) : (
          <Paper sx={{ padding: 2 }}><Typography>Logs</Typography></Paper>
        )}
      </Box>
    </Box>
  );
};

export default TilesGrid;