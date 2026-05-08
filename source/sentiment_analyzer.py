

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
from collections import defaultdict


class SentimentAnalyzer:


    def __init__(self, df: pd.DataFrame):
        
        self.df = df.copy()
        self._prepare_data()

    def _prepare_data(self):
        
        # Ensure start_time is datetime
        if not pd.api.types.is_datetime64_any_dtype(self.df['start_time']):
            self.df['start_time'] = pd.to_datetime(self.df['start_time'])

        # Create sentiment ratio features
        self.df['total_sentiments'] = (self.df['positive_count'] +
                                       self.df['negative_count'] +
                                       self.df['neutral_count'])

        self.df['positive_ratio'] = self.df['positive_count'] / self.df['total_sentiments']
        self.df['negative_ratio'] = self.df['negative_count'] / self.df['total_sentiments']

        # Create time-based features
        self.df['month'] = self.df['start_time'].dt.to_period('M')
        self.df['week'] = self.df['start_time'].dt.to_period('W')

    def analyze_by_call_type(self) -> pd.DataFrame:
        
        results = []

        for call_type in self.df['call_type'].unique():
            subset = self.df[self.df['call_type'] == call_type]

            results.append({
                'call_type': call_type,
                'count': len(subset),
                'avg_sentiment_score': subset['sentiment_score'].mean(),
                'avg_positive_ratio': subset['positive_ratio'].mean(),
                'avg_negative_ratio': subset['negative_ratio'].mean(),
                'pct_negative_overall': (subset['overall_sentiment'].str.contains('negative').sum() / len(subset) * 100),
                'pct_positive_overall': (subset['overall_sentiment'].str.contains('positive').sum() / len(subset) * 100),
                'avg_duration_minutes': subset['duration'].mean(),
                'avg_action_items': subset['action_items_count'].mean()
            })

        return pd.DataFrame(results).round(2)

    def analyze_temporal_trends(self) -> Dict:
        
        # Group by week
        weekly = self.df.groupby('week').agg({
            'sentiment_score': 'mean',
            'negative_ratio': 'mean',
            'positive_ratio': 'mean',
            'meeting_id': 'count'
        }).rename(columns={'meeting_id': 'call_count'})

        # Calculate trend (simple linear)
        x = np.arange(len(weekly))
        sentiment_trend = np.polyfit(x, weekly['sentiment_score'], 1)[0]
        negative_trend = np.polyfit(x, weekly['negative_ratio'], 1)[0]

        # Convert Period index to string for JSON serialization
        weekly.index = weekly.index.astype(str)

        trends = {
            'weekly_data': weekly.to_dict('index'),
            'sentiment_trend_direction': 'improving' if sentiment_trend > 0 else 'declining',
            'sentiment_trend_slope': float(sentiment_trend),
            'negative_sentiment_trend': 'increasing' if negative_trend > 0 else 'decreasing',
            'negative_trend_slope': float(negative_trend),
            'observations': []
        }

        # Add observations
        if negative_trend > 0.01:
            trends['observations'].append(
                " Negative sentiment has been increasing over time - warrants investigation"
            )
        if sentiment_trend < -0.1:
            trends['observations'].append(
                " Overall sentiment trend is declining significantly"
            )

        # Check for recent spikes
        recent_weeks = weekly.tail(4)
        if recent_weeks['negative_ratio'].max() > weekly['negative_ratio'].quantile(0.75):
            trends['observations'].append(
                " Recent spike in negative sentiment detected in last 4 weeks"
            )

        return trends

    def analyze_by_category(self) -> pd.DataFrame:
        
        results = []

        for category in self.df['top_rule_category'].unique():
            subset = self.df[self.df['top_rule_category'] == category]

            results.append({
                'category': category,
                'count': len(subset),
                'avg_sentiment_score': subset['sentiment_score'].mean(),
                'pct_negative': (subset['overall_sentiment'].str.contains('negative').sum() / len(subset) * 100),
                'avg_negative_ratio': subset['negative_ratio'].mean(),
                'avg_action_items': subset['action_items_count'].mean(),
                'has_competitor_mention_pct': (subset['has_competitor_mention'].sum() / len(subset) * 100)
            })

        df_results = pd.DataFrame(results).round(2)
        return df_results.sort_values('avg_negative_ratio', ascending=False)

    def identify_problem_patterns(self) -> List[Dict]:
        
        patterns = []

        # Pattern 1: High negative sentiment in renewal discussions
        renewal_calls = self.df[self.df['top_rule_category'] == 'renewal_risk']
        if len(renewal_calls) > 0:
            high_neg_renewals = renewal_calls[renewal_calls['negative_ratio'] > 0.3]
            if len(high_neg_renewals) > 0:
                patterns.append({
                    'pattern': 'High Negative Sentiment in Renewals',
                    'severity': 'HIGH',
                    'count': len(high_neg_renewals),
                    'percentage': round(len(high_neg_renewals) / len(renewal_calls) * 100, 1),
                    'insight': f"{len(high_neg_renewals)} renewal calls ({round(len(high_neg_renewals) / len(renewal_calls) * 100, 1)}%) show high negative sentiment. This indicates elevated churn risk.",
                    'example_ids': high_neg_renewals['meeting_id'].head(3).tolist()
                })

        # Pattern 2: Incident response calls with prolonged duration
        incident_calls = self.df[self.df['top_rule_category'] == 'incident_response']
        if len(incident_calls) > 0:
            long_incidents = incident_calls[incident_calls['duration'] > incident_calls['duration'].quantile(0.75)]
            patterns.append({
                'pattern': 'Prolonged Incident Response Calls',
                'severity': 'MEDIUM',
                'count': len(long_incidents),
                'avg_duration': round(long_incidents['duration'].mean(), 1),
                'insight': f"{len(long_incidents)} incident calls exceeded 75th percentile duration. May indicate complex issues or unclear ownership.",
                'example_ids': long_incidents['meeting_id'].head(3).tolist()
            })

        # Pattern 3: Competitor mentions correlate with negative sentiment
        competitor_calls = self.df[self.df['has_competitor_mention']]
        if len(competitor_calls) > 0:
            avg_sentiment_with_comp = competitor_calls['sentiment_score'].mean()
            avg_sentiment_without = self.df[~self.df['has_competitor_mention']]['sentiment_score'].mean()

            if avg_sentiment_with_comp < avg_sentiment_without - 0.3:
                patterns.append({
                    'pattern': 'Competitor Mentions Drive Negative Sentiment',
                    'severity': 'HIGH',
                    'count': len(competitor_calls),
                    'sentiment_diff': round(avg_sentiment_with_comp - avg_sentiment_without, 2),
                    'insight': f"Calls mentioning competitors have {round(avg_sentiment_without - avg_sentiment_with_comp, 2)} lower sentiment scores on average. Indicates competitive pressure.",
                    'example_ids': competitor_calls.nsmallest(3, 'sentiment_score')['meeting_id'].tolist()
                })

        # Pattern 4: External calls with high action item counts but low follow-through indication
        external_calls = self.df[self.df['call_type'] == 'external']
        if len(external_calls) > 0:
            high_action_external = external_calls[external_calls['action_items_count'] > 4]
            if len(high_action_external) > len(external_calls) * 0.2:
                patterns.append({
                    'pattern': 'External Calls with Heavy Action Items',
                    'severity': 'MEDIUM',
                    'count': len(high_action_external),
                    'avg_action_items': round(high_action_external['action_items_count'].mean(), 1),
                    'insight': f"{len(high_action_external)} external calls generated 4+ action items. May indicate customer dissatisfaction or unresolved issues.",
                    'example_ids': high_action_external.nlargest(3, 'action_items_count')['meeting_id'].tolist()
                })

        return patterns

    def generate_insights_text(self) -> str:
        
        insights = []

        # Overall sentiment
        avg_sentiment = self.df['sentiment_score'].mean()
        insights.append(f" **Overall Sentiment**: {avg_sentiment:.2f}/5.0")

        # By call type
        by_type = self.analyze_by_call_type()
        insights.append("\n🔍 **Sentiment by Call Type**:")
        for _, row in by_type.iterrows():
            insights.append(
                f"  • {row['call_type'].title()}: {row['avg_sentiment_score']:.2f}/5.0 "
                f"({row['pct_negative_overall']:.1f}% negative overall)"
            )

        # Trends
        trends = self.analyze_temporal_trends()
        insights.append(f"\n **Trends**: Sentiment is {trends['sentiment_trend_direction']}")
        if trends['observations']:
            for obs in trends['observations']:
                insights.append(f"  {obs}")

        # Problem patterns
        patterns = self.identify_problem_patterns()
        if patterns:
            insights.append("\n **Key Concerns**:")
            for p in patterns:
                insights.append(f"  • {p['pattern']} ({p['severity']}): {p['insight']}")

        return "\n".join(insights)


if __name__ == "__main__":
    # Load categorized data
    df = pd.read_csv('outputs/categorized_transcripts.csv')

    # Analyze
    analyzer = SentimentAnalyzer(df)

    # By call type
    print("=== Sentiment by Call Type ===")
    print(analyzer.analyze_by_call_type())

    # Trends
    print("\n=== Temporal Trends ===")
    trends = analyzer.analyze_temporal_trends()
    print(f"Direction: {trends['sentiment_trend_direction']}")
    print(f"Slope: {trends['sentiment_trend_slope']:.4f}")
    print("\nObservations:")
    for obs in trends['observations']:
        print(f"  {obs}")

    # By category
    print("\n=== Sentiment by Category ===")
    print(analyzer.analyze_by_category())

    # Problem patterns
    print("\n=== Problem Patterns ===")
    patterns = analyzer.identify_problem_patterns()
    for p in patterns:
        print(f"\n{p['pattern']} ({p['severity']})")
        print(f"  {p['insight']}")

    # Save insights
    with open('outputs/sentiment_insights.txt', 'w') as f:
        f.write(analyzer.generate_insights_text())

    print("\n Saved insights to outputs/sentiment_insights.txt")
