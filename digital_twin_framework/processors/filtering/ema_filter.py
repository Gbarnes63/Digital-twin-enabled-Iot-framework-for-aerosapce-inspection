"""EMA low-pass filter for sensor data smoothing."""

import logging
from typing import Optional, List, Deque
from collections import deque
from dataclasses import dataclass


logger = logging.getLogger(__name__)


@dataclass
class FilterConfig:
    """Configuration for EMA filter."""
    
    alpha: float  # Smoothing factor (0.0-1.0)
    window_size: int = 5  # Number of samples to keep in history
    
    def __post_init__(self):
        """Validate configuration."""
        if not 0.0 <= self.alpha <= 1.0:
            raise ValueError(f"Alpha must be between 0.0 and 1.0, got {self.alpha}")
        if self.window_size < 1:
            raise ValueError(f"Window size must be >= 1, got {self.window_size}")


class EMAFilter:
    """Exponential moving average filter: EMA_t = α*x_t + (1-α)*EMA_(t-1)."""
    
    def __init__(
        self,
        alpha: float = 0.7,
        window_size: int = 5,
        initial_value: Optional[float] = None,
    ):
        self.config = FilterConfig(alpha=alpha, window_size=window_size)
        self.ema = initial_value
        self.sample_history: Deque[float] = deque(
            maxlen=window_size
        )
        
        if initial_value is not None:
            self.sample_history.append(initial_value)
        
        logger.debug(
            f"EMA Filter initialized with α={alpha}, "
            f"window_size={window_size}"
        )
    
    def filter(self, value: float) -> float:
        """
        Apply EMA filter to a new measurement.
        
        Args:
            value: New sensor measurement
            
        Returns:
            Filtered (smoothed) value
        """
        if not isinstance(value, (int, float)):
            raise TypeError(f"Expected numeric value, got {type(value)}")
        
        # First sample
        if self.ema is None:
            self.ema = value
            logger.debug(f"EMA initialized with first sample: {value}")
        else:
            # Apply EMA formula
            self.ema = (
                self.config.alpha * value +
                (1 - self.config.alpha) * self.ema
            )
        
        # Keep track of samples
        self.sample_history.append(value)
        
        return self.ema
    
    def get_value(self) -> Optional[float]:
        """Get current EMA value."""
        return self.ema
    
    def get_history(self) -> List[float]:
        """Get historical samples in the window."""
        return list(self.sample_history)
    
    def get_statistics(self) -> dict:
        """Get statistics about current samples."""
        if not self.sample_history:
            return {
                "count": 0,
                "mean": None,
                "min": None,
                "max": None,
            }
        
        samples = list(self.sample_history)
        
        return {
            "count": len(samples),
            "mean": sum(samples) / len(samples),
            "min": min(samples),
            "max": max(samples),
            "range": max(samples) - min(samples),
            "ema": self.ema,
        }
    
    def reset(self, initial_value: Optional[float] = None) -> None:
        """
        Reset filter to initial state.
        
        Args:
            initial_value: New initial EMA value
        """
        self.ema = initial_value
        self.sample_history.clear()
        
        if initial_value is not None:
            self.sample_history.append(initial_value)
        
        logger.debug("EMA Filter reset")
    
    def set_alpha(self, alpha: float) -> None:
        """
        Update smoothing factor.
        
        Args:
            alpha: New smoothing factor
        """
        if not 0.0 <= alpha <= 1.0:
            raise ValueError(
                f"Alpha must be between 0.0 and 1.0, got {alpha}"
            )
        
        self.config.alpha = alpha
        logger.debug(f"EMA filter alpha updated to {alpha}")


class MultiSeriesEMAFilter:
    """Manages EMA filters for multiple sensor series simultaneously."""

    def __init__(self, alpha: float = 0.3, window_size: int = 5):
        self.config = FilterConfig(alpha=alpha, window_size=window_size)
        self.filters: dict[str, EMAFilter] = {}
    
    def add_series(
        self,
        series_id: str,
        initial_value: Optional[float] = None,
    ) -> None:
        if series_id in self.filters:
            logger.warning(f"Series {series_id} already exists, replacing")
        
        self.filters[series_id] = EMAFilter(
            alpha=self.config.alpha,
            window_size=self.config.window_size,
            initial_value=initial_value,
        )
        logger.debug(f"Added series: {series_id}")
    
    def filter(self, series_id: str, value: float) -> float:
        if series_id not in self.filters:
            raise KeyError(f"Unknown series: {series_id}")
        
        return self.filters[series_id].filter(value)
    
    def get_value(self, series_id: str) -> Optional[float]:
        """Get current EMA value for a series."""
        if series_id not in self.filters:
            raise KeyError(f"Unknown series: {series_id}")
        
        return self.filters[series_id].get_value()
    
    def get_all_values(self) -> dict[str, float]:
        """Get current EMA values for all series."""
        return {
            series_id: filt.get_value()
            for series_id, filt in self.filters.items()
        }
    
    def remove_series(self, series_id: str) -> None:
        """Remove a series from filtering."""
        if series_id in self.filters:
            del self.filters[series_id]
            logger.debug(f"Removed series: {series_id}")
