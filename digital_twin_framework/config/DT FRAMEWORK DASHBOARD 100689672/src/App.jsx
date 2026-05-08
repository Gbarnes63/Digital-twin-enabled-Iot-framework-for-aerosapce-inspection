import React, { useState } from 'react';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import { Box } from '@mui/material';
import Navbar from './components/Navbar';
import DashboardTabs from './components/DashboardTabs';
import TilesGrid from './components/TilesGrid';

const theme = createTheme({
  palette: {
    primary: {
      main: '#2c347f',
    },
  },
});

const App = () => {
  const [tabValue, setTabValue] = useState(0);

  const handleTabChange = (event, newValue) => {
    setTabValue(newValue);
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
        <Navbar />
        <DashboardTabs value={tabValue} onChange={handleTabChange} />
        <TilesGrid tabValue={tabValue} />
      </Box>
    </ThemeProvider>
  );
};

export default App;