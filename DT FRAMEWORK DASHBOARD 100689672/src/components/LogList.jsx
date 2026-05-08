import React, { useState, useEffect } from 'react';
import { List, ListItem, ListItemText, Paper, Typography } from '@mui/material';
import { apiService } from '../services/api';

const LogList = () => {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchLogs = async () => {
      try {
        const fetchedLogs = await apiService.getLogs();
        setLogs(fetchedLogs);
      } catch (error) {
        console.error('Failed to fetch logs:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchLogs();
  }, []);

  if (loading) {
    return (
      <Paper sx={{ padding: 2, flex: 1, overflow: 'auto' }}>
        <Typography variant="h6">Logs</Typography>
        <Typography>Loading logs...</Typography>
      </Paper>
    );
  }

  return (
    <Paper sx={{ padding: 2, flex: 1, overflow: 'auto' }}>
      <Typography variant="h6">Logs</Typography>
      <List>
        {logs.map(log => (
          <ListItem key={log.id}>
            <ListItemText
              primary={`${log.timestamp} - ${log.message}`}
              secondary={`Level: ${log.level}`}
            />
          </ListItem>
        ))}
      </List>
    </Paper>
  );
};

export default LogList;