

import json
import os
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import pandas as pd


@dataclass
class Transcript:
    
    meeting_id: str
    title: str
    start_time: datetime
    duration: float
    participants: List[str]
    transcript_data: List[Dict]
    summary: str
    action_items: List[str]
    topics: List[str]
    overall_sentiment: str
    sentiment_score: float
    key_moments: List[Dict]

    def to_dict(self) -> Dict:
        return {
            'meeting_id': self.meeting_id,
            'title': self.title,
            'start_time': self.start_time.isoformat() if isinstance(self.start_time, datetime) else self.start_time,
            'duration': self.duration,
            'participants': self.participants,
            'transcript_data': self.transcript_data,
            'summary': self.summary,
            'action_items': self.action_items,
            'topics': self.topics,
            'overall_sentiment': self.overall_sentiment,
            'sentiment_score': self.sentiment_score,
            'key_moments': self.key_moments
        }


class TranscriptLoader:
    

    def __init__(self, base_path: str = "."):
        self.base_path = Path(base_path)
        self.transcripts: List[Transcript] = []

    def load_all_transcripts(self) -> List[Transcript]:
        
        transcript_dirs = [d for d in self.base_path.iterdir()
                          if d.is_dir() and d.name.startswith('01KQ')]

        print(f"Found {len(transcript_dirs)} transcript directories")

        for trans_dir in transcript_dirs:
            try:
                transcript = self._load_single_transcript(trans_dir)
                if transcript:
                    self.transcripts.append(transcript)
            except Exception as e:
                print(f"Error loading {trans_dir.name}: {e}")

        print(f"Successfully loaded {len(self.transcripts)} transcripts")
        return self.transcripts

    def _load_single_transcript(self, directory: Path) -> Optional[Transcript]:
        

        # Load meeting info
        meeting_info_path = directory / "meeting-info.json"
        if not meeting_info_path.exists():
            return None

        with open(meeting_info_path, 'r') as f:
            meeting_info = json.load(f)

        # Load transcript data
        transcript_path = directory / "transcript.json"
        with open(transcript_path, 'r') as f:
            transcript_data = json.load(f)

        # Load summary
        summary_path = directory / "summary.json"
        with open(summary_path, 'r') as f:
            summary_data = json.load(f)

        # Parse datetime
        start_time = datetime.fromisoformat(meeting_info['startTime'].replace('Z', '+00:00'))

        return Transcript(
            meeting_id=meeting_info['meetingId'],
            title=meeting_info['title'],
            start_time=start_time,
            duration=meeting_info['duration'],
            participants=meeting_info.get('allEmails', []),
            transcript_data=transcript_data['data'],
            summary=summary_data['summary'],
            action_items=summary_data.get('actionItems', []),
            topics=summary_data.get('topics', []),
            overall_sentiment=summary_data.get('overallSentiment', 'neutral'),
            sentiment_score=summary_data.get('sentimentScore', 0),
            key_moments=summary_data.get('keyMoments', [])
        )

    def to_dataframe(self) -> pd.DataFrame:
       
        records = []

        for t in self.transcripts:
            # Get full text
            full_text = " ".join([s['sentence'] for s in t.transcript_data])

            # Count sentiment mentions
            sentiment_counts = {
                'positive': sum(1 for s in t.transcript_data if s.get('sentimentType') == 'positive'),
                'negative': sum(1 for s in t.transcript_data if s.get('sentimentType') == 'negative'),
                'neutral': sum(1 for s in t.transcript_data if s.get('sentimentType') == 'neutral')
            }

            # Check for specific indicators
            has_competitor_mention = any(comp in full_text.lower()
                                        for comp in ['competitor', 'vaultedge', 'sentinelshield',
                                                    'cybernova', 'fortiguard'])

            has_outage_mention = any(term in full_text.lower()
                                    for term in ['outage', 'down', 'incident', 'failure'])

            has_renewal_mention = any(term in full_text.lower()
                                     for term in ['renewal', 'renew', 'contract', 'subscription'])

            records.append({
                'meeting_id': t.meeting_id,
                'title': t.title,
                'start_time': t.start_time,
                'duration': t.duration,
                'num_participants': len(t.participants),
                'participants': ', '.join(t.participants),
                'full_text': full_text,
                'word_count': len(full_text.split()),
                'summary': t.summary,
                'action_items_count': len(t.action_items),
                'action_items': t.action_items,
                'topics': t.topics,
                'overall_sentiment': t.overall_sentiment,
                'sentiment_score': t.sentiment_score,
                'positive_count': sentiment_counts['positive'],
                'negative_count': sentiment_counts['negative'],
                'neutral_count': sentiment_counts['neutral'],
                'has_competitor_mention': has_competitor_mention,
                'has_outage_mention': has_outage_mention,
                'has_renewal_mention': has_renewal_mention,
                'key_moments': t.key_moments
            })

        return pd.DataFrame(records)


if __name__ == "__main__":
    # Test the loader
    loader = TranscriptLoader("./dataset")
    transcripts = loader.load_all_transcripts()
    df = loader.to_dataframe()

    print(f"\nLoaded {len(df)} transcripts")
    print(f"\nDataFrame shape: {df.shape}")
    print(f"\nColumns: {df.columns.tolist()}")
    print(f"\nSample data:")
    print(df[['meeting_id', 'title', 'duration', 'overall_sentiment']].head())
