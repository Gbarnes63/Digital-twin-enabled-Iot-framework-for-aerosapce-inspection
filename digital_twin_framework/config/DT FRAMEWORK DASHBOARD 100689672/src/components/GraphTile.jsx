import React, { useState } from 'react';
import { Line } from 'react-chartjs-2';
import { Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend } from 'chart.js';
import { Box, Button, Typography, Paper } from '@mui/material';
import { dummyData } from '../data/dummyData';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend);

const GraphTile = ({ tabValue }) => {
  const [currentGraph, setCurrentGraph] = useState(tabValue === 0 ? 'temp' : tabValue === 1 ? 'vib' : 'temp');
  const [range, setRange] = useState('24h');

  const graphs = {
    temp: { data: dummyData.tempData, label: 'Temperature (°C)', color: 'rgba(255, 99, 132, 1)' },
    vib: { data: dummyData.vibData, label: 'Vibration RMS (m/s²)', color: 'rgba(54, 162, 235, 1)' },
    humidity: { data: dummyData.humidityData, label: 'Humidity (%)', color: 'rgba(75, 192, 192, 1)' },
  };

  const getFilteredData = (data, range) => {
    const now = new Date();
    let hours;
    switch (range) {
      case '5min': hours = 5 / 60; break;
      case '10min': hours = 10 / 60; break;
      case '30min': hours = 0.5; break;
      case '1hr': hours = 1; break;
      case '6hr': hours = 6; break;
      case '12hr': hours = 12; break;
      case '24hr': default: hours = 24; break;
    }
    const cutoff = new Date(now.getTime() - hours * 60 * 60 * 1000);
    return data.filter(d => new Date(d.time) >= cutoff);
  };

  const graph = graphs[currentGraph];
  const filteredData = getFilteredData(graph.data, range);

  const thresholdDatasets = [];
  if (currentGraph === 'temp') {
    thresholdDatasets.push(
      {
        label: 'Safe range min',
        data: filteredData.map(() => 20),
        borderColor: 'rgba(76, 175, 80, 0.6)',
        borderDash: [6, 4],
        pointRadius: 0,
        fill: false,
      },
      {
        label: 'Safe range max',
        data: filteredData.map(() => 22),
        borderColor: 'rgba(76, 175, 80, 0.6)',
        borderDash: [6, 4],
        pointRadius: 0,
        fill: false,
      }
    );
  }

  if (currentGraph === 'vib') {
    thresholdDatasets.push({
      label: 'High threshold',
      data: filteredData.map(() => 5.0),
      borderColor: 'rgba(229, 57, 53, 0.7)',
      borderDash: [6, 4],
      pointRadius: 0,
      fill: false,
    });
  }

  const chartData = {
    labels: filteredData.map(d => new Date(d.time).toLocaleTimeString()),
    datasets: [
      ...thresholdDatasets,
      {
        label: graph.label,
        data: filteredData.map(d => d.value),
        borderColor: graph.color,
        backgroundColor: graph.color.replace('1)', '0.2)'),
        pointRadius: 0,
        tension: 0.3,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { position: 'top' },
      title: { display: true, text: `${graph.label} over time` },
      tooltip: {
        callbacks: {
          label: context => `${context.dataset.label}: ${context.formattedValue}`,
        },
      },
    },
    scales: {
      y: {
        beginAtZero: currentGraph === 'vib',
      },
    },
  };

  const nextGraph = () => {
    const keys = Object.keys(graphs);
    const currentIndex = keys.indexOf(currentGraph);
    setCurrentGraph(keys[(currentIndex + 1) % keys.length]);
  };

  const prevGraph = () => {
    const keys = Object.keys(graphs);
    const currentIndex = keys.indexOf(currentGraph);
    setCurrentGraph(keys[(currentIndex - 1 + keys.length) % keys.length]);
  };

  return (
    <Paper sx={{ padding: 2, height: '100%', display: 'flex', flexDirection: 'column' }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center' }}>
          <Button onClick={prevGraph}>&lt;</Button>
          <Typography sx={{ margin: '0 10px' }}>{currentGraph.charAt(0).toUpperCase() + currentGraph.slice(1)}</Typography>
          <Button onClick={nextGraph}>&gt;</Button>
        </Box>
        <Box>
          {['5min', '10min', '30min', '1hr', '6hr', '12hr', '24hr'].map(r => (
            <Button key={r} variant={range === r ? 'contained' : 'outlined'} size="small" onClick={() => setRange(r)} sx={{ marginLeft: 1 }}>
              {r}
            </Button>
          ))}
        </Box>
      </Box>
      <Box sx={{ flexGrow: 1 }}>
        <Line data={chartData} options={options} />
      </Box>
    </Paper>
  );
};

export default GraphTile;