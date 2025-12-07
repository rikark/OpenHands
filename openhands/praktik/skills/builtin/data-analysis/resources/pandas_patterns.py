"""
Common Pandas Data Manipulation Patterns

Ready-to-use patterns for common data manipulation tasks.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
from typing import Any, Callable


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean column names to be lowercase with underscores.

    Example: "First Name" -> "first_name"
    """
    df = df.copy()
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(r'[^\w\s]', '', regex=True)
        .str.replace(r'\s+', '_', regex=True)
    )
    return df


def detect_outliers_iqr(
    df: pd.DataFrame,
    column: str,
    factor: float = 1.5
) -> pd.Series:
    """
    Detect outliers using IQR method.

    Returns a boolean Series where True indicates an outlier.
    """
    Q1 = df[column].quantile(0.25)
    Q3 = df[column].quantile(0.75)
    IQR = Q3 - Q1
    lower_bound = Q1 - factor * IQR
    upper_bound = Q3 + factor * IQR
    return (df[column] < lower_bound) | (df[column] > upper_bound)


def remove_outliers_iqr(
    df: pd.DataFrame,
    column: str,
    factor: float = 1.5
) -> pd.DataFrame:
    """Remove outliers using IQR method."""
    outliers = detect_outliers_iqr(df, column, factor)
    return df[~outliers].copy()


def normalize_column(
    df: pd.DataFrame,
    column: str,
    method: str = 'minmax'
) -> pd.DataFrame:
    """
    Normalize a column.

    Methods:
    - 'minmax': Scale to [0, 1]
    - 'zscore': Standardize to mean=0, std=1
    """
    df = df.copy()
    if method == 'minmax':
        min_val = df[column].min()
        max_val = df[column].max()
        df[column] = (df[column] - min_val) / (max_val - min_val)
    elif method == 'zscore':
        mean = df[column].mean()
        std = df[column].std()
        df[column] = (df[column] - mean) / std
    return df


def bin_column(
    df: pd.DataFrame,
    column: str,
    bins: int | list[float],
    labels: list[str] | None = None,
    new_column: str | None = None
) -> pd.DataFrame:
    """
    Bin a continuous column into categories.
    """
    df = df.copy()
    new_col = new_column or f'{column}_binned'
    df[new_col] = pd.cut(df[column], bins=bins, labels=labels)
    return df


def create_time_features(
    df: pd.DataFrame,
    date_column: str,
    features: list[str] | None = None
) -> pd.DataFrame:
    """
    Create time-based features from a datetime column.

    Features: year, month, day, dayofweek, hour, minute, quarter, is_weekend
    """
    df = df.copy()
    if features is None:
        features = ['year', 'month', 'day', 'dayofweek', 'quarter', 'is_weekend']

    # Ensure datetime type
    if not pd.api.types.is_datetime64_any_dtype(df[date_column]):
        df[date_column] = pd.to_datetime(df[date_column])

    dt = df[date_column].dt
    prefix = date_column

    feature_map = {
        'year': dt.year,
        'month': dt.month,
        'day': dt.day,
        'dayofweek': dt.dayofweek,
        'hour': dt.hour,
        'minute': dt.minute,
        'quarter': dt.quarter,
        'is_weekend': dt.dayofweek >= 5,
        'week': dt.isocalendar().week,
    }

    for feature in features:
        if feature in feature_map:
            df[f'{prefix}_{feature}'] = feature_map[feature]

    return df


def one_hot_encode(
    df: pd.DataFrame,
    columns: list[str],
    drop_first: bool = False,
    prefix: str | None = None
) -> pd.DataFrame:
    """One-hot encode categorical columns."""
    return pd.get_dummies(
        df,
        columns=columns,
        drop_first=drop_first,
        prefix=prefix
    )


def aggregate_by_group(
    df: pd.DataFrame,
    group_by: str | list[str],
    agg_dict: dict[str, str | list[str] | Callable]
) -> pd.DataFrame:
    """
    Aggregate data by groups with custom aggregations.

    Example:
        aggregate_by_group(df, 'category', {
            'value': ['mean', 'sum', 'count'],
            'price': 'median'
        })
    """
    return df.groupby(group_by).agg(agg_dict).reset_index()


def rolling_statistics(
    df: pd.DataFrame,
    column: str,
    window: int,
    statistics: list[str] | None = None
) -> pd.DataFrame:
    """
    Calculate rolling statistics.

    Statistics: mean, std, min, max, sum, median
    """
    df = df.copy()
    if statistics is None:
        statistics = ['mean', 'std']

    rolling = df[column].rolling(window=window)

    stat_funcs = {
        'mean': rolling.mean,
        'std': rolling.std,
        'min': rolling.min,
        'max': rolling.max,
        'sum': rolling.sum,
        'median': rolling.median,
    }

    for stat in statistics:
        if stat in stat_funcs:
            df[f'{column}_rolling_{stat}_{window}'] = stat_funcs[stat]()

    return df


def lag_features(
    df: pd.DataFrame,
    column: str,
    lags: list[int]
) -> pd.DataFrame:
    """Create lagged features for time series data."""
    df = df.copy()
    for lag in lags:
        df[f'{column}_lag_{lag}'] = df[column].shift(lag)
    return df


def percent_change(
    df: pd.DataFrame,
    column: str,
    periods: int = 1,
    new_column: str | None = None
) -> pd.DataFrame:
    """Calculate percent change."""
    df = df.copy()
    new_col = new_column or f'{column}_pct_change'
    df[new_col] = df[column].pct_change(periods=periods)
    return df


def find_duplicates(
    df: pd.DataFrame,
    subset: list[str] | None = None,
    keep: str = 'first'
) -> pd.DataFrame:
    """Find duplicate rows."""
    return df[df.duplicated(subset=subset, keep=keep)]


def sample_stratified(
    df: pd.DataFrame,
    column: str,
    n_per_group: int | None = None,
    frac: float | None = None
) -> pd.DataFrame:
    """Stratified sampling by a categorical column."""
    if n_per_group is not None:
        return df.groupby(column).apply(
            lambda x: x.sample(min(len(x), n_per_group))
        ).reset_index(drop=True)
    elif frac is not None:
        return df.groupby(column).apply(
            lambda x: x.sample(frac=frac)
        ).reset_index(drop=True)
    else:
        raise ValueError("Must specify n_per_group or frac")
