# Transcript Intelligence Pipeline

A practical system for analyzing B2B SaaS call transcripts across customer support, external sales/CS, and internal engineering calls.

## Project Structure

```
.
├── src/
│   ├── data_loader.py          # Load and parse transcript data
│   ├── categorizer.py           # Topic/theme categorization pipeline
│   ├── sentiment_analyzer.py    # Sentiment analysis across call types
│   ├── insights_generator.py    # Additional insights (churn risk, priority, etc.)
│   └── utils.py                 # Helper functions
├── notebooks/
│   ├── 01_exploratory_analysis.ipynb
│   ├── 02_categorization.ipynb
│   └── 03_insights_deep_dive.ipynb
├── outputs/
│   ├── categorized_transcripts.json
│   ├── sentiment_analysis.json
│   └── visualizations/
├── requirements.txt
└── README.md
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the full pipeline
python src/main.py

# Or explore interactively
jupyter notebook notebooks/01_exploratory_analysis.ipynb
```

## Approach Overview

### 1. Categorization Strategy
I opted for a **hybrid approach** combining:
- **LLM-based zero-shot classification** for nuanced topic extraction (using Claude via Anthropic API)
- **Rule-based patterns** for known issues/themes that appear repeatedly
- **Embedding-based clustering** to validate categories and find patterns the LLM might miss

**Why hybrid?** Pure LLM classification is expensive and can be inconsistent. Pure clustering misses semantic nuances. Combining them gives us the best of both worlds - semantic understanding from LLMs with validation from clustering patterns.

### 2. Sentiment Analysis
- Per-sentence sentiment already provided in data
- Aggregated sentiment across entire calls, by speaker, and over time
- Identified sentiment shifts within conversations (critical for support/renewal calls)
- Correlated sentiment with call outcomes and action items

### 3. Additional Insights
Beyond the required tasks, I built:
- **Churn risk detection**: Flags accounts at risk based on sentiment, issue patterns, competitor mentions
- **Engineering priority scoring**: Identifies which product gaps are mentioned most frequently
- **Response quality metrics**: Analyzes support/CS rep effectiveness
- **Cross-functional knowledge gaps**: Detects when teams need better communication

## Key Findings

*(This will be populated after running the analysis)*

## Tech Stack
- Python 3.10+
- pandas, numpy - data manipulation
- scikit-learn - clustering, embeddings
- anthropic - LLM API calls
- matplotlib, seaborn, plotly - visualizations
- jupyter - exploratory notebooks
