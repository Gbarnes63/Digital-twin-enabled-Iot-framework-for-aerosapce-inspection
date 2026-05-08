import React from 'react';
import { Tabs, Tab, Box } from '@mui/material';

const DashboardTabs = ({ value, onChange }) => {
  return (
    <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
      <Tabs value={value} onChange={onChange} aria-label="dashboard tabs">
        <Tab label="Temp" />
        <Tab label="Vibration" />
        <Tab label="Twin graph" />
        <Tab label="Vision" />
        <Tab label="Logs" />
      </Tabs>
    </Box>
  );
};

export default DashboardTabs;