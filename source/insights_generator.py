

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from collections import Counter, defaultdict
import re


class InsightsGenerator:
    

    def __init__(self, df: pd.DataFrame):
       
        self.df = df.copy()

    def calculate_churn_risk_scores(self) -> pd.DataFrame:
        
        # Focus on external calls
        external = self.df[self.df['call_type'] == 'external'].copy()

        if len(external) == 0:
            return pd.DataFrame()

        # Extract account/company names from emails (rough heuristic)
        def extract_account(participants_str):
            # Get external emails (not @aegiscloud.com)
            emails = [e.strip() for e in participants_str.split(',')]
            external_emails = [e for e in emails if '@' in e and '@aegiscloud.com' not in e]

            if external_emails:
                # Extract domain as account identifier
                domain = external_emails[0].split('@')[1]
                return domain
            return 'Unknown'

        external['account'] = external['participants'].apply(extract_account)

        # Calculate risk score for each account
        account_risks = []

        for account in external['account'].unique():
            if account == 'Unknown':
                continue

            account_calls = external[external['account'] == account]

            # Risk factors
            avg_sentiment = account_calls['sentiment_score'].mean()
            negative_ratio = account_calls['negative_ratio'].mean()
            has_competitor = account_calls['has_competitor_mention'].any()
            has_renewal_discussion = account_calls['top_rule_category'].str.contains('renewal').any()
            avg_action_items = account_calls['action_items_count'].mean()
            recent_calls = len(account_calls[account_calls['start_time'] >= account_calls['start_time'].max() - pd.Timedelta(days=30)])

            # Calculate risk score (0-100)
            risk_score = 0

            # Negative sentiment is a strong signal
            if avg_sentiment < 3.0:
                risk_score += 30
            elif avg_sentiment < 3.5:
                risk_score += 20

            # High negative ratio
            if negative_ratio > 0.25:
                risk_score += 25

            # Competitor mention
            if has_competitor:
                risk_score += 20

            # High action items (unresolved issues)
            if avg_action_items > 4:
                risk_score += 15

            # Renewal discussion with negative sentiment
            if has_renewal_discussion:
                renewal_sentiment = account_calls[account_calls['top_rule_category'].str.contains('renewal')]['sentiment_score'].mean()
                if renewal_sentiment < 3.5:
                    risk_score += 20

            # Normalize to 0-100
            risk_score = min(risk_score, 100)

            # Determine risk level
            if risk_score >= 70:
                risk_level = 'CRITICAL'
            elif risk_score >= 50:
                risk_level = 'HIGH'
            elif risk_score >= 30:
                risk_level = 'MEDIUM'
            else:
                risk_level = 'LOW'

            account_risks.append({
                'account': account,
                'risk_score': risk_score,
                'risk_level': risk_level,
                'avg_sentiment': round(avg_sentiment, 2),
                'negative_ratio': round(negative_ratio, 2),
                'has_competitor_mention': has_competitor,
                'has_renewal_discussion': has_renewal_discussion,
                'total_calls': len(account_calls),
                'recent_calls_30d': recent_calls,
                'avg_action_items': round(avg_action_items, 1),
                'latest_call_date': account_calls['start_time'].max(),
                'latest_call_title': account_calls.loc[account_calls['start_time'].idxmax(), 'title']
            })

        risk_df = pd.DataFrame(account_risks).sort_values('risk_score', ascending=False)
        return risk_df

    def identify_product_priorities(self) -> List[Dict]:
        
        priorities = []

        # Common product areas to track
        product_areas = {
            'mfa': ['mfa', 'multi-factor', 'authentication', '2fa', 'totp'],
            'sso': ['sso', 'single sign-on', 'saml', 'okta'],
            'integrations': ['integration', 'connector', 'api', 'webhook', 'logvault', 'siem'],
            'reporting': ['report', 'dashboard', 'analytics', 'metrics'],
            'compliance': ['compliance', 'audit', 'sox', 'gdpr', 'hipaa'],
            'performance': ['slow', 'latency', 'performance', 'timeout'],
            'reliability': ['outage', 'downtime', 'availability', 'sla'],
            'ui_ux': ['confusing', 'complex', 'interface', 'usability', 'ux']
        }

        for area, keywords in product_areas.items():
            # Find mentions
            mentions = []
            for _, row in self.df.iterrows():
                text_lower = row['full_text'].lower()
                summary_lower = row['summary'].lower()

                for keyword in keywords:
                    if keyword in text_lower or keyword in summary_lower:
                        mentions.append({
                            'meeting_id': row['meeting_id'],
                            'title': row['title'],
                            'call_type': row['call_type'],
                            'sentiment': row['overall_sentiment'],
                            'sentiment_score': row['sentiment_score'],
                            'has_competitor': row['has_competitor_mention'],
                            'is_renewal': 'renewal' in row['top_rule_category']
                        })
                        break  # Only count once per transcript

            if mentions:
                # Calculate priority score
                priority_score = 0

                # More mentions = higher priority
                priority_score += len(mentions) * 5

                # Mentioned in external calls = higher priority
                external_mentions = [m for m in mentions if m['call_type'] == 'external']
                priority_score += len(external_mentions) * 10

                # Mentioned with negative sentiment
                negative_mentions = [m for m in mentions if 'negative' in m['sentiment']]
                priority_score += len(negative_mentions) * 8

                # Mentioned in competitive context
                competitive_mentions = [m for m in mentions if m['has_competitor']]
                priority_score += len(competitive_mentions) * 15

                # Mentioned in renewal discussions
                renewal_mentions = [m for m in mentions if m['is_renewal']]
                priority_score += len(renewal_mentions) * 12

                priorities.append({
                    'product_area': area,
                    'priority_score': priority_score,
                    'total_mentions': len(mentions),
                    'external_mentions': len(external_mentions),
                    'negative_sentiment_mentions': len(negative_mentions),
                    'competitive_mentions': len(competitive_mentions),
                    'renewal_mentions': len(renewal_mentions),
                    'avg_sentiment': round(np.mean([m['sentiment_score'] for m in mentions]), 2),
                    'sample_titles': [m['title'] for m in mentions[:3]]
                })

        return sorted(priorities, key=lambda x: x['priority_score'], reverse=True)

    def analyze_response_quality(self) -> Dict:
       
        # Focus on external and support calls
        customer_facing = self.df[self.df['call_type'].isin(['external', 'support'])].copy()

        if len(customer_facing) == 0:
            return {}

        metrics = {
            'total_customer_calls': len(customer_facing),
            'avg_duration': round(customer_facing['duration'].mean(), 1),
            'avg_action_items': round(customer_facing['action_items_count'].mean(), 1),
            'patterns': []
        }

        # Pattern 1: Calls that ended positively vs negatively
        positive_endings = customer_facing[customer_facing['overall_sentiment'].str.contains('positive')]
        negative_endings = customer_facing[customer_facing['overall_sentiment'].str.contains('negative')]

        metrics['positive_ending_rate'] = round(len(positive_endings) / len(customer_facing) * 100, 1)

        # What differentiates positive from negative?
        if len(positive_endings) > 0 and len(negative_endings) > 0:
            avg_duration_positive = positive_endings['duration'].mean()
            avg_duration_negative = negative_endings['duration'].mean()

            if avg_duration_negative > avg_duration_positive * 1.2:
                metrics['patterns'].append({
                    'finding': 'Negative calls are significantly longer',
                    'detail': f'Negative calls average {round(avg_duration_negative, 1)} min vs {round(avg_duration_positive, 1)} min for positive',
                    'recommendation': 'May indicate unresolved issues or unclear ownership. Consider better call structures.'
                })

        # Pattern 2: Action items without follow-up
        high_action_items = customer_facing[customer_facing['action_items_count'] >= 4]
        if len(high_action_items) > len(customer_facing) * 0.25:
            metrics['patterns'].append({
                'finding': 'High action item load',
                'detail': f'{len(high_action_items)} calls ({round(len(high_action_items)/len(customer_facing)*100, 1)}%) generated 4+ action items',
                'recommendation': 'Track completion rates. High action items may indicate reactive vs proactive support.'
            })

        # Pattern 3: Escalation language
        escalation_keywords = ['escalate', 'escalation', 'manager', 'leadership', 'ciso', 'executive']
        escalations = 0
        for _, row in customer_facing.iterrows():
            if any(kw in row['full_text'].lower() for kw in escalation_keywords):
                escalations += 1

        metrics['escalation_rate'] = round(escalations / len(customer_facing) * 100, 1)
        if metrics['escalation_rate'] > 15:
            metrics['patterns'].append({
                'finding': 'High escalation rate',
                'detail': f'{escalations} calls ({metrics["escalation_rate"]}%) mentioned escalations',
                'recommendation': 'Review root causes. May indicate gaps in first-line support training or authorization.'
            })

        return metrics

    def identify_knowledge_gaps(self) -> List[Dict]:
        
        gaps = []

        # Gap 1: Customer-facing teams unaware of known technical issues
        # Look for support/external calls about issues that have internal incident discussions
        incident_calls = self.df[self.df['top_rule_category'] == 'incident_response']
        external_calls = self.df[self.df['call_type'] == 'external']

        # Check for overlapping timeframes
        for _, incident in incident_calls.iterrows():
            incident_date = incident['start_time']

            # Find external calls within 7 days after incident
            relevant_external = external_calls[
                (external_calls['start_time'] >= incident_date) &
                (external_calls['start_time'] <= incident_date + pd.Timedelta(days=7))
            ]

            # Check if external calls mention the same issues
            incident_keywords = set(incident['summary'].lower().split())
            for _, ext_call in relevant_external.iterrows():
                ext_keywords = set(ext_call['summary'].lower().split())
                overlap = len(incident_keywords & ext_keywords)

                if overlap > 5:  # Significant keyword overlap
                    # Check if external team seems unaware
                    if 'unaware' in ext_call['full_text'].lower() or 'didn\'t know' in ext_call['full_text'].lower():
                        gaps.append({
                            'gap_type': 'Incident Communication Gap',
                            'incident_call': incident['title'],
                            'incident_date': incident['start_time'],
                            'affected_call': ext_call['title'],
                            'affected_date': ext_call['start_time'],
                            'impact': 'Customer-facing teams unaware of ongoing incidents',
                            'recommendation': 'Improve incident communication to all teams, not just engineering'
                        })

        # Gap 2: Competitive intelligence not reaching product/engineering
        competitive_external = external_calls[external_calls['has_competitor_mention']]
        internal_planning = self.df[self.df['top_rule_category'] == 'internal_planning']

        if len(competitive_external) > 0 and len(internal_planning) > 0:
            # Check if competitive mentions in external calls are discussed in planning
            comp_mentions_in_planning = 0
            for _, planning_call in internal_planning.iterrows():
                if planning_call['has_competitor_mention']:
                    comp_mentions_in_planning += 1

            if comp_mentions_in_planning < len(competitive_external) * 0.3:
                gaps.append({
                    'gap_type': 'Competitive Intelligence Not Reaching Planning',
                    'detail': f'{len(competitive_external)} external calls mentioned competitors, but only {comp_mentions_in_planning} planning calls discussed them',
                    'impact': 'Product decisions may not reflect competitive pressure',
                    'recommendation': 'Create regular competitive briefings for product/eng teams'
                })

        # Gap 3: Roadmap visibility to customer-facing teams
        product_feedback = self.df[self.df['top_rule_category'] == 'product_feedback']
        if len(product_feedback) > 0:
            # Check for phrases indicating uncertainty about roadmap
            uncertain_phrases = ['not sure when', 'don\'t know if', 'haven\'t heard', 'no update', 'checking with']
            uncertain_count = 0

            for _, call in product_feedback.iterrows():
                if any(phrase in call['full_text'].lower() for phrase in uncertain_phrases):
                    uncertain_count += 1

            if uncertain_count > len(product_feedback) * 0.3:
                gaps.append({
                    'gap_type': 'Roadmap Visibility Gap',
                    'detail': f'{uncertain_count}/{len(product_feedback)} product feedback calls show uncertainty about roadmap/status',
                    'impact': 'CS and sales teams lack confidence in customer conversations',
                    'recommendation': 'Implement regular roadmap syncs with customer-facing teams'
                })

        return gaps

    def generate_executive_summary(self) -> str:
       
        lines = []

        lines.append("# EXECUTIVE SUMMARY")
        lines.append("=" * 50)

        # Dataset overview
        lines.append(f"\n## Dataset Overview")
        lines.append(f"• Total transcripts analyzed: {len(self.df)}")
        lines.append(f"• Time period: {self.df['start_time'].min().date()} to {self.df['start_time'].max().date()}")
        call_type_dist = self.df['call_type'].value_counts()
        for call_type, count in call_type_dist.items():
            lines.append(f"• {call_type.title()} calls: {count} ({round(count/len(self.df)*100, 1)}%)")

        # Top insights
        lines.append(f"\n## Key Insights")

        # Churn risks
        churn_risks = self.calculate_churn_risk_scores()
        if len(churn_risks) > 0:
            critical_accounts = churn_risks[churn_risks['risk_level'] == 'CRITICAL']
            high_risk_accounts = churn_risks[churn_risks['risk_level'] == 'HIGH']

            lines.append(f"\n###  Churn Risk")
            if len(critical_accounts) > 0:
                lines.append(f"• {len(critical_accounts)} CRITICAL risk accounts need immediate attention:")
                for _, acc in critical_accounts.head(3).iterrows():
                    lines.append(f"  - {acc['account']} (score: {acc['risk_score']}, last call: {acc['latest_call_title']})")

            if len(high_risk_accounts) > 0:
                lines.append(f"• {len(high_risk_accounts)} additional HIGH risk accounts")

        # Product priorities
        priorities = self.identify_product_priorities()
        if priorities:
            lines.append(f"\n###  Top Product Priorities (by customer voice)")
            for i, priority in enumerate(priorities[:5], 1):
                lines.append(
                    f"{i}. **{priority['product_area'].upper()}**: "
                    f"{priority['total_mentions']} mentions "
                    f"({priority['competitive_mentions']} competitive, "
                    f"{priority['renewal_mentions']} in renewals)"
                )

        # Response quality
        response_quality = self.analyze_response_quality()
        if response_quality:
            lines.append(f"\n### Customer Interaction Quality")
            lines.append(f" Positive ending rate: {response_quality['positive_ending_rate']}%")
            lines.append(f" Escalation rate: {response_quality['escalation_rate']}%")
            if response_quality.get('patterns'):
                for pattern in response_quality['patterns'][:2]:
                    lines.append(f" {pattern['finding']}: {pattern['recommendation']}")

        # Knowledge gaps
        gaps = self.identify_knowledge_gaps()
        if gaps:
            lines.append(f"\n### Cross-Functional Gaps")
            for gap in gaps[:3]:
                lines.append(f" {gap['gap_type']}: {gap.get('impact', gap.get('detail'))}")

        lines.append(f"\n" + "=" * 50)
        return "\n".join(lines)


if __name__ == "__main__":
    # Load analyzed data
    df = pd.read_csv('outputs/categorized_transcripts.csv')

    # Generate insights
    generator = InsightsGenerator(df)

    print("=== CHURN RISK ANALYSIS ===")
    churn_risks = generator.calculate_churn_risk_scores()
    print(churn_risks[['account', 'risk_score', 'risk_level', 'avg_sentiment', 'has_competitor_mention']].head(10))

    print("\n=== PRODUCT PRIORITIES ===")
    priorities = generator.identify_product_priorities()
    for i, p in enumerate(priorities[:10], 1):
        print(f"{i}. {p['product_area'].upper()}: Priority Score {p['priority_score']}")
        print(f"   {p['total_mentions']} total mentions ({p['external_mentions']} external, "
              f"{p['competitive_mentions']} competitive)")

    print("\n=== RESPONSE QUALITY ===")
    response_quality = generator.analyze_response_quality()
    print(f"Positive ending rate: {response_quality.get('positive_ending_rate', 0)}%")
    print(f"Escalation rate: {response_quality.get('escalation_rate', 0)}%")
    for pattern in response_quality.get('patterns', []):
        print(f"   {pattern['finding']}")

    print("\n=== KNOWLEDGE GAPS ===")
    gaps = generator.identify_knowledge_gaps()
    for gap in gaps:
        print(f" {gap['gap_type']}: {gap.get('recommendation', gap.get('detail'))}")

    # Save executive summary
    summary = generator.generate_executive_summary()
    with open('outputs/executive_summary.txt', 'w') as f:
        f.write(summary)

    # Save detailed reports
    churn_risks.to_csv('outputs/churn_risk_analysis.csv', index=False)

    print("\ Saved executive summary and detailed reports to outputs/")
