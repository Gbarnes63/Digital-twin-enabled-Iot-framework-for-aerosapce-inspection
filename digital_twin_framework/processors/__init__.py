"""
Data Processing and Filtering Module
"""

from .filtering.ema_filter import EMAFilter, MultiSeriesEMAFilter, FilterConfig

__all__ = ["EMAFilter", "MultiSeriesEMAFilter", "FilterConfig"]
