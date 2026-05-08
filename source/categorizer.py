

import re
from typing import List, Dict, Tuple
from collections import Counter
import numpy as np
import pandas as pd
from anthropic import Anthropic
import os


class TranscriptCategorizer:
    

    # Define known patterns that indicate specific categories
    CATEGORY_PATTERNS = {
        'customer_support': [
            r'\b(support ticket|issue reported|customer complaint|bug|error|not working)\b',
            r'\b(mfa|sso|authentication|login problem)\b',
            r'\b(escalat(e|ed|ion))\b'
        ],
        'renewal_risk': [
            r'\b(renewal|churn|competitor|switch(ing)?|evaluation)\b',
            r'\b(vaultedge|sentinelshield|cybernova|fortiguard)\b',
            r'\b(contract|pricing|cost)\b'
        ],
        'incident_response': [
            r'\b(outage|down|incident|failure|cascading)\b',
            r'\b(postmortem|post-incident|root cause)\b',
            r'\b(remediation|fix|recovery)\b'
        ],
        'product_feedback': [
            r'\b(feature request|enhancement|improvement)\b',
            r'\b(roadmap|priorit(y|ization))\b',
            r'\b(gap|missing|doesn\'t have)\b'
        ],
        'competitive_intelligence': [
            r'\b(competitor|competitive|competition)\b',
            r'\b(market position|market share)\b',
            r'\b(differentiator|advantage)\b'
        ],
        'internal_planning': [
            r'\b(sprint planning|capacity|bandwidth|engineering)\b',
            r'\b(timeline|deadline|milestone)\b',
            r'\b(resource|headcount|hire)\b'
        ]
    }

    def __init__(self, api_key: str = None):
        
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')
        if self.api_key:
            self.client = Anthropic(api_key=self.api_key)
        else:
            self.client = None
            print("Warning: No API key provided. LLM classification disabled.")

    def categorize_rule_based(self, text: str) -> Dict[str, float]:
        
        text_lower = text.lower()
        scores = {}

        for category, patterns in self.CATEGORY_PATTERNS.items():
            matches = 0
            for pattern in patterns:
                matches += len(re.findall(pattern, text_lower))

            # Normalize by text length to avoid bias toward longer texts
            score = matches / max(len(text_lower.split()), 1)
            scores[category] = min(score * 100, 1.0)  # cap at 1.0

        return scores

    def categorize_with_llm(self, text: str, summary: str) -> Dict:
        
        if not self.client:
            return {
                'primary_category': 'unknown',
                'secondary_categories': [],
                'reasoning': 'LLM classification disabled'
            }

        # Keep context focused by using summary + snippet
        context = f"Summary: {summary}\n\nTranscript excerpt: {text[:2000]}"

        prompt = f"""Analyze this B2B SaaS call transcript and categorize it.

{context}

Categories to choose from:
1. Customer Support - Troubleshooting customer issues, bug reports
2. Renewal Discussion - Contract renewals, churn risk, pricing discussions
3. Incident Response - Outages, system failures, postmortems
4. Product Feedback - Feature requests, gaps, product improvements
5. Competitive Intelligence - Competitor analysis, market positioning
6. Internal Planning - Sprint planning, roadmap, resource allocation
7. Sales/Demo - Product demos, sales calls, deal discussions
8. Onboarding - New customer onboarding, training
9. Executive Sync - High-level strategy, business review
10. Other - Doesn't fit above categories

Provide:
1. Primary category (the main theme)
2. Secondary categories (if applicable, max 2)
3. Brief reasoning (2-3 sentences)

Format as JSON:
{{
  "primary_category": "...",
  "secondary_categories": ["...", "..."],
  "reasoning": "..."
}}"""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}]
            )

            result_text = response.content[0].text
            # Extract JSON from response
            import json
            # Find JSON in the response
            json_start = result_text.find('{')
            json_end = result_text.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                result = json.loads(result_text[json_start:json_end])
                return result
            else:
                return {
                    'primary_category': 'unknown',
                    'secondary_categories': [],
                    'reasoning': 'Failed to parse LLM response'
                }

        except Exception as e:
            print(f"Error in LLM classification: {e}")
            return {
                'primary_category': 'unknown',
                'secondary_categories': [],
                'reasoning': f'Error: {str(e)}'
            }

    def infer_call_type(self, row: pd.Series) -> str:
        
        title = row['title'].lower()
        summary = row['summary'].lower()
        participants = row['participants'].lower()
        full_text = row['full_text'].lower()

        # Check for internal indicators
        internal_indicators = [
            'sprint', 'standup', 'planning', 'retro', 'retrospective',
            'incident review', 'postmortem', 'engineering', 'sync'
        ]

        # Check for external indicators
        external_indicators = [
            'customer', 'client', 'renewal', 'account', 'demo', 'sales'
        ]

        # Check for support indicators
        support_indicators = [
            'support', 'ticket', 'issue', 'bug', 'escalation', 'troubleshoot'
        ]

        # Count matches
        internal_score = sum(1 for ind in internal_indicators if ind in title or ind in summary)
        external_score = sum(1 for ind in external_indicators if ind in title or ind in summary)
        support_score = sum(1 for ind in support_indicators if ind in title or ind in summary)

        # Check for @ patterns indicating internal email
        internal_email_count = participants.count('@aegiscloud.com')
        external_email_count = len([e for e in row['participants'].split(', ')
                                   if e and '@' in e and '@aegiscloud.com' not in e])

        # If all internal emails, likely internal
        if internal_email_count >= 2 and external_email_count == 0:
            internal_score += 2

        # If mix of internal and external, likely external
        if external_email_count > 0:
            external_score += 2

        # Return highest score
        scores = {
            'internal': internal_score,
            'external': external_score,
            'support': support_score
        }

        return max(scores, key=scores.get)

    def categorize_all(self, df: pd.DataFrame, use_llm: bool = True) -> pd.DataFrame:
       
        results = []

        print(f"Categorizing {len(df)} transcripts...")

        for idx, row in df.iterrows():
            # Rule-based
            rule_scores = self.categorize_rule_based(row['full_text'])

            # LLM-based (if enabled and every 5th to save API calls)
            llm_result = None
            if use_llm and self.client and idx % 5 == 0:
                llm_result = self.categorize_with_llm(row['full_text'], row['summary'])

            # Infer call type
            call_type = self.infer_call_type(row)

            results.append({
                'meeting_id': row['meeting_id'],
                'rule_based_scores': rule_scores,
                'llm_primary_category': llm_result['primary_category'] if llm_result else None,
                'llm_secondary_categories': llm_result['secondary_categories'] if llm_result else [],
                'llm_reasoning': llm_result['reasoning'] if llm_result else None,
                'call_type': call_type,
                'top_rule_category': max(rule_scores, key=rule_scores.get) if rule_scores else 'unknown'
            })

            if (idx + 1) % 10 == 0:
                print(f"  Processed {idx + 1}/{len(df)} transcripts")

        results_df = pd.DataFrame(results)
        return df.merge(results_df, on='meeting_id', how='left')


def generate_category_summary(df: pd.DataFrame) -> Dict:
    
    summary = {
        'total_transcripts': len(df),
        'call_type_distribution': df['call_type'].value_counts().to_dict(),
        'top_rule_categories': df['top_rule_category'].value_counts().head(10).to_dict(),
        'transcripts_by_category': {}
    }

    # Get examples for each category
    for category in df['top_rule_category'].unique():
        cat_df = df[df['top_rule_category'] == category]
        summary['transcripts_by_category'][category] = {
            'count': len(cat_df),
            'examples': cat_df[['title', 'summary']].head(3).to_dict('records')
        }

    return summary


if __name__ == "__main__":
    from data_loader import TranscriptLoader

    # Load data
    loader = TranscriptLoader("./dataset")
    transcripts = loader.load_all_transcripts()
    df = loader.to_dataframe()

    # Categorize (without LLM for now to test)
    categorizer = TranscriptCategorizer()
    categorized_df = categorizer.categorize_all(df, use_llm=False)

    # Generate summary
    summary = generate_category_summary(categorized_df)

    print("\n=== Categorization Summary ===")
    print(f"Total transcripts: {summary['total_transcripts']}")
    print(f"\nCall type distribution:")
    for call_type, count in summary['call_type_distribution'].items():
        print(f"  {call_type}: {count}")

    print(f"\nTop categories:")
    for category, count in summary['top_rule_categories'].items():
        print(f"  {category}: {count}")

    # Save results
    categorized_df.to_csv('outputs/categorized_transcripts.csv', index=False)
    print("\nSaved results to outputs/categorized_transcripts.csv")
