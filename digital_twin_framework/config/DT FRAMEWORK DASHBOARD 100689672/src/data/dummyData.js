// Dummy data for the dashboard

const randomBetween = (min, max) => Math.random() * (max - min) + min;
const maybeOutlier = (chance, normalValue, range, outlierValue) => {
  return Math.random() < chance ? outlierValue : randomBetween(range[0], range[1]);
};

const generateTempSeries = (hours, intervalMinutes) => {
  const data = [];
  const now = new Date();
  const points = (hours * 60) / intervalMinutes;
  for (let i = points; i >= 0; i--) {
    const time = new Date(now.getTime() - i * intervalMinutes * 60 * 1000);
    data.push({
      time: time.toISOString(),
      value: maybeOutlier(0.08, 21, [20, 22], Math.random() < 0.5 ? randomBetween(18, 19) : randomBetween(23, 24)),
    });
  }
  return data;
};

const generateVibSeries = (hours, intervalMinutes) => {
  const data = [];
  const now = new Date();
  const points = (hours * 60) / intervalMinutes;
  for (let i = points; i >= 0; i--) {
    const time = new Date(now.getTime() - i * intervalMinutes * 60 * 1000);
    data.push({
      time: time.toISOString(),
      value: maybeOutlier(0.1, 3.5, [1.0, 4.5], randomBetween(5.2, 7.5)),
    });
  }
  return data;
};

const generateHumiditySeries = (hours, intervalMinutes) => {
  const data = [];
  const now = new Date();
  const points = (hours * 60) / intervalMinutes;
  for (let i = points; i >= 0; i--) {
    const time = new Date(now.getTime() - i * intervalMinutes * 60 * 1000);
    data.push({
      time: time.toISOString(),
      value: maybeOutlier(0.1, 48, [40, 55], Math.random() < 0.5 ? randomBetween(30, 37) : randomBetween(60, 68)),
    });
  }
  return data;
};

export const dummyData = {
  currentTemp: 21.4,
  currentVib: 2.7,
  jobState: 'Active Job',
  partState: 'Pending',
  attributes: {
    'Job Card Number': 'JC-12345',
    'GRN ID': 'GRN-67890',
    'Time Created': '2023-10-01 14:30:00',
    'Part ID': 'P-98765',
    'Customer': 'ABC Corp',
  },
  tempData: generateTempSeries(24, 10), // 24 hours, 10 min intervals
  vibData: generateVibSeries(24, 10),
  humidityData: generateHumiditySeries(24, 10),
  logs: [
    { id: 1, timestamp: '2023-10-01 15:00:00', message: 'System started', level: 'info' },
    { id: 2, timestamp: '2023-10-01 15:05:00', message: 'Temperature sensor initialized', level: 'info' },
    { id: 3, timestamp: '2023-10-01 15:10:00', message: 'Vibration data received', level: 'info' },
    { id: 4, timestamp: '2023-10-01 15:15:00', message: 'Job started: JC-12345', level: 'info' },
    { id: 5, timestamp: '2023-10-01 15:20:00', message: 'Part scanning initiated', level: 'info' },
    { id: 6, timestamp: '2023-10-01 15:25:00', message: 'Humidity level normal', level: 'info' },
    { id: 7, timestamp: '2023-10-01 15:30:00', message: 'Validation process started', level: 'info' },
    { id: 8, timestamp: '2023-10-01 15:35:00', message: 'Twin graph updated', level: 'info' },
    { id: 9, timestamp: '2023-10-01 15:40:00', message: 'Camera feed enabled', level: 'info' },
    { id: 10, timestamp: '2023-10-01 15:45:00', message: 'Log entry 10', level: 'info' },
    // Add more as needed
  ],
  twinNodes: [
    {
      id: 1,
      label: 'Sensor 1',
      x: 100,
      y: 100,
      details: {
        'Device Type': 'Temperature Sensor',
        'Status': 'Online',
        'Battery': '89%',
        'Last Checked': '2 min ago',
        'Location': 'Assembly Line A',
      },
    },
    {
      id: 2,
      label: 'Actuator 1',
      x: 200,
      y: 150,
      details: {
        'Device Type': 'Linear Actuator',
        'Status': 'Idle',
        'Last Action': 'Extended',
        'Health': 'Good',
        'Location': 'Station B',
      },
    },
    {
      id: 3,
      label: 'Controller',
      x: 150,
      y: 200,
      details: {
        'Device Type': 'Central Controller',
        'Status': 'Online',
        'Uptime': '72 hrs',
        'Load': '64%',
        'Firmware': 'v4.2.1',
      },
    },
    {
      id: 4,
      label: 'Database',
      x: 250,
      y: 100,
      details: {
        'Device Type': 'Data Store',
        'Status': 'Online',
        'Records': '12,480',
        'Last Sync': '15 sec ago',
        'Location': 'Cloud',
      },
    },
  ],
  twinEdges: [
    { from: 1, to: 3 },
    { from: 2, to: 3 },
    { from: 3, to: 4 },
  ],
};