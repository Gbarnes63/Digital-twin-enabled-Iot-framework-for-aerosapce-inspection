/**
 * API service for REST endpoints
 * Communicates with backend server to query Azure Digital Twins and sensor data
 */

const API_BASE_URL = 'http://10.60.225.127:5001/api';

export const apiService = {
  /**
   * Get logs from the backend
   */
  async getLogs() {
    try {
      const response = await fetch(`${API_BASE_URL}/logs`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching logs:', error);
      return [];
    }
  },

  /**
   * Get all digital twins
   */
  async getDigitalTwins() {
    try {
      const response = await fetch(`${API_BASE_URL}/digital-twins`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching digital twins:', error);
      return [];
    }
  },

  /**
   * Get a single digital twin's full details by ID
   */
  async getDigitalTwin(twinId) {
    try {
      const response = await fetch(`${API_BASE_URL}/digital-twins/${twinId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error(`Error fetching twin ${twinId}:`, error);
      return { id: twinId, properties: {} };
    }
  },

  /**
   * Get the current active job
   */
  async getCurrentJob() {
    try {
      const response = await fetch(`${API_BASE_URL}/current-job`);
      if (!response.ok) return null;
      return await response.json();
    } catch (error) {
      console.error('Error fetching current job:', error);
      return null;
    }
  },

  /**
   * Query job card state from ADT
   * @param {number} jobId - The job ID to query
   */
  async getJobCard(jobId) {
    try {
      const response = await fetch(`${API_BASE_URL}/job-card/${jobId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error(`Error fetching job card ${jobId}:`, error);
      return null;
    }
  },

  /**
   * Get sensor data (temperature and vibration) for a job
   * @param {number} jobId - The job ID to query
   */
  async getSensorData(jobId) {
    try {
      const response = await fetch(`${API_BASE_URL}/sensor-data/${jobId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error(`Error fetching sensor data for job ${jobId}:`, error);
      return { job_id: jobId, temperature: [], vibration: [] };
    }
  },

  /**
   * Submit sensor reading to the backend
   * @param {object} sensorReading - The sensor reading object
   */
  async submitSensorReading(sensorReading) {
    try {
      const response = await fetch(`${API_BASE_URL}/sensor-reading`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(sensorReading),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error submitting sensor reading:', error);
      throw error;
    }
  },

  /**
   * Start camera livestream
   */
  async startLivestream() {
    try {
      const response = await fetch(`${API_BASE_URL}/start-livestream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error starting livestream:', error);
      throw error;
    }
  },

  /**
   * Poll for job card status with exponential backoff
   * @param {number} jobId - The job ID to monitor
   * @param {function} callback - Callback function called when status changes
   * @param {number} maxWaitTime - Maximum time to wait in milliseconds (default 120000 = 2 minutes)
   */
  async pollJobCardStatus(jobId, callback, maxWaitTime = 120000) {
    const startTime = Date.now();
    const pollInterval = 10000; // 10 seconds

    const poll = async () => {
      if (Date.now() - startTime > maxWaitTime) {
        console.warn(`Job card status poll timeout for job ${jobId}`);
        callback({ status: 'timeout', partState: 'unknown' });
        return;
      }

      try {
        const jobCard = await this.getJobCard(jobId);
        if (jobCard && jobCard.part_state) {
          console.log(`Job card ${jobId} status: ${jobCard.part_state}`);
          callback({ status: 'success', partState: jobCard.part_state, data: jobCard });

          // Stop polling if validation is complete
          if (jobCard.part_state === 'validated' || jobCard.part_state === 'failed') {
            return;
          }
        }

        // Continue polling
        setTimeout(poll, pollInterval);
      } catch (error) {
        console.error('Error polling job card status:', error);
        setTimeout(poll, pollInterval);
      }
    };

    // Start polling
    poll();
  },

  /**
   * Continuously fetch sensor data for a job
   * @param {number} jobId - The job ID to monitor
   * @param {function} callback - Callback function called with sensor data
   * @param {number} interval - Poll interval in milliseconds (default 10000 = 10 seconds)
   * @param {number} maxDuration - Maximum duration to poll in milliseconds (default 60000 = 60 seconds)
   */
  async streamSensorData(jobId, callback, interval = 10000, maxDuration = 60000) {
    const startTime = Date.now();
    let pollId = null;

    const poll = async () => {
      if (Date.now() - startTime > maxDuration) {
        console.log(`Sensor data streaming stopped for job ${jobId} (duration exceeded)`);
        clearInterval(pollId);
        return;
      }

      try {
        const sensorData = await this.getSensorData(jobId);
        if (sensorData) {
          callback(sensorData);
        }
      } catch (error) {
        console.error('Error fetching sensor data:', error);
      }
    };

    // Poll immediately and then every interval
    await poll();
    pollId = setInterval(poll, interval);

    // Return function to stop polling
    return () => clearInterval(pollId);
  },

  /**
   * Validate QR code with Azure Function App
   * @param {string} qrData - The QR code data (job card info)
   * @returns {Promise<object>} - Validation result with status and data
   */
  async validateQRCode(qrData) {
    try {
      const response = await fetch(`${API_BASE_URL}/validate-qr`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ qr_data: qrData }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error validating QR code:', error);
      throw error;
    }
  },
};