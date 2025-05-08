import glob
import xml.etree.ElementTree as ET
import pandas as pd

def parse_full_match_events(xml_dir="docs/xml"):
    """
    Belirtilen klasördeki *full match* XML dosyalarını okur.
    Her olay için hem orijinal tabloyu hem de event_type + Player birleşik tabloyu döndürür.
    Returns:
        df: Orijinal olaylar tablosu
        merged: Her olayda event_type ve Player bilgisini birleştiren tablo
    """
    xml_files = glob.glob(f"{xml_dir}/*full match*.xml")
    all_events = []

    for file in xml_files:
        try:
            tree = ET.parse(file)
            root = tree.getroot()
            for instance in root.findall(".//instance"):
                event = {}
                event['file'] = file
                event['id'] = instance.findtext("ID")
                event['start'] = float(instance.findtext("start"))
                event['end'] = float(instance.findtext("end"))
                event['code'] = instance.findtext("code")
                # Label varsa ekle
                label = instance.find("label")
                if label is not None:
                    event['label_group'] = label.findtext("group")
                    event['label_text'] = label.findtext("text")
                else:
                    event['label_group'] = None
                    event['label_text'] = None
                all_events.append(event)
        except Exception as e:
            print(f"Skipped file (parse error): {file} -> {e}")

    df = pd.DataFrame(all_events)
    # Eksik anahtar sütunları ekle
    for col in ["file", "start", "end", "id", "code", "label_group", "label_text"]:
        if col not in df.columns:
            df[col] = None
    df = df.sort_values(by=["file", "start"]).reset_index(drop=True)

    # Add readable minute:second columns
    def seconds_to_minsec(seconds):
        if pd.isnull(seconds):
            return None
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}:{secs:02d}"
    df['start_minsec'] = df['start'].apply(seconds_to_minsec)
    df['end_minsec'] = df['end'].apply(seconds_to_minsec)

    # Extract team info from code
    def extract_team_from_code(code):
        if code is None:
            return None
        # Takım isimlerini güncel ve açık şekilde eşleştir
        if "University of North Carolina Wilmington" in code:
            return "UNCW"
        elif "American University" in code:
            return "American University"
        elif "Drexel University" in code:
            return "Drexel"
        # Diğer takımlar için benzer şekilde ekle
        return None
    df['team'] = df['code'].apply(extract_team_from_code)

    # Event_type ve Player'ı aynı olayda birleştir
    event_rows = df[df['label_group'] == "event_type"]
    player_rows = df[df['label_group'] == "Player"]
    merged = pd.merge(
        event_rows,
        player_rows,
        on=["file", "start", "end", "id"],
        suffixes=('_event', '_player'),
        how="outer"
    )
    # start_minsec ve end_minsec merge tablosuna da ekle
    merged['start_minsec'] = merged['start'].apply(seconds_to_minsec)
    merged['end_minsec'] = merged['end'].apply(seconds_to_minsec)
    # team_event sütunu (event tarafındaki team)
    if 'team_event' not in merged.columns:
        merged['team_event'] = merged['team_event'] if 'team_event' in merged.columns else merged['team']
    return df, merged

if __name__ == "__main__":
    # Fonksiyonu test et
    df, merged = parse_full_match_events()
    print("--- ORİJİNAL OLAYLAR ---")
    print(df.head(20))
    print("\n--- EVENT + PLAYER BİRLEŞİK TABLO ---")
    print(merged.head(20))
    # Streamlit ile kullanmak için örnek:
    # import streamlit as st
    # st.dataframe(merged)
