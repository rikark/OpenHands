# Report Generation Skill

## Overview

This skill provides patterns for generating professional reports in various formats.

## Markdown Reports

```python
def generate_markdown_report(title, sections, output_path):
    """Generate a markdown report."""
    lines = [
        f"# {title}",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for section in sections:
        lines.extend([
            f"## {section['title']}",
            "",
            section['content'],
            "",
        ])

    with open(output_path, 'w') as f:
        f.write('\n'.join(lines))
```

## Structured Reports

### Executive Summary Template

```markdown
# Executive Summary

## Key Findings
- Finding 1
- Finding 2
- Finding 3

## Metrics
| Metric | Value | Change |
|--------|-------|--------|
| Total  | 1,000 | +10%   |

## Recommendations
1. Recommendation 1
2. Recommendation 2
```

### Data Report Template

```python
def create_data_report(df, title, output_path):
    """Create a data analysis report."""
    report = f"""# {title}

## Overview
- Records: {len(df):,}
- Columns: {len(df.columns)}
- Date Range: {df['date'].min()} to {df['date'].max()}

## Summary Statistics
{df.describe().to_markdown()}

## Data Quality
- Missing Values: {df.isnull().sum().sum():,}
- Duplicate Rows: {df.duplicated().sum():,}

## Key Insights
[Add insights based on analysis]
"""

    with open(output_path, 'w') as f:
        f.write(report)
```

## Tables

### Markdown Tables

```python
def dict_to_markdown_table(data, headers=None):
    """Convert list of dicts to markdown table."""
    if not data:
        return ""

    if headers is None:
        headers = list(data[0].keys())

    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]

    for row in data:
        values = [str(row.get(h, "")) for h in headers]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)
```

## CSV Export

```python
import csv

def export_to_csv(data, output_path, headers=None):
    """Export data to CSV."""
    if not data:
        return

    if headers is None:
        headers = list(data[0].keys())

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(data)
```

## JSON Export

```python
import json

def export_to_json(data, output_path, indent=2):
    """Export data to JSON."""
    with open(output_path, 'w') as f:
        json.dump(data, f, indent=indent, default=str)
```

## Charts in Reports

```python
def add_chart_to_report(df, column, output_dir):
    """Create chart and return markdown image reference."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 6))
    df[column].plot(ax=ax)
    ax.set_title(f'{column} Over Time')

    chart_path = f'{output_dir}/chart_{column}.png'
    fig.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    return f'![{column} Chart]({chart_path})'
```

## Report Structure Best Practices

1. **Start with summary**: Key findings first
2. **Use clear headings**: Logical hierarchy
3. **Include data sources**: Attribution and methodology
4. **Add visualizations**: Charts support narrative
5. **End with recommendations**: Actionable next steps

## Output Locations

Always save reports to `/workspace/output/`:
- `report.md` - Main markdown report
- `data.csv` - Raw data export
- `summary.json` - Structured summary
- `charts/` - Generated visualizations
