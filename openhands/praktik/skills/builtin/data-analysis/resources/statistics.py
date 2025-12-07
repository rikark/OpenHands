"""
Statistical Analysis Utilities

Provides functions for common statistical analyses.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import pandas as pd
import numpy as np


@dataclass
class SummaryStats:
    """Summary statistics for a numeric column."""

    count: int
    mean: float
    std: float
    min: float
    q25: float
    median: float
    q75: float
    max: float
    skewness: float
    kurtosis: float
    missing: int

    def to_dict(self) -> dict[str, float]:
        return {
            'count': self.count,
            'mean': self.mean,
            'std': self.std,
            'min': self.min,
            '25%': self.q25,
            '50%': self.median,
            '75%': self.q75,
            'max': self.max,
            'skewness': self.skewness,
            'kurtosis': self.kurtosis,
            'missing': self.missing,
        }


def summary_statistics(series: pd.Series) -> SummaryStats:
    """Calculate comprehensive summary statistics."""
    return SummaryStats(
        count=series.count(),
        mean=series.mean(),
        std=series.std(),
        min=series.min(),
        q25=series.quantile(0.25),
        median=series.median(),
        q75=series.quantile(0.75),
        max=series.max(),
        skewness=series.skew(),
        kurtosis=series.kurtosis(),
        missing=series.isnull().sum(),
    )


def correlation_analysis(
    df: pd.DataFrame,
    method: str = 'pearson',
    min_correlation: float = 0.0
) -> pd.DataFrame:
    """
    Analyze correlations between numeric columns.

    Returns a DataFrame with column pairs and their correlation.
    """
    numeric_df = df.select_dtypes(include=[np.number])
    corr_matrix = numeric_df.corr(method=method)

    # Convert to long format
    correlations = []
    columns = corr_matrix.columns.tolist()

    for i, col1 in enumerate(columns):
        for col2 in columns[i+1:]:
            corr = corr_matrix.loc[col1, col2]
            if abs(corr) >= min_correlation:
                correlations.append({
                    'column1': col1,
                    'column2': col2,
                    'correlation': corr,
                    'abs_correlation': abs(corr),
                })

    return pd.DataFrame(correlations).sort_values(
        'abs_correlation', ascending=False
    )


def group_comparison(
    df: pd.DataFrame,
    group_column: str,
    value_column: str
) -> pd.DataFrame:
    """
    Compare statistics across groups.
    """
    return df.groupby(group_column)[value_column].agg([
        'count', 'mean', 'std', 'min', 'median', 'max'
    ]).round(2)


def detect_outliers_zscore(
    series: pd.Series,
    threshold: float = 3.0
) -> pd.Series:
    """
    Detect outliers using z-score method.

    Returns boolean Series where True indicates outlier.
    """
    z_scores = np.abs((series - series.mean()) / series.std())
    return z_scores > threshold


def calculate_percentiles(
    series: pd.Series,
    percentiles: list[int] | None = None
) -> dict[str, float]:
    """Calculate custom percentiles."""
    if percentiles is None:
        percentiles = [1, 5, 10, 25, 50, 75, 90, 95, 99]

    return {
        f'p{p}': series.quantile(p / 100)
        for p in percentiles
    }


def moving_statistics(
    df: pd.DataFrame,
    column: str,
    window: int,
    statistics: list[str] | None = None
) -> pd.DataFrame:
    """
    Calculate moving statistics.
    """
    if statistics is None:
        statistics = ['mean', 'std', 'min', 'max']

    result = df.copy()
    rolling = df[column].rolling(window=window)

    for stat in statistics:
        if hasattr(rolling, stat):
            result[f'{column}_ma{window}_{stat}'] = getattr(rolling, stat)()

    return result


def frequency_table(
    df: pd.DataFrame,
    column: str,
    normalize: bool = False,
    cumulative: bool = False
) -> pd.DataFrame:
    """
    Create a frequency table for a column.
    """
    counts = df[column].value_counts()

    result = pd.DataFrame({
        'value': counts.index,
        'frequency': counts.values,
    })

    if normalize:
        result['percentage'] = (result['frequency'] / result['frequency'].sum() * 100).round(2)

    if cumulative:
        result['cumulative_freq'] = result['frequency'].cumsum()
        if normalize:
            result['cumulative_pct'] = result['percentage'].cumsum()

    return result


def cross_tabulation(
    df: pd.DataFrame,
    row_column: str,
    col_column: str,
    normalize: str | None = None,
    margins: bool = False
) -> pd.DataFrame:
    """
    Create a cross-tabulation (contingency table).

    normalize: None, 'all', 'index', 'columns'
    """
    return pd.crosstab(
        df[row_column],
        df[col_column],
        normalize=normalize,
        margins=margins
    )


def data_quality_report(df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate a data quality report for all columns.
    """
    report = []

    for col in df.columns:
        col_data = {
            'column': col,
            'dtype': str(df[col].dtype),
            'count': len(df),
            'non_null': df[col].count(),
            'null_count': df[col].isnull().sum(),
            'null_pct': (df[col].isnull().sum() / len(df) * 100).round(2),
            'unique': df[col].nunique(),
            'unique_pct': (df[col].nunique() / len(df) * 100).round(2),
        }

        # Add stats for numeric columns
        if pd.api.types.is_numeric_dtype(df[col]):
            col_data.update({
                'mean': df[col].mean(),
                'std': df[col].std(),
                'min': df[col].min(),
                'max': df[col].max(),
            })

        # Add top value for all columns
        if df[col].count() > 0:
            top_value = df[col].value_counts().index[0]
            top_count = df[col].value_counts().iloc[0]
            col_data['top_value'] = top_value
            col_data['top_count'] = top_count

        report.append(col_data)

    return pd.DataFrame(report)


def trend_analysis(
    df: pd.DataFrame,
    date_column: str,
    value_column: str,
    freq: str = 'D'
) -> dict[str, Any]:
    """
    Analyze trends in time series data.

    Returns trend statistics including:
    - Overall trend direction
    - Average change
    - Min/max periods
    """
    df = df.copy()
    df[date_column] = pd.to_datetime(df[date_column])
    df = df.set_index(date_column).sort_index()

    # Resample if needed
    resampled = df[value_column].resample(freq).mean()

    # Calculate changes
    changes = resampled.diff()

    # Linear trend
    x = np.arange(len(resampled))
    y = resampled.values
    mask = ~np.isnan(y)
    if mask.sum() > 1:
        slope, intercept = np.polyfit(x[mask], y[mask], 1)
    else:
        slope, intercept = 0, 0

    return {
        'trend_direction': 'up' if slope > 0 else 'down' if slope < 0 else 'flat',
        'slope': slope,
        'average_change': changes.mean(),
        'max_increase': changes.max(),
        'max_decrease': changes.min(),
        'volatility': resampled.std(),
        'start_value': resampled.iloc[0] if len(resampled) > 0 else None,
        'end_value': resampled.iloc[-1] if len(resampled) > 0 else None,
        'total_change': (resampled.iloc[-1] - resampled.iloc[0]) if len(resampled) > 1 else 0,
        'total_change_pct': ((resampled.iloc[-1] / resampled.iloc[0] - 1) * 100) if len(resampled) > 1 and resampled.iloc[0] != 0 else 0,
    }
