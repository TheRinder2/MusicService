import pandas as pd
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict

def generate_recommendations(user_interactions: List[Dict], all_tracks: List[Dict], top_n: int = 10) -> List[Dict]:
    if not user_interactions:
        # Fallback: return top tracks or something else. For now, just return empty.
        return []

    # Prepare DataFrames
    tracks_df = pd.DataFrame(all_tracks)
    
    # Feature columns
    features = ['danceability', 'energy', 'tempo', 'valence', 'acousticness']
    
    # Normalize tempo for better similarity calculation
    tracks_df['tempo'] = tracks_df['tempo'] / tracks_df['tempo'].max()

    # Get features of liked tracks
    liked_track_ids = [i['track_id'] for i in user_interactions if i['rating'] >= 4] # Assuming 4+ is liked
    if not liked_track_ids:
        return []

    liked_tracks_features = tracks_df[tracks_df['id'].isin(liked_track_ids)][features]
    
    # Calculate User Profile (average of liked track features)
    user_profile = liked_tracks_features.mean().values.reshape(1, -1)
    
    # Calculate similarity between User Profile and all tracks
    all_tracks_features = tracks_df[features].values
    similarities = cosine_similarity(user_profile, all_tracks_features)[0]
    
    tracks_df['similarity'] = similarities
    
    # Filter out already liked tracks
    recommendations = tracks_df[~tracks_df['id'].isin(liked_track_ids)]
    
    # Sort and return top N
    recommendations = recommendations.sort_values(by='similarity', ascending=False)
    
    return recommendations.head(top_n).to_dict('records')
