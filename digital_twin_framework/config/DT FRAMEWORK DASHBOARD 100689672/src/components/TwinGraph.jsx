import React, { useState } from 'react';
import { Box, Paper, Typography } from '@mui/material';
import { dummyData } from '../data/dummyData';

const TwinGraph = () => {
  const { twinNodes, twinEdges } = dummyData;
  const [selectedNode, setSelectedNode] = useState(null);

  return (
    <Paper sx={{ padding: 2, height: '100%', position: 'relative', overflow: 'auto' }}>
      <Typography variant="h6">Digital Twin Graph</Typography>
      {selectedNode && (
        <Paper
          elevation={0}
          sx={{
            position: 'absolute',
            top: 64,
            right: 24,
            width: 260,
            maxWidth: 'calc(100% - 48px)',
            padding: 2,
            zIndex: 2,
            boxShadow: '0 10px 25px rgba(44, 52, 127, 0.18)',
          }}
        >
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 1 }}>
            <Typography variant="subtitle1">{selectedNode.label}</Typography>
            <button
              onClick={() => setSelectedNode(null)}
              style={{
                border: 'none',
                background: 'transparent',
                color: '#2c347f',
                fontSize: '16px',
                cursor: 'pointer',
              }}
            >
              ×
            </button>
          </Box>
          {Object.entries(selectedNode.details).map(([key, value]) => (
            <Box key={key} sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
              <Typography variant="body2" color="textSecondary">
                {key}
              </Typography>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>
                {value}
              </Typography>
            </Box>
          ))}
        </Paper>
      )}
      <svg width="100%" height="100%" viewBox="0 0 400 300" style={{ minHeight: 300 }}>
        {twinEdges.map((edge, index) => {
          const fromNode = twinNodes.find(n => n.id === edge.from);
          const toNode = twinNodes.find(n => n.id === edge.to);
          return (
            <line
              key={index}
              x1={fromNode.x}
              y1={fromNode.y}
              x2={toNode.x}
              y2={toNode.y}
              stroke="black"
              strokeWidth="2"
            />
          );
        })}
        {twinNodes.map(node => (
          <g key={node.id} onClick={() => setSelectedNode(node)} style={{ cursor: 'pointer' }}>
            <circle cx={node.x} cy={node.y} r="8" fill="#2c347f" />
            <text x={node.x + 14} y={node.y + 4} textAnchor="start" fill="#2c347f" fontSize="10" fontWeight="600">
              {node.label}
            </text>
          </g>
        ))}
      </svg>
    </Paper>
  );
};

export default TwinGraph;