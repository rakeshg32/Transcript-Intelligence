

import pandas as pd
import numpy as np


def enrich_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    
    df = df.copy()

    # Sentiment ratios
    df['total_sentiments'] = (df['positive_count'] +
                              df['negative_count'] +
                              df['neutral_count'])

    df['positive_ratio'] = df['positive_count'] / df['total_sentiments']
    df['negative_ratio'] = df['negative_count'] / df['total_sentiments']
    df['neutral_ratio'] = df['neutral_count'] / df['total_sentiments']

    # Time-based features
    if not pd.api.types.is_datetime64_any_dtype(df['start_time']):
        df['start_time'] = pd.to_datetime(df['start_time'])

    df['date'] = df['start_time'].dt.date
    df['hour'] = df['start_time'].dt.hour
    df['day_of_week'] = df['start_time'].dt.day_name()

    # Text features
    df['avg_words_per_minute'] = df['word_count'] / df['duration']

    return df


def load_and_prepare_data(categorized_csv_path: str) -> pd.DataFrame:
    
    df = pd.read_csv(categorized_csv_path)
    df = enrich_dataframe(df)
    return df
