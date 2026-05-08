import React from 'react';
import { Box, Typography } from '@mui/material';
import logo from '../statics/logo.png';
import logo2 from '../statics/logo.svg';

const Navbar = () => {
  return (<>
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        padding: '14px 24px',
        minHeight: 90,
        backgroundColor: '#2c347f',
        color: 'white',
      }}
    >
      <Box
        component="img"
        src={logo}
        alt="Geminus logo"
        sx={{
          height: 44,
          width: 'auto',
          maxWidth: 160,
          maxHeight: 60,
          marginRight: 2,
          objectFit: 'contain',
        }}
      />
      <Typography variant="h8" sx={{ color: '#bcc5f5' }}>Geminus</Typography>
    </Box>
   
      </>
  );
};

export default Navbar;