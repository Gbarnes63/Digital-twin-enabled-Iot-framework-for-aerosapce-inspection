import React, { useState, useEffect } from 'react';
import { Box, Paper, Typography } from '@mui/material';
import { dummyData } from '../data/dummyData';
import { apiService } from '../services/api';

const TwinGraph = () => {
  const [nodes, setNodes] = useState(dummyData.twinNodes);
  const [edges, setEdges] = useState(dummyData.twinEdges);
  const [selectedNode, setSelectedNode] = useState(null);
  const [twinDetail, setTwinDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Fetch digital twins from API on mount
  // useEffect(() => {
  //   // Uncomment when Azure is ready:
  //   // apiService.getDigitalTwins().then(data => {
  //   //   const graphNodes = data.map((twin, i) => ({
  //   //     id: twin.id,
  //   //     label: twin.id,
  //   //     x: 80 + (i % 3) * 120,
  //   //     y: 80 + Math.floor(i / 3) * 100,
  //   //     details: twin.properties,
  //   //   }));
  //   //   const graphEdges = data.flatMap(twin =>
  //   //     twin.relationships.map(rel => ({ from: twin.id, to: rel.targetId }))
  //   //   );
  //   //   setNodes(graphNodes);
  //   //   setEdges(graphEdges);
  //   // });
  // }, []);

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
          {Object.entries(twinDetail?.properties ?? selectedNode.details ?? {}).map(([key, value]) => (
            <Box key={key} sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
              <Typography variant="body2" color="textSecondary">
                {key}
              </Typography>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>
                {typeof value === 'object' ? JSON.stringify(value) : String(value)}
              </Typography>
            </Box>
          ))}
          {loadingDetail && <Typography variant="body2">Loading...</Typography>}
        </Paper>
      )}
      <svg width="100%" height="100%" viewBox="0 0 400 300" style={{ minHeight: 300 }}>
        {edges.map((edge, index) => {
          const fromNode = nodes.find(n => n.id === edge.from || n.id === String(edge.from));
          const toNode = nodes.find(n => n.id === edge.to || n.id === String(edge.to));
          if (!fromNode || !toNode) return null;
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
        {nodes.map(node => (
          <g
            key={node.id}
            onClick={async () => {
              setSelectedNode(node);
              setTwinDetail(null);
              // Uncomment when Azure is ready:
              // setLoadingDetail(true);
              // try {
              //   const detail = await apiService.getDigitalTwin(node.id || node.label);
              //   setTwinDetail(detail);
              // } finally {
              //   setLoadingDetail(false);
              // }
            }}
            style={{ cursor: 'pointer' }}
          >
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