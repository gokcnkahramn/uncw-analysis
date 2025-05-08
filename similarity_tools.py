import pandas as pd
import numpy as np
import re
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier


def normalize_name(name):
    """
    Oyuncu isimlerini 'A. Soyad' formatına normalize eder.
    """
    name = str(name).strip()
    if re.match(r'^[A-Z]\.[ ]?\S+', name):
        return name
    parts = name.split()
    if len(parts) >= 2:
        return f"{parts[0][0]}. {parts[-1]}"
    return name


def most_similar_team(selected_team, team_csv='team_events_merged.csv'):
    """
    Takımlar arasında en benzer takımı bulur. (Maç başına ortalama ile, StandardScaler ile normalize edilmiş)
    """
    df = pd.read_csv(team_csv)
    # Sadece takım adı olan (boş olmayan) satırları al
    df = df[df['teamName'].notnull()]
    # Her takımın kaç maçı var?
    match_counts = df.groupby('teamName').size()
    # Her takımın toplam istatistikleri (sadece sayısal kolonlar)
    team_sums = df.groupby('teamName').sum(numeric_only=True)
    # Maç başına ortalama istatistikler
    team_means = team_sums.div(match_counts, axis=0)
    X = team_means.values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    teams = team_means.index.tolist()
    if selected_team not in teams:
        raise ValueError("Takım bulunamadı.")
    idx = teams.index(selected_team)
    similarities = cosine_similarity([X_scaled[idx]], X_scaled)[0]
    similarities[idx] = -1  # Kendisiyle benzerliği hariç tut
    most_similar_idx = np.argmax(similarities)
    return teams[most_similar_idx], similarities[most_similar_idx]


def player_similarity(selected_player, player_csv='player_events_merged.csv', top_n=10):
    """
    Seçilen oyuncuya en çok benzeyen ilk N oyuncuyu, benzerlik yüzdesi, pozisyonu ve istatistikleriyle birlikte döner.
    """
    df = pd.read_csv(player_csv)
    df = df.dropna()
    numeric_cols = df.select_dtypes(include='number').columns
    X = df[numeric_cols].values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    players = df['label_text'].tolist()
    positions = df['positionName'].tolist()
    if selected_player not in players:
        raise ValueError("Oyuncu bulunamadı.")
    idx = players.index(selected_player)
    similarities = cosine_similarity([X_scaled[idx]], X_scaled)[0]
    similarities[idx] = -1  # Kendisiyle benzerliği hariç tut
    # En çok benzeyen ilk N oyuncunun indeksleri (skora göre azalan sırada)
    top_indices = np.argsort(similarities)[-top_n:][::-1]
    top_players = []
    for i in top_indices:
        player_info = {
            'Oyuncu': players[i],
            'Benzerlik (%)': similarities[i]*100,
            'Pozisyon': positions[i]
        }
        # Diğer istatistikleri de ekle
        for feat in numeric_cols:
            player_info[feat] = df.iloc[i][feat]
        top_players.append(player_info)
    # Feature importance
    rf = RandomForestClassifier()
    rf.fit(X_scaled, positions)
    importances = rf.feature_importances_
    feature_importance = sorted(zip(numeric_cols, importances), key=lambda x: -x[1])
    return {
        'top_similar_players': top_players,
        'feature_importance': feature_importance
    }
