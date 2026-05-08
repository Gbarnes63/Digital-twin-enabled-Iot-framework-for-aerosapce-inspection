import React from 'react';
import { List, ListItem, ListItemText, Paper, Typography } from '@mui/material';
import { dummyData } from '../data/dummyData';

const LogList = () => {
  return (
    <Paper sx={{ padding: 2, flex: 1, overflow: 'auto' }}>
      <Typography variant="h6">Logs</Typography>
      <List>
        {dummyData.logs.map(log => (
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