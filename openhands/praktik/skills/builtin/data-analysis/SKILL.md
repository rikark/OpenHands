# Data Analysis Skill

## Overview

This skill provides guidance for data analysis using Python, pandas, and visualization libraries.

## Setup

```python
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Configure display
pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)
plt.style.use('seaborn-v0_8-whitegrid')
```

## Data Loading

### From Various Sources

```python
# CSV
df = pd.read_csv('data.csv')

# JSON
df = pd.read_json('data.json')

# Excel
df = pd.read_excel('data.xlsx', sheet_name='Sheet1')

# From URL
df = pd.read_csv('https://example.com/data.csv')

# From dictionary
df = pd.DataFrame({
    'col1': [1, 2, 3],
    'col2': ['a', 'b', 'c']
})
```

### Initial Exploration

```python
def explore_data(df):
    """Quick exploration of a dataframe."""
    print(f"Shape: {df.shape}")
    print(f"\nColumns: {df.columns.tolist()}")
    print(f"\nData types:\n{df.dtypes}")
    print(f"\nMissing values:\n{df.isnull().sum()}")
    print(f"\nBasic statistics:\n{df.describe()}")
    print(f"\nFirst few rows:\n{df.head()}")
```

## Data Cleaning

### Handling Missing Values

```python
# Drop rows with any missing values
df_clean = df.dropna()

# Drop rows missing specific columns
df_clean = df.dropna(subset=['col1', 'col2'])

# Fill with value
df['col'] = df['col'].fillna(0)

# Fill with mean/median
df['col'] = df['col'].fillna(df['col'].mean())

# Forward/backward fill
df['col'] = df['col'].fillna(method='ffill')
```

### Type Conversion

```python
# Convert to numeric
df['col'] = pd.to_numeric(df['col'], errors='coerce')

# Convert to datetime
df['date'] = pd.to_datetime(df['date'])

# Convert to category
df['category'] = df['category'].astype('category')
```

### String Cleaning

```python
# Strip whitespace
df['text'] = df['text'].str.strip()

# Lowercase
df['text'] = df['text'].str.lower()

# Remove special characters
df['text'] = df['text'].str.replace(r'[^\w\s]', '', regex=True)

# Extract with regex
df['number'] = df['text'].str.extract(r'(\d+)')
```

## Data Transformation

### Filtering

```python
# Basic filter
filtered = df[df['col'] > 10]

# Multiple conditions
filtered = df[(df['col1'] > 10) & (df['col2'] == 'A')]

# isin filter
filtered = df[df['category'].isin(['A', 'B', 'C'])]

# String contains
filtered = df[df['text'].str.contains('pattern', case=False)]
```

### Grouping and Aggregation

```python
# Basic groupby
grouped = df.groupby('category')['value'].mean()

# Multiple aggregations
agg = df.groupby('category').agg({
    'value': ['mean', 'sum', 'count'],
    'other': 'first'
})

# Custom aggregation
agg = df.groupby('category').agg(
    total=('value', 'sum'),
    average=('value', 'mean'),
    records=('value', 'count')
)
```

### Pivoting

```python
# Pivot table
pivot = df.pivot_table(
    values='value',
    index='row_category',
    columns='col_category',
    aggfunc='mean'
)

# Melt (unpivot)
melted = df.melt(
    id_vars=['id', 'name'],
    value_vars=['jan', 'feb', 'mar'],
    var_name='month',
    value_name='value'
)
```

### Merging and Joining

```python
# Inner join
merged = pd.merge(df1, df2, on='key')

# Left join
merged = pd.merge(df1, df2, on='key', how='left')

# Multiple keys
merged = pd.merge(df1, df2, on=['key1', 'key2'])

# Concatenate
combined = pd.concat([df1, df2], ignore_index=True)
```

## Statistical Analysis

### Descriptive Statistics

```python
# Central tendency
mean = df['col'].mean()
median = df['col'].median()
mode = df['col'].mode()[0]

# Dispersion
std = df['col'].std()
variance = df['col'].var()
range_val = df['col'].max() - df['col'].min()

# Percentiles
percentiles = df['col'].quantile([0.25, 0.5, 0.75])
```

### Correlation

```python
# Correlation matrix
corr_matrix = df.corr()

# Specific correlation
correlation = df['col1'].corr(df['col2'])
```

### Distribution Analysis

```python
# Skewness and kurtosis
skew = df['col'].skew()
kurt = df['col'].kurtosis()

# Value counts
counts = df['category'].value_counts()
proportions = df['category'].value_counts(normalize=True)
```

## Visualization

### Basic Plots

```python
# Line plot
df.plot(x='date', y='value', kind='line')
plt.title('Value Over Time')
plt.savefig('line_plot.png', dpi=150, bbox_inches='tight')
plt.close()

# Bar plot
df.groupby('category')['value'].mean().plot(kind='bar')
plt.title('Average Value by Category')
plt.savefig('bar_plot.png', dpi=150, bbox_inches='tight')
plt.close()

# Histogram
df['value'].plot(kind='hist', bins=30)
plt.title('Distribution of Values')
plt.savefig('histogram.png', dpi=150, bbox_inches='tight')
plt.close()

# Scatter plot
df.plot(x='col1', y='col2', kind='scatter')
plt.title('Col1 vs Col2')
plt.savefig('scatter.png', dpi=150, bbox_inches='tight')
plt.close()
```

### Seaborn Plots

```python
# Distribution plot
fig, ax = plt.subplots(figsize=(10, 6))
sns.histplot(data=df, x='value', hue='category', ax=ax)
plt.savefig('dist_plot.png', dpi=150, bbox_inches='tight')
plt.close()

# Box plot
fig, ax = plt.subplots(figsize=(10, 6))
sns.boxplot(data=df, x='category', y='value', ax=ax)
plt.savefig('box_plot.png', dpi=150, bbox_inches='tight')
plt.close()

# Heatmap
fig, ax = plt.subplots(figsize=(10, 8))
sns.heatmap(df.corr(), annot=True, cmap='coolwarm', ax=ax)
plt.savefig('heatmap.png', dpi=150, bbox_inches='tight')
plt.close()
```

## Output Formats

### Saving Data

```python
# CSV
df.to_csv('output.csv', index=False)

# Excel
df.to_excel('output.xlsx', index=False, sheet_name='Results')

# JSON
df.to_json('output.json', orient='records', indent=2)

# Parquet (efficient for large data)
df.to_parquet('output.parquet')
```

### Summary Reports

```python
def generate_summary(df, output_path='summary.md'):
    """Generate a markdown summary report."""
    lines = [
        "# Data Analysis Summary",
        "",
        f"## Overview",
        f"- Rows: {len(df):,}",
        f"- Columns: {len(df.columns)}",
        "",
        "## Columns",
        "",
    ]

    for col in df.columns:
        dtype = df[col].dtype
        missing = df[col].isnull().sum()
        lines.append(f"- **{col}** ({dtype}): {missing} missing")

    lines.extend([
        "",
        "## Statistics",
        "",
        df.describe().to_markdown(),
    ])

    with open(output_path, 'w') as f:
        f.write('\n'.join(lines))
```

## Best Practices

1. **Always explore first**: Use `df.info()`, `df.describe()`, `df.head()` before analysis
2. **Handle missing data explicitly**: Don't ignore NaN values
3. **Use appropriate dtypes**: Convert columns to proper types for efficiency
4. **Chain operations**: Use method chaining for readable transformations
5. **Save intermediate results**: Write checkpoints for long analyses
6. **Document assumptions**: Note any data quality issues or assumptions

## Resources

Use `skill_resource` to load:
- `pandas_patterns`: Common pandas manipulation patterns
- `statistics`: Statistical analysis utilities
- `visualization`: Data visualization helpers
