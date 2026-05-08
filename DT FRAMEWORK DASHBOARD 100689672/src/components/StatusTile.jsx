import React from 'react';
import './StatusTile.css';

const StatusTile = ({ status }) => {
  const getStatusClass = () => {
    switch (status) {
      case 'no-job':
        return 'status-grey';
      case 'pending':
        return 'status-yellow';
      case 'validated':
        return 'status-green';
      case 'scanning':
        return 'status-flashing-orange';
      case 'complete':
        return 'status-green';
      default:
        return '';
    }
  };

  return (
    <div className={`status-tile ${getStatusClass()}`}>
      <p>{status.replace('-', ' ')}</p>
    </div>
  );
};

export default StatusTile;