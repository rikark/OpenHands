"""
Data Visualization Helpers

Ready-to-use visualization functions for common chart types.
"""

from __future__ import annotations

from typing import Any
import pandas as pd
import numpy as np


def setup_plotting():
    """Set up matplotlib with good defaults."""
    import matplotlib.pyplot as plt
    import seaborn as sns

    plt.style.use('seaborn-v0_8-whitegrid')
    plt.rcParams['figure.figsize'] = (10, 6)
    plt.rcParams['figure.dpi'] = 100
    plt.rcParams['savefig.dpi'] = 150
    plt.rcParams['savefig.bbox'] = 'tight'
    plt.rcParams['font.size'] = 12


def save_figure(fig, path: str, close: bool = True):
    """Save figure with good defaults."""
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    if close:
        import matplotlib.pyplot as plt
        plt.close(fig)


def plot_distribution(
    df: pd.DataFrame,
    column: str,
    title: str | None = None,
    output_path: str | None = None,
    bins: int = 30,
    kde: bool = True
) -> Any:
    """
    Plot distribution of a numeric column.
    """
    import matplotlib.pyplot as plt
    import seaborn as sns

    fig, ax = plt.subplots(figsize=(10, 6))
    sns.histplot(data=df, x=column, bins=bins, kde=kde, ax=ax)

    ax.set_title(title or f'Distribution of {column}')
    ax.set_xlabel(column)
    ax.set_ylabel('Count')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_bar_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str | None = None,
    output_path: str | None = None,
    horizontal: bool = False,
    sort_values: bool = True
) -> Any:
    """
    Plot a bar chart.
    """
    import matplotlib.pyplot as plt
    import seaborn as sns

    fig, ax = plt.subplots(figsize=(10, 6))

    plot_df = df.copy()
    if sort_values:
        plot_df = plot_df.sort_values(y, ascending=not horizontal)

    if horizontal:
        sns.barplot(data=plot_df, y=x, x=y, ax=ax)
    else:
        sns.barplot(data=plot_df, x=x, y=y, ax=ax)
        plt.xticks(rotation=45, ha='right')

    ax.set_title(title or f'{y} by {x}')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_time_series(
    df: pd.DataFrame,
    date_column: str,
    value_column: str,
    title: str | None = None,
    output_path: str | None = None,
    figsize: tuple[int, int] = (12, 6)
) -> Any:
    """
    Plot a time series.
    """
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=figsize)

    ax.plot(df[date_column], df[value_column])
    ax.set_title(title or f'{value_column} over time')
    ax.set_xlabel('Date')
    ax.set_ylabel(value_column)

    # Rotate x labels for readability
    plt.xticks(rotation=45, ha='right')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_correlation_heatmap(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    title: str | None = None,
    output_path: str | None = None,
    figsize: tuple[int, int] = (10, 8),
    annot: bool = True
) -> Any:
    """
    Plot correlation heatmap.
    """
    import matplotlib.pyplot as plt
    import seaborn as sns

    if columns:
        corr = df[columns].corr()
    else:
        corr = df.select_dtypes(include=[np.number]).corr()

    fig, ax = plt.subplots(figsize=figsize)
    sns.heatmap(
        corr,
        annot=annot,
        cmap='coolwarm',
        center=0,
        vmin=-1,
        vmax=1,
        ax=ax
    )

    ax.set_title(title or 'Correlation Heatmap')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_scatter(
    df: pd.DataFrame,
    x: str,
    y: str,
    hue: str | None = None,
    title: str | None = None,
    output_path: str | None = None,
    add_trendline: bool = False
) -> Any:
    """
    Plot scatter plot with optional hue and trendline.
    """
    import matplotlib.pyplot as plt
    import seaborn as sns

    fig, ax = plt.subplots(figsize=(10, 6))

    sns.scatterplot(data=df, x=x, y=y, hue=hue, ax=ax)

    if add_trendline:
        z = np.polyfit(df[x], df[y], 1)
        p = np.poly1d(z)
        ax.plot(df[x].sort_values(), p(df[x].sort_values()), "r--", alpha=0.8)

    ax.set_title(title or f'{y} vs {x}')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_box_plot(
    df: pd.DataFrame,
    x: str | None = None,
    y: str | None = None,
    title: str | None = None,
    output_path: str | None = None
) -> Any:
    """
    Plot box plot.
    """
    import matplotlib.pyplot as plt
    import seaborn as sns

    fig, ax = plt.subplots(figsize=(10, 6))

    sns.boxplot(data=df, x=x, y=y, ax=ax)

    if x:
        plt.xticks(rotation=45, ha='right')

    ax.set_title(title or 'Box Plot')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_pie_chart(
    df: pd.DataFrame,
    column: str,
    title: str | None = None,
    output_path: str | None = None,
    top_n: int | None = 10
) -> Any:
    """
    Plot pie chart from value counts.
    """
    import matplotlib.pyplot as plt

    counts = df[column].value_counts()
    if top_n and len(counts) > top_n:
        other = counts[top_n:].sum()
        counts = counts[:top_n]
        counts['Other'] = other

    fig, ax = plt.subplots(figsize=(10, 8))

    ax.pie(counts.values, labels=counts.index, autopct='%1.1f%%')
    ax.set_title(title or f'Distribution of {column}')

    if output_path:
        save_figure(fig, output_path)

    return fig


def plot_multi_series(
    df: pd.DataFrame,
    date_column: str,
    value_columns: list[str],
    title: str | None = None,
    output_path: str | None = None,
    figsize: tuple[int, int] = (12, 6)
) -> Any:
    """
    Plot multiple time series on the same chart.
    """
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=figsize)

    for col in value_columns:
        ax.plot(df[date_column], df[col], label=col)

    ax.set_title(title or 'Time Series Comparison')
    ax.set_xlabel('Date')
    ax.legend()
    plt.xticks(rotation=45, ha='right')

    if output_path:
        save_figure(fig, output_path)

    return fig


def create_dashboard(
    df: pd.DataFrame,
    output_path: str,
    title: str = 'Data Dashboard'
) -> None:
    """
    Create a simple dashboard with multiple plots.
    """
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(16, 12))

    # Get numeric and categorical columns
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

    # Plot 1: Distribution of first numeric column
    if numeric_cols:
        ax1 = fig.add_subplot(2, 2, 1)
        df[numeric_cols[0]].hist(bins=30, ax=ax1)
        ax1.set_title(f'Distribution: {numeric_cols[0]}')

    # Plot 2: Bar chart of first categorical column
    if categorical_cols:
        ax2 = fig.add_subplot(2, 2, 2)
        df[categorical_cols[0]].value_counts().head(10).plot(kind='bar', ax=ax2)
        ax2.set_title(f'Top 10: {categorical_cols[0]}')
        plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right')

    # Plot 3: Correlation heatmap
    if len(numeric_cols) > 1:
        import seaborn as sns
        ax3 = fig.add_subplot(2, 2, 3)
        sns.heatmap(df[numeric_cols[:5]].corr(), annot=True, ax=ax3, cmap='coolwarm')
        ax3.set_title('Correlation Matrix')

    # Plot 4: Box plots of numeric columns
    if numeric_cols:
        ax4 = fig.add_subplot(2, 2, 4)
        df[numeric_cols[:4]].boxplot(ax=ax4)
        ax4.set_title('Box Plots')

    fig.suptitle(title, fontsize=14)
    plt.tight_layout()
    save_figure(fig, output_path)
