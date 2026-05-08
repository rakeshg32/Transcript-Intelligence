

import os
from data_loader import TranscriptLoader
from categorizer import TranscriptCategorizer, generate_category_summary
from sentiment_analyzer import SentimentAnalyzer
from insights_generator import InsightsGenerator
from utils import enrich_dataframe
import json


def main():
    

    print("=" * 60)
    print("TRANSCRIPT INTELLIGENCE PIPELINE")
    print("=" * 60)

    # Step 1: Load data
    print("\n[1/5] Loading transcript data...")
    loader = TranscriptLoader("C:/Users/RAKESH/Downloads/interview-assignment/interview-assignment/dataset")
    transcripts = loader.load_all_transcripts()
    df = loader.to_dataframe()
    print(f"  Loaded {len(df)} transcripts")

    # Step 2: Categorize
    print("\n[2/5] Categorizing transcripts...")
    categorizer = TranscriptCategorizer()  
    categorized_df = categorizer.categorize_all(df, use_llm=False)

    # Save categorized data
    categorized_df.to_csv('outputs/categorized_transcripts.csv', index=False)
    print(f"  Categorized transcripts saved")

    # Generate category summary
    category_summary = generate_category_summary(categorized_df)
    with open('outputs/category_summary.json', 'w') as f:
        json.dump(category_summary, f, indent=2, default=str)

    print(f"\nCategory Distribution:")
    for call_type, count in category_summary['call_type_distribution'].items():
        print(f"  {call_type}: {count}")

    # Step 3: Sentiment Analysis
    print("\n[3/5] Analyzing sentiment...")
    
    enriched_df = enrich_dataframe(categorized_df)
    enriched_df.to_csv('outputs/enriched_transcripts.csv', index=False)

    analyzer = SentimentAnalyzer(enriched_df)

    # Save sentiment insights
    insights_text = analyzer.generate_insights_text()
    with open('outputs/sentiment_insights.txt', 'w', encoding='utf-8') as f:
        f.write(insights_text)

    # Save detailed analyses
    by_call_type = analyzer.analyze_by_call_type()
    by_call_type.to_csv('outputs/sentiment_by_call_type.csv', index=False)

    by_category = analyzer.analyze_by_category()
    by_category.to_csv('outputs/sentiment_by_category.csv', index=False)

    trends = analyzer.analyze_temporal_trends()
    with open('outputs/sentiment_trends.json', 'w') as f:
        json.dump(trends, f, indent=2, default=str)

    patterns = analyzer.identify_problem_patterns()
    with open('outputs/problem_patterns.json', 'w') as f:
        json.dump(patterns, f, indent=2, default=str)

    print(f"  Sentiment analysis complete")
    print(f"  Average sentiment: {enriched_df['sentiment_score'].mean():.2f}/5.0")
    print(f"  Trend: {trends['sentiment_trend_direction']}")

    # Step 4: Generate Insights
    print("\n[4/5] Generating advanced insights...")
    insights_gen = InsightsGenerator(enriched_df)

    # Churn risk analysis
    churn_risks = insights_gen.calculate_churn_risk_scores()
    if len(churn_risks) > 0:
        churn_risks.to_csv('outputs/churn_risk_analysis.csv', index=False)
        critical_count = len(churn_risks[churn_risks['risk_level'] == 'CRITICAL'])
        high_count = len(churn_risks[churn_risks['risk_level'] == 'HIGH'])
        print(f"  Churn risk: {critical_count} critical, {high_count} high risk accounts")

    # Product priorities
    priorities = insights_gen.identify_product_priorities()
    with open('outputs/product_priorities.json', 'w') as f:
        json.dump(priorities, f, indent=2, default=str)
    print(f"  Identified {len(priorities)} product priority areas")

    # Response quality
    response_quality = insights_gen.analyze_response_quality()
    with open('outputs/response_quality.json', 'w') as f:
        json.dump(response_quality, f, indent=2, default=str)

    # Knowledge gaps
    gaps = insights_gen.identify_knowledge_gaps()
    with open('outputs/knowledge_gaps.json', 'w') as f:
        json.dump(gaps, f, indent=2, default=str)
    print(f"  Detected {len(gaps)} cross-functional knowledge gaps")

    # Executive summary
    executive_summary = insights_gen.generate_executive_summary()
    with open('outputs/executive_summary.txt', 'w', encoding='utf-8') as f:
        f.write(executive_summary)

    print("\n[5/5] Creating visualizations...")
    # Import visualization module
    try:
        from visualizations import create_all_visualizations
        create_all_visualizations(enriched_df, churn_risks, priorities)
        print("  Visualizations created")
    except ImportError:
        print(" Visualization module not found, skipping...")

    # Final summary
    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print("=" * 60)
    print("\nGenerated outputs:")
    print("  1. outputs/categorized_transcripts.csv - Full categorized dataset")
    print("  2. outputs/executive_summary.txt - High-level summary")
    print("  3. outputs/churn_risk_analysis.csv - Account risk scores")
    print("  4. outputs/product_priorities.json - Prioritized product gaps")
    print("  5. outputs/sentiment_*.csv - Sentiment breakdowns")
    print("  6. outputs/visualizations/ - Charts and graphs")
    print("\nKey Findings:")
    print(insights_text.split('\n')[0:10])  # Print first few lines


if __name__ == "__main__":
    # Create outputs directory if needed
    os.makedirs('outputs/visualizations', exist_ok=True)

    # Run pipeline
    main()
