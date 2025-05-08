import os
import pandas as pd
import json
import re

def normalize_name(name):
    name = str(name).strip()
    # Eğer zaten 'X. Soyad' formatında ise dokunma
    if re.match(r'^[A-Z]\.[ ]?\S+', name):
        return name
    parts = name.split()
    if len(parts) == 2:
        return f"{parts[0][0]}. {parts[1]}"
    return name  # Format dışı ise dokunma

def is_player_name(text):
    return isinstance(text, str) and bool(re.match(r"^\d+\s*-\s*.+", str(text).strip()))

def fix_swapped_columns_row(row):
    code_val = row.get('code', None)
    label_val = row.get('label_text', None)
    if is_player_name(code_val) and (not is_player_name(label_val) or pd.isna(label_val)):
        row['code'], row['label_text'] = label_val, code_val
    return row

import xml.etree.ElementTree as ET

def load_all_xml_instances(xml_folder):
    all_instances = []
    if not os.path.exists(xml_folder):
        print(f"Klasör bulunamadı: {xml_folder}")
        return pd.DataFrame()
    for fname in os.listdir(xml_folder):
        # Sadece 'full match' içeren dosyalar alınacak
        if fname.endswith('.xml') and 'full match' in fname.lower():
            file_path = os.path.join(xml_folder, fname)
            try:
                tree = ET.parse(file_path)
                root = tree.getroot()
                for inst in root.findall('.//instance'):
                    row = {}
                    for child in inst:
                        if child.tag == 'label':
                            for sub in child:
                                row[f'label_{sub.tag}'] = sub.text
                        else:
                            row[child.tag] = child.text
                    row['source_file'] = fname
                    # Swap düzeltici fonksiyonu uygula
                    row = fix_swapped_columns_row(row)
                    all_instances.append(row)
            except Exception as e:
                print(f"HATALI XML: {fname} - {e}")
    if all_instances:
        return pd.DataFrame(all_instances)
    else:
        return pd.DataFrame()

def clean_player_events_csv(input_csv, output_csv):
    if not os.path.exists(input_csv):
        print(f"Dosya bulunamadı: {input_csv}")
        return
    df = pd.read_csv(input_csv)
    # 1. Forma numarasını kaldır
    df['label_text'] = df['label_text'].astype(str).str.replace(r'^\s*\d+\s*-\s*', '', regex=True)
    # 2. Sütun adlarında takım ismini kaldır
    new_columns = []
    for col in df.columns:
        if '-' in col:
            new_col = col.split('-', 1)[1].strip()
            new_columns.append(new_col)
        else:
            new_columns.append(col)
    df.columns = new_columns
    # 3. Oyuncu isimlerini normalize et
    df['label_text'] = df['label_text'].apply(normalize_name)
    df.to_csv(output_csv, index=False)
    print(f"Temizlenmiş dosya kaydedildi: {output_csv}")

# XML dosyalarını oku
xml_folder = './docs/xml'
df_xml = load_all_xml_instances(xml_folder)

def split_code_team_event(df):
    df['teamName'] = df['code'].apply(lambda x: str(x).split('-')[0].strip() if pd.notna(x) and '-' in str(x) else '')
    df['eventType'] = df['code'].apply(lambda x: '-'.join(str(x).split('-')[1:]).strip() if pd.notna(x) and '-' in str(x) else str(x))
    return df

df_xml = split_code_team_event(df_xml)

# 2. JSON eventlerini oku (klasörden topluca)
def load_all_json_events(json_folder):
    all_events = []
    if not os.path.exists(json_folder):
        print(f"Klasör bulunamadı: {json_folder}")
        return pd.DataFrame()
    for fname in os.listdir(json_folder):
        if fname.endswith('.json'):
            with open(os.path.join(json_folder, fname), 'r', encoding='utf-8') as f:
                data = json.load(f)
            if 'events' in data and isinstance(data['events'], list):
                df = pd.DataFrame(data['events'])
                if 'teamName' not in df.columns:
                    df['teamName'] = data.get('metaData', {}).get('name', fname)
                if 'playerName' not in df.columns and 'playerId' in df.columns:
                    # Eğer oyuncu adı yoksa, boş bırak
                    df['playerName'] = ''
                all_events.append(df)
    if all_events:
        return pd.concat(all_events, ignore_index=True)
    else:
        return pd.DataFrame()

json_folder = './docs/json'
df_json = load_all_json_events(json_folder)

# --- Takım başına maç sayısı hesaplama fonksiyonu ---
def get_team_match_counts_from_filenames(json_folder):
    team_match_counts = {}
    for fname in os.listdir(json_folder):
        if fname.endswith('.json'):
            # Dosya adında " vs " ile iki takımı ayır
            match = re.search(r'(.+?) vs (.+?) SciSportsEvents', fname)
            if match:
                team1 = match.group(1).strip()
                team2 = match.group(2).strip()
                for team in [team1, team2]:
                    team_match_counts[team] = team_match_counts.get(team, 0) + 1
    return team_match_counts

team_match_counts = get_team_match_counts_from_filenames(json_folder)

# 3. Takım bazında pivotlar
if not df_xml.empty:
    team_events_xml = df_xml.pivot_table(index='teamName', columns='eventType', values='ID', aggfunc='count', fill_value=0)
    # Her takım satırını kendi maç sayısına böl
    for team in team_events_xml.index:
        if team in team_match_counts and team_match_counts[team] > 0:
            team_events_xml.loc[team] = team_events_xml.loc[team] / team_match_counts[team]
    team_events_xml.to_csv('team_events_xml.csv')
else:
    team_events_xml = pd.DataFrame()

if not df_json.empty:
    team_events_json = df_json.pivot_table(index='teamName', columns='baseTypeName', values='eventId', aggfunc='count', fill_value=0)
    # Her takım satırını kendi maç sayısına böl
    for team in team_events_json.index:
        if team in team_match_counts and team_match_counts[team] > 0:
            team_events_json.loc[team] = team_events_json.loc[team] / team_match_counts[team]
    team_events_json.to_csv('team_events_json.csv')
else:
    team_events_json = pd.DataFrame()

# 4. Oyuncu bazında pivotlar
if not df_xml.empty:
    player_events_xml = df_xml.pivot_table(index='label_text', columns='code', values='ID', aggfunc='count', fill_value=0)
    player_events_xml = player_events_xml.astype(float)   # dtype uyumsuzluğu çözümü
    # Oyuncunun takımını bulup, takımın maç sayısına böl
    if 'teamName' in df_xml.columns:
        player_team_map = df_xml.set_index('label_text')['teamName'].to_dict()
        for player in player_events_xml.index:
            team = player_team_map.get(player, None)
            if team in team_match_counts and team_match_counts[team] > 0:
                player_events_xml.loc[player] = player_events_xml.loc[player] / team_match_counts[team]
    player_events_xml.to_csv('player_events_xml.csv')
    clean_player_events_csv('player_events_xml.csv', 'player_events_xml_cleaned.csv')
else:
    player_events_xml = pd.DataFrame()

if not df_json.empty:
    player_events_json = df_json.pivot_table(index='playerName', columns='baseTypeName', values='eventId', aggfunc='count', fill_value=0)
    # Oyuncunun takımını bulup, takımın maç sayısına böl
    if 'teamName' in df_json.columns:
        player_team_map = df_json.set_index('playerName')['teamName'].to_dict()
        for player in player_events_json.index:
            team = player_team_map.get(player, None)
            if team in team_match_counts and team_match_counts[team] > 0:
                player_events_json.loc[player] = player_events_json.loc[player] / team_match_counts[team]
    player_events_json.reset_index(inplace=True)
    player_events_json['playerName'] = player_events_json['playerName'].apply(normalize_name)
    player_events_json.to_csv('player_events_json.csv', index=False)
else:
    player_events_json = pd.DataFrame()

# 5. Birleştirme (oyuncu bazında)
if not player_events_xml.empty and not player_events_json.empty:
    player_events_xml_cleaned = pd.read_csv('player_events_xml_cleaned.csv')
    player_events_json = pd.read_csv('player_events_json.csv')
    # Eğer player_events_json'da anahtar sütun 'playerName' ise, 'label_text' olarak yeniden adlandır
    if 'playerName' in player_events_json.columns:
        player_events_json['playerName'] = player_events_json['playerName'].apply(normalize_name)
        player_events_json = player_events_json.rename(columns={'playerName': 'label_text'})
    else:
        # Eğer zaten label_text varsa, normalize et
        player_events_json['label_text'] = player_events_json['label_text'].apply(normalize_name)
    # Merge işlemi
    merged_players = player_events_xml_cleaned.merge(player_events_json, on='label_text', how='outer', suffixes=('_xml', '_json'))
    merged_players.to_csv('player_events_merged.csv', index=False)

    # --- POZİSYON EKLEME ---
    # JSON'lardan oyuncu pozisyonlarını topla
    json_folder = './docs/json'
    player_positions = {}
    player_positions = {}
    player_teams = {}
    for fname in os.listdir(json_folder):
        if fname.endswith('.json'):
            with open(os.path.join(json_folder, fname), 'r', encoding='utf-8') as f:
                data = json.load(f)
            if 'players' in data:
                for p in data['players']:
                    norm_name = normalize_name(p['playerName'])
                    player_positions[norm_name] = p.get('positionName', '')
                    player_teams[norm_name] = p.get('teamName', '')
    # Pozisyon ve takım adını merged tabloya ekle
    merged_players['positionName'] = merged_players['label_text'].apply(lambda name: player_positions.get(str(name).strip(), ''))
    merged_players['teamName'] = merged_players['label_text'].apply(lambda name: player_teams.get(str(name).strip(), ''))
    merged_players.to_csv('player_events_merged.csv', index=False)
    print("Pozisyon ve takım bilgileri eklenmiş dosya kaydedildi: player_events_merged.csv")


# Takım için de benzer şekilde
if not team_events_xml.empty and not team_events_json.empty:
    merged_teams = team_events_xml.merge(team_events_json, left_index=True, right_index=True, how='outer', suffixes=('_xml', '_json'))
    merged_teams.to_csv('team_events_merged.csv')

# PLAYER EVENTS CSV TEMİZLEME İŞLEMİ
import re
import pandas as pd
import os

def normalize_name(name):
    name = str(name).strip()
    # Eğer zaten 'X. Soyad' formatında ise dokunma
    if re.match(r'^[A-Z]\.[ ]?\S+', name):
        return name
    parts = name.split()
    if len(parts) == 2:
        return f"{parts[0][0]}. {parts[1]}"
    return name  # Format dışı ise dokunma

def normalize_name(name):
    name = str(name).strip()
    # Eğer zaten 'X. Soyad' formatında ise dokunma
    if re.match(r'^[A-Z]\.[ ]?\S+', name):
        return name
    parts = name.split()
    if len(parts) == 2:
        return f"{parts[0][0]}. {parts[1]}"
    return name  # Format dışı ise dokunma

def clean_player_events_csv(input_csv, output_csv):
    if not os.path.exists(input_csv):
        print(f"Dosya bulunamadı: {input_csv}")
        return
    df = pd.read_csv(input_csv)
    # 1. Forma numarasını kaldır
    df['label_text'] = df['label_text'].astype(str).str.replace(r'^\s*\d+\s*-\s*', '', regex=True)
    # 2. Sütun adlarında takım ismini kaldır
    new_columns = []
    for col in df.columns:
        if '-' in col:
            new_col = col.split('-', 1)[1].strip()
            new_columns.append(new_col)
        else:
            new_columns.append(col)
    df.columns = new_columns
    # 3. Oyuncu isimlerini normalize et
    df['label_text'] = df['label_text'].apply(normalize_name)
    df.to_csv(output_csv, index=False)
    print(f"Temizlenmiş dosya kaydedildi: {output_csv}")


# --- Maç başı ortalama hesaplama fonksiyonu ---

if __name__ == "__main__":
    print("Tüm event pivot ve merge dosyaları oluşturuldu.")
    # Maç başı ortalama hesapla
