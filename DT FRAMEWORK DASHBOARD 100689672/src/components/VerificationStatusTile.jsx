import React from 'react';
import { Paper, Typography, Box } from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import PendingIcon from '@mui/icons-material/Pending';
import ErrorIcon from '@mui/icons-material/Error';
import HistoryIcon from '@mui/icons-material/History';

const COLOUR_MAP = {
  no_job: '#6b7280',
  pending: '#d97706',
  failed: '#dc2626',
  pass: '#16a34a',
};

const LABEL_MAP = {
  no_job: 'No Job',
  pending: 'Pending',
  failed: 'Failed',
  pass: 'Pass',
};

const ICON_MAP = {
  no_job: <HistoryIcon sx={{ fontSize: '2.5rem' }} />,
  pending: <PendingIcon sx={{ fontSize: '2.5rem' }} />,
  failed: <ErrorIcon sx={{ fontSize: '2.5rem' }} />,
  pass: <CheckCircleIcon sx={{ fontSize: '2.5rem' }} />,
};

const VerificationStatusTile = ({ status = 'no_job' }) => (
  <Paper sx={{
    padding: 2,
    textAlign: 'center',
    boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)',
    border: '1px solid #2c347f',
    background: 'linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%)',
    '@keyframes spin': {
      '0%': { transform: 'rotate(0deg)' },
      '100%': { transform: 'rotate(360deg)' },
    },
  }}>
    <Typography variant="caption" sx={{ color: '#6b7280', textTransform: 'uppercase', letterSpacing: 1, fontWeight: 600 }}>
      Part Verification Status
    </Typography>
    
    {/* Status Icon */}
    <Box sx={{ 
      marginTop: 1.5, 
      marginBottom: 1.5,
      display: 'flex', 
      justifyContent: 'center',
      color: COLOUR_MAP[status],
      animation: status === 'pending' ? 'spin 2s linear infinite' : 'none'
    }}>
      {ICON_MAP[status]}
    </Box>

    {/* Status Badge */}
    <Box sx={{ marginBottom: 1.5 }}>
      <Box component="span" sx={{
        display: 'inline-block',
        px: 3,
        py: 1,
        borderRadius: '999px',
        backgroundColor: COLOUR_MAP[status],
        color: 'white',
        fontWeight: 700,
        fontSize: '1rem',
        boxShadow: `0 4px 12px ${COLOUR_MAP[status]}40`,
      }}>
        {LABEL_MAP[status]}
      </Box>
    </Box>

    {/* Status Indicator Dot */}
    <Box sx={{
      width: '12px',
      height: '12px',
      borderRadius: '50%',
      backgroundColor: COLOUR_MAP[status],
      margin: '0 auto 0.5rem',
      boxShadow: `0 0 8px ${COLOUR_MAP[status]}60`,
      animation: status === 'pending' ? 'pulse 2s ease-in-out infinite' : 'none',
      '@keyframes pulse': {
        '0%, 100%': { opacity: 1 },
        '50%': { opacity: 0.5 },
      },
    }} />
  </Paper>
);

export default VerificationStatusTile;
