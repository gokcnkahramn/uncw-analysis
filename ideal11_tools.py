import json
import glob
import pandas as pd
import itertools

def get_all_positions_from_json(json_folder):
    """
    Belirtilen klasördeki tüm JSON dosyalarından benzersiz pozisyon/mevkii isimlerini döndürür.
    """
    positions = set()
    for json_file in glob.glob(f"{json_folder}/*.json"):
        with open(json_file, "r") as f:
            data = json.load(f)
            for player in data.get("players", []):
                pos = player.get("positionName")
                if pos:
                    positions.add(pos)
    return sorted(list(positions))


def ideal_11(player_stats_df, position_col='positionName', score_col='performance_score', positions=None, team_name='University of North Carolina Wilmington'):
    """
    Her pozisyon için en iyi oyunculardan ideal 11 oluşturur.
    Sadece belirli bir takımın oyuncularını dahil eder.
    """
    # Takım filtresi uygula
    filtered_df = player_stats_df[player_stats_df['teamName'] == team_name].copy()
    ideal_11 = []
    if positions is None:
        positions = filtered_df[position_col].unique()
    for pos in positions:
        candidates = filtered_df[filtered_df[position_col] == pos]
        if not candidates.empty:
            best_player = candidates.sort_values(by=score_col, ascending=False).iloc[0]
            ideal_11.append(best_player)
    return pd.DataFrame(ideal_11)


def best_3_substitutions(current_11, bench_players, position_col='positionName', score_col='performance_score'):
    """
    Mevcut 11'den 3 oyuncu çıkarıp, yedeklerden 3 oyuncu ekleyerek en yüksek skoru veren kombinasyonu bulur.
    current_11 ve bench_players DataFrame olmalı.
    """
    best_score = None
    best_out = None
    best_in = None
    best_new_11 = None
    for out_players in itertools.combinations(current_11.index, 3):
        temp_11 = current_11.drop(list(out_players))
        for in_players in itertools.combinations(bench_players.index, 3):
            new_11 = pd.concat([temp_11, bench_players.loc[list(in_players)]], ignore_index=True)
            total_score = new_11[score_col].sum()
            if (best_score is None) or (total_score > best_score):
                best_score = total_score
                best_out = current_11.loc[list(out_players)]
                best_in = bench_players.loc[list(in_players)]
                best_new_11 = new_11
    return {
        'best_out': best_out,
        'best_in': best_in,
        'best_new_11': best_new_11,
        'best_score': best_score
    }
