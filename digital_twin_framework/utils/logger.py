"""
Logger utility for the Digital Twin Framework.
Provides centralized logging configuration.
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional

from digital_twin_framework.config.settings import LOGGING_CONFIG


class LoggerSetup:
    """Configure and manage application logging."""
    
    _configured = False
    
    @staticmethod
    def configure(
        logger_name: str,
        level: Optional[str] = None,
        log_dir: Optional[str] = None,
    ) -> logging.Logger:
        """
        Configure a logger with file and console handlers.
        
        Args:
            logger_name: Name of the logger
            level: Logging level (default from settings)
            log_dir: Directory for log files (default from settings)
            
        Returns:
            Configured logger instance
        """
        logger = logging.getLogger(logger_name)
        
        # Avoid duplicate handlers
        if logger.handlers:
            return logger
        
        log_level = level or LOGGING_CONFIG["level"]
        log_directory = Path(log_dir or LOGGING_CONFIG["log_dir"])
        
        # Create log directory
        log_directory.mkdir(parents=True, exist_ok=True)
        
        # Set logger level
        logger.setLevel(getattr(logging, log_level))
        
        # Formatter
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, log_level))
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
        # File handler with rotation
        log_file = log_directory / f"{logger_name}.log"
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=LOGGING_CONFIG["max_bytes"],
            backupCount=LOGGING_CONFIG["backup_count"],
        )
        file_handler.setLevel(getattr(logging, log_level))
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        return logger
