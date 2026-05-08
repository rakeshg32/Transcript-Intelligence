

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 6)
plt.rcParams['font.size'] = 10


def create_all_visualizations(df: pd.DataFrame, churn_df: pd.DataFrame, priorities: list):
   
    output_dir = Path('outputs/visualizations')
    output_dir.mkdir(exist_ok=True, parents=True)

    # 1. Sentiment by call type
    fig, ax = plt.subplots(figsize=(10, 6))
    call_type_sentiment = df.groupby('call_type')['sentiment_score'].mean().sort_values(ascending=False)
    bars = ax.barh(call_type_sentiment.index, call_type_sentiment.values, color='steelblue')

    # Add value labels
    for i, bar in enumerate(bars):
        width = bar.get_width()
        ax.text(width, bar.get_y() + bar.get_height()/2,
               f'{width:.2f}',
               ha='left', va='center', fontweight='bold')

    ax.set_xlabel('Average Sentiment Score (1-5)')
    ax.set_title('Average Sentiment Score by Call Type', fontsize=14, fontweight='bold')
    ax.set_xlim(0, 5)
    plt.tight_layout()
    plt.savefig(output_dir / 'sentiment_by_call_type.png', dpi=300, bbox_inches='tight')
    plt.close()

    # 2. Sentiment distribution
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    for idx, call_type in enumerate(['internal', 'external', 'support']):
        subset = df[df['call_type'] == call_type]
        if len(subset) > 0:
            axes[idx].hist(subset['sentiment_score'], bins=15, color='steelblue', alpha=0.7, edgecolor='black')
            axes[idx].axvline(subset['sentiment_score'].mean(), color='red', linestyle='--',
                            linewidth=2, label=f'Mean: {subset["sentiment_score"].mean():.2f}')
            axes[idx].set_title(f'{call_type.title()} Calls (n={len(subset)})', fontweight='bold')
            axes[idx].set_xlabel('Sentiment Score')
            axes[idx].set_ylabel('Frequency')
            axes[idx].legend()

    plt.tight_layout()
    plt.savefig(output_dir / 'sentiment_distribution.png', dpi=300, bbox_inches='tight')
    plt.close()

    # 3. Temporal trend
    df_sorted = df.sort_values('start_time')
    df_sorted['rolling_sentiment'] = df_sorted['sentiment_score'].rolling(window=10, min_periods=1).mean()

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.scatter(df_sorted['start_time'], df_sorted['sentiment_score'], alpha=0.3, s=30, label='Individual calls')
    ax.plot(df_sorted['start_time'], df_sorted['rolling_sentiment'], color='red', linewidth=2,
           label='10-call moving average')
    ax.axhline(df_sorted['sentiment_score'].mean(), color='green', linestyle='--',
              label=f'Overall average: {df_sorted["sentiment_score"].mean():.2f}')

    ax.set_xlabel('Date')
    ax.set_ylabel('Sentiment Score')
    ax.set_title('Sentiment Trend Over Time', fontsize=14, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(output_dir / 'sentiment_trend.png', dpi=300, bbox_inches='tight')
    plt.close()

    # 4. Churn risk heatmap
    if len(churn_df) > 0:
        # Top 15 accounts
        top_risk = churn_df.head(15).copy()

        fig, ax = plt.subplots(figsize=(10, 8))

        # Create color map based on risk level
        colors = {'CRITICAL': '#d32f2f', 'HIGH': '#f57c00', 'MEDIUM': '#fbc02d', 'LOW': '#689f38'}
        risk_colors = [colors[level] for level in top_risk['risk_level']]

        y_pos = np.arange(len(top_risk))
        bars = ax.barh(y_pos, top_risk['risk_score'], color=risk_colors)

        # Add labels
        for i, bar in enumerate(bars):
            width = bar.get_width()
            ax.text(width + 2, bar.get_y() + bar.get_height()/2,
                   f"{int(width)} ({top_risk.iloc[i]['risk_level']})",
                   ha='left', va='center', fontsize=9, fontweight='bold')

        ax.set_yticks(y_pos)
        ax.set_yticklabels(top_risk['account'], fontsize=9)
        ax.set_xlabel('Churn Risk Score (0-100)')
        ax.set_title('Top 15 Accounts by Churn Risk', fontsize=14, fontweight='bold')
        ax.set_xlim(0, 110)

        # Add legend
        from matplotlib.patches import Patch
        legend_elements = [Patch(facecolor=colors[level], label=level)
                          for level in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']]
        ax.legend(handles=legend_elements, loc='lower right')

        plt.tight_layout()
        plt.savefig(output_dir / 'churn_risk_top_accounts.png', dpi=300, bbox_inches='tight')
        plt.close()

    # 5. Product priorities
    if priorities:
        top_priorities = priorities[:8]

        fig, ax = plt.subplots(figsize=(12, 6))

        y_pos = np.arange(len(top_priorities))
        scores = [p['priority_score'] for p in top_priorities]
        areas = [p['product_area'].upper() for p in top_priorities]

        bars = ax.barh(y_pos, scores, color='steelblue')

        # Add annotations
        for i, bar in enumerate(bars):
            width = bar.get_width()
            p = top_priorities[i]
            label = f"{int(width)} pts | {p['total_mentions']} mentions ({p['competitive_mentions']} competitive)"
            ax.text(width + 5, bar.get_y() + bar.get_height()/2,
                   label, ha='left', va='center', fontsize=9)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(areas, fontsize=10, fontweight='bold')
        ax.set_xlabel('Priority Score')
        ax.set_title('Top Product Priorities (Based on Customer Voice)', fontsize=14, fontweight='bold')

        plt.tight_layout()
        plt.savefig(output_dir / 'product_priorities.png', dpi=300, bbox_inches='tight')
        plt.close()

    # 6. Category breakdown
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Call type distribution
    call_dist = df['call_type'].value_counts()
    axes[0].pie(call_dist.values, labels=call_dist.index, autopct='%1.1f%%',
               colors=sns.color_palette('pastel'), startangle=90)
    axes[0].set_title('Distribution by Call Type', fontsize=12, fontweight='bold')

    # Category distribution
    cat_dist = df['top_rule_category'].value_counts().head(6)
    axes[1].pie(cat_dist.values, labels=cat_dist.index, autopct='%1.1f%%',
               colors=sns.color_palette('muted'), startangle=90)
    axes[1].set_title('Top Categories (Rule-Based)', fontsize=12, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_dir / 'category_breakdown.png', dpi=300, bbox_inches='tight')
    plt.close()

    # 7. Competitive pressure analysis
    fig, ax = plt.subplots(figsize=(10, 6))

    comp_yes = df[df['has_competitor_mention']]
    comp_no = df[~df['has_competitor_mention']]

    data = [
        [comp_yes['sentiment_score'].mean(), comp_no['sentiment_score'].mean()],
        [comp_yes['negative_ratio'].mean() * 100, comp_no['negative_ratio'].mean() * 100],
        [comp_yes['action_items_count'].mean(), comp_no['action_items_count'].mean()]
    ]

    x = np.arange(3)
    width = 0.35

    bars1 = ax.bar(x - width/2, [d[0] for d in data], width, label='Competitor Mentioned', color='#d32f2f')
    bars2 = ax.bar(x + width/2, [d[1] for d in data], width, label='No Competitor', color='#43a047')

    ax.set_ylabel('Value')
    ax.set_title('Impact of Competitor Mentions on Call Metrics', fontsize=14, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(['Avg Sentiment\n(1-5 scale)', 'Negative Ratio\n(% of statements)', 'Avg Action Items\n(count)'])
    ax.legend()

    # Add value labels on bars
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{height:.1f}',
                   ha='center', va='bottom', fontsize=9, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_dir / 'competitive_impact.png', dpi=300, bbox_inches='tight')
    plt.close()

    print(f" Created 7 visualizations in {output_dir}")


if __name__ == "__main__":
    import json

    # Load data
    df = pd.read_csv('outputs/enriched_transcripts.csv')
    churn_df = pd.read_csv('outputs/churn_risk_analysis.csv')
    with open('outputs/product_priorities.json', 'r') as f:
        priorities = json.load(f)

    # Create visualizations
    create_all_visualizations(df, churn_df, priorities)
