import React, { useState, useEffect } from 'react';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import { Box } from '@mui/material';
import Navbar from './components/Navbar';
import DashboardTabs from './components/DashboardTabs';
import TilesGrid from './components/TilesGrid';
import { apiService } from './services/api';
import { websocketService } from './services/websockets';

const theme = createTheme({
  palette: {
    primary: {
      main: '#2c347f',
    },
  },
});

const App = () => {
  const [tabValue, setTabValue] = useState(0);
  const [jobCard, setJobCard] = useState(null);
  const [sensorData, setSensorData] = useState(null);
  const [verificationStatus, setVerificationStatus] = useState('no_job');
  const [currentJobId, setCurrentJobId] = useState(null);

  const handleTabChange = (event, newValue) => {
    setTabValue(newValue);
  };

  // Seed on mount and subscribe to all Socket.IO events
  useEffect(() => {
    console.log('Mounting - seeding initial data');

    apiService.getCurrentJob().then(job => {
      if (job?.job_id) {
        console.log('Seeded current job:', job.job_id);
        setCurrentJobId(job.job_id);
        setJobCard(job);
        apiService.getSensorData(job.job_id).then(data => {
          if (data) {
            console.log('Seeded sensor data:', {
              temp_count: data.temperature?.length || 0,
              vib_count: data.vibration?.length || 0
            });
            setSensorData(data);
          }
        });
      } else {
        console.log('No current job found on seed');
      }
    });

    console.log('Connecting Socket.IO');
    websocketService.connect({
      onSensorUpdate: (update) => {
        console.log(`onSensorUpdate: ${update.type}`, {
          job_id: update.job_id,
          value: update.data.value || update.data.rms || 'N/A'
        });
        setSensorData(prev => {
          const base = prev || { temperature: [], vibration: [] };
          if (update.type === 'temperature') {
            const newData = { ...base, temperature: [...base.temperature, update.data] };
            console.log(`Temperature array: ${newData.temperature.length} items`);
            return newData;
          }
          if (update.type === 'vibration') {
            const newData = { ...base, vibration: [...base.vibration, update.data] };
            console.log(`Vibration array: ${newData.vibration.length} items`);
            return newData;
          }
          return base;
        });
      },
      onJobCardUpdate: (data) => {
        console.log('onJobCardUpdate:', data.job_id);
        setJobCard(data);
        setCurrentJobId(data.job_id);
        const stateMap = { validated: 'pass', failed: 'failed', pending: 'pending', scanning: 'pending' };
        setVerificationStatus(stateMap[data.part_state] || 'pending');
      },
      onCurrentJobUpdate: (data) => {
        console.log('onCurrentJobUpdate:', data.job_id);
        setCurrentJobId(data.job_id);
        setJobCard(data);
      },
      onVerificationStatus: (data) => {
        console.log('onVerificationStatus:', data.status);
        setVerificationStatus(data.status);
      },
    });

    return () => {
      console.log('Disconnecting Socket.IO on unmount');
      websocketService.disconnect();
    };
  }, []);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
        <Navbar />
        <DashboardTabs value={tabValue} onChange={handleTabChange} />
        <Box sx={{ flex: 1, overflow: 'hidden' }}>
          <TilesGrid
            tabValue={tabValue}
            jobCard={jobCard}
            sensorData={sensorData}
            verificationStatus={verificationStatus}
          />
        </Box>
      </Box>
    </ThemeProvider>
  );
};

export default App;
