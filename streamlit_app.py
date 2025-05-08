import streamlit as st
import pandas as pd
from similarity_tools import most_similar_team, player_similarity
from ideal11_tools import ideal_11, get_all_positions_from_json
import matplotlib.pyplot as plt
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import os

# Basit şifre koruması

def check_password():
    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False

    if not st.session_state["password_correct"]:
        password = st.text_input("Password:", type="password", key="password")
        if st.button("Login"):
            if password == "N3&@MyXPRv+uQ3r^":
                st.session_state["password_correct"] = True
                st.rerun()  # Tek tıklamada ana ekran
            else:
                st.error("Incorrect password!")
        st.stop()

check_password()

col1, col2 = st.columns([1, 4])
with col1:
    st.image("logo.png", width=120)
with col2:
    st.markdown("""
        <h1 style='color: #009966; font-size: 3em; font-weight: bold; margin-top: 0.5em; margin-bottom: 0.5em;'>
            Football Team & Player Similarity Analysis
        </h1>
    """, unsafe_allow_html=True)


# Tabs
similarity_tab, ideal11_tab, montecarlo_tab = st.tabs(["Similarity Analysis", "Ideal 11", "Monte Carlo Match Simulation"])

with similarity_tab:
    st.header("Team Similarity")
    selected_team = "University of North Carolina Wilmington"
    try:
        similar_team, score = most_similar_team(selected_team)
        # Cosine similarity -1 (farklı) ile +1 (aynı) arasında, bunu 0-100 aralığına çekelim
        similarity_percent = ((score + 1) / 2) * 100
        if similarity_percent < 0:
            similarity_percent = 0
        st.success(f"Your team is most similar to University of North Carolina Wilmington: {similar_team} (Similarity: {similarity_percent:.1f}%)")
    except Exception as e:
        st.error(f"Error: {e}")
    st.markdown("---")
    st.header("Player Similarity")
    player_df = pd.read_csv('player_events_merged.csv')
    players = player_df['label_text'].dropna().unique().tolist()
    selected_player = st.selectbox("Select a player for similarity analysis", players)
    if st.button("Run Player Similarity Analysis"):
        try:
            result = player_similarity(selected_player, top_n=10)
            top_players = result['top_similar_players']
            st.subheader(f"Top 10 players most similar to {selected_player}")
            top_df = pd.DataFrame(top_players)
            st.dataframe(top_df)
            st.subheader("Feature Importance Table")
            feat_df = pd.DataFrame(result['feature_importance'], columns=["Feature", "Importance Score"])
            st.dataframe(feat_df)
        except Exception as e:
            st.error(f"Error: {e}")

with ideal11_tab:
    st.header("University of North Carolina Wilmington Ideal 11, Substitutes, and Visual Lineup")
    if os.path.exists('player_events_merged.csv'):
        df = pd.read_csv('player_events_merged.csv')
        df = df[df['teamName'] == 'University of North Carolina Wilmington']
        if 'performance_score' not in df.columns:
            df['performance_score'] = df.select_dtypes(include='number').sum(axis=1)
        # Get all positions automatically
        all_positions = df['positionName'].dropna().unique().tolist()
        # Select top 2 CBs, then fill up to 11 with highest performance_score
        ideal11 = []
        used_indices = set()
        cb_candidates = df[df['positionName'] == 'CB'].sort_values(by='performance_score', ascending=False).head(2)
        for _, cb_row in cb_candidates.iterrows():
            ideal11.append(cb_row)
            used_indices.add(cb_row.name)
        remaining_needed = 11 - len(ideal11)
        others = df[(df['positionName'] != 'CB') & (~df.index.isin(used_indices))]
        top_others = others.sort_values(by='performance_score', ascending=False).head(remaining_needed)
        for _, row in top_others.iterrows():
            ideal11.append(row)
            used_indices.add(row.name)
        ideal11_df = pd.DataFrame(ideal11)
        # 3 substitutes: next highest performance_score
        substitutes = df[~df.index.isin(used_indices)].sort_values(by='performance_score', ascending=False).head(3)
        st.subheader("Ideal 11 Table")
        st.dataframe(ideal11_df[['label_text', 'positionName', 'teamName', 'performance_score']])
        st.subheader("Substitutes")
        st.dataframe(substitutes[['label_text', 'positionName', 'teamName', 'performance_score']])
        # --- Strengths & Weaknesses ---
        st.subheader("Team Strengths & Weaknesses")
        team_stats_path = 'team_events_merged.csv'
        selected_team_name = "University of North Carolina Wilmington"
        if os.path.exists(team_stats_path):
            team_df = pd.read_csv(team_stats_path)
            # Find the row for the selected team
            team_row = team_df[team_df['teamName'] == selected_team_name]
            if not team_row.empty:
                # Use only numeric columns
                num_cols = team_df.select_dtypes(include='number').columns.tolist()
                team_values = team_row[num_cols].iloc[0]
                # Eğer team_df'deki satırlar toplam ise, önce maç başına ortalamayı bul:
                # Her takımın maç sayısını bul
                match_counts = team_df.groupby('teamName').size()
                # Her takım için maç başına ortalama istatistikleri bul
                team_means = team_df.groupby('teamName')[num_cols].sum().div(match_counts, axis=0)
                # Tüm takımların maç başına ortalamasını bul
                means_all = team_means.mean()
                # Seçili takımın değerlerini de ortalama tablosundan al
                team_values = team_means.loc[selected_team_name]
                diff = team_values - means_all
                # Filtre: 'Possession: not_applicable' ve değeri 0 olanlar gösterilmesin
                filtered_diff = diff[(diff != 0) & (diff.index != 'Possession: not_applicable')]

                # Strengths: largest positive differences (sadece pozitif ve 0 olmayanlar)
                strengths = filtered_diff[filtered_diff > 0].sort_values(ascending=False).head(10)
                # Weaknesses: largest negative differences (sadece negatif ve 0 olmayanlar)
                weaknesses = filtered_diff[filtered_diff < 0].sort_values(ascending=True).head(10)

                st.markdown("**Top Strengths (relative to all teams):**")
                for feat, val in strengths.items():
                    st.markdown(f"- {feat}: +{val:.2f} vs avg")
                st.markdown("**Top Weaknesses (relative to all teams):**")
                for feat, val in weaknesses.items():
                    st.markdown(f"- {feat}: {val:.2f} vs avg")
            else:
                st.info(f"Team '{selected_team_name}' not found in team_events_merged.csv.")
        else:
            st.info("team_events_merged.csv not found. Cannot compute team-level strengths/weaknesses.")
        # Football field visualization
        st.subheader("Visual Lineup on Football Field")
        fig, ax = plt.subplots(figsize=(6, 9))
        plt.plot([0, 0, 100, 100, 0], [0, 130, 130, 0, 0], color="green")
        plt.xlim(0, 100)
        plt.ylim(0, 130)
        plt.axis('off')
        coords = {
            'GK': (50, 10),
            'LB': (20, 30), 'CB1': (40, 30), 'CB2': (60, 30), 'CB': (50, 20), 'RB': (80, 30),
            'LWB': (20, 55), 'RWB': (80, 55),
            'LM': (25, 60), 'CM': (50, 60), 'RM': (75, 60),
            'LW': (30, 100), 'LF': (40, 105), 'CF': (50, 105), 'RF': (60, 105), 'RW': (70, 100),
            'ST': (50, 110),
            'CAM': (50, 95), 'AMF': (50, 90), 'CMF': (50, 75), 'DMF': (50, 55), 'CDM': (50, 65)
        }
        from collections import Counter, defaultdict
        pos_counts = Counter(ideal11_df['positionName'])
        pos_indices = defaultdict(int)
        # Defense line special arrangement: LB, CB, CB, RB
        defense_positions = ['LB', 'CB', 'CB', 'RB']
        defense_players = []
        defense_indices = []
        for i, row in ideal11_df.iterrows():
            if row['positionName'] in ['LB', 'CB', 'RB'] and len(defense_players) < 4:
                defense_players.append(row)
                defense_indices.append(i)
        if len(defense_players) == 4:
            defense_xs = [20, 40, 60, 80]
            defense_y = 30
            for i, row in enumerate(defense_players):
                name = row['label_text'] if 'label_text' in row else ''
                pos = row['positionName'] if 'positionName' in row else ''
                x, y = defense_xs[i], defense_y
                display = f"{name}\n({pos})" if name else f"({pos})"
                ax.text(x, y, display, ha='center', va='center', fontsize=10, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="black", lw=1))
            for idx, row in ideal11_df.drop(defense_indices).iterrows():
                name = row['label_text'] if 'label_text' in row else ''
                pos = row['positionName'] if 'positionName' in row else ''
                pos_key = pos
                if pos_key in coords:
                    base_x, base_y = coords[pos_key]
                elif pos in coords:
                    base_x, base_y = coords[pos]
                else:
                    base_x = 10 + (idx * 8) % 80
                    base_y = 60 + (idx * 5) % 60
                    st.warning(f"Pozisyon haritada yok: {pos_key}, rastgele yerleştirildi.")
                repeat = pos_counts[pos]
                order = pos_indices[pos]
                if repeat > 1:
                    spread = 15
                    x_offsets = [spread * (i - (repeat - 1) / 2) for i in range(repeat)]
                    x = base_x + x_offsets[order]
                    y = base_y
                else:
                    x, y = base_x, base_y
                pos_indices[pos] += 1
                display = f"{name}\n({pos})" if name else f"({pos})"
                ax.text(x, y, display, ha='center', va='center', fontsize=10, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="black", lw=1))
        else:
            for idx, row in ideal11_df.iterrows():
                name = row['label_text'] if 'label_text' in row else ''
                pos = row['positionName'] if 'positionName' in row else ''
                pos_key = pos
                if pos_key in coords:
                    base_x, base_y = coords[pos_key]
                elif pos in coords:
                    base_x, base_y = coords[pos]
                else:
                    base_x = 10 + (idx * 8) % 80
                    base_y = 60 + (idx * 5) % 60
                    st.warning(f"Pozisyon haritada yok: {pos_key}, rastgele yerleştirildi.")
                repeat = pos_counts[pos]
                order = pos_indices[pos]
                if repeat > 1:
                    spread = 15
                    x_offsets = [spread * (i - (repeat - 1) / 2) for i in range(repeat)]
                    x = base_x + x_offsets[order]
                    y = base_y
                else:
                    x, y = base_x, base_y
                pos_indices[pos] += 1
                display = f"{name}\n({pos})" if name else f"({pos})"
                ax.text(x, y, display, ha='center', va='center', fontsize=10, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="black", lw=1))
        st.pyplot(fig)
    else:
        st.warning("player_events_merged.csv not found.")

with montecarlo_tab:
    st.header("Monte Carlo Match Simulation")
    import numpy as np
    import pandas as pd
    team_stats_path = 'team_events_merged.csv'
    if not os.path.exists(team_stats_path):
        st.warning("team_events_merged.csv not found. Cannot run simulation.")
    else:
        team_df = pd.read_csv(team_stats_path)
        team_names = team_df['teamName'].dropna().unique().tolist()
        uncw_name = 'University of North Carolina Wilmington'
        if uncw_name not in team_names or len(team_names) < 2:
            st.warning("UNCW veya rakip takım bulunamadı!")
        else:
            st.markdown("### Home Team (fixed): **University of North Carolina Wilmington**")
            # Takım olmayan isimleri filtrele (ör: Pass (Successful): Pre gibi istatistik isimleri)
            exclude_fake_teams = [name for name in team_names if 
                any(x in name.lower() for x in ['pass', 'shot', 'cross', 'penetration', 'key', 'defensive', 'interception', 'clearance', 'duel', 'gk save', 'block']) or ':' in name]
            real_team_names = [name for name in team_names if name not in exclude_fake_teams]
            opponent_team = st.selectbox("Select opponent team", [name for name in real_team_names if name != uncw_name])
            numeric_cols = team_df.select_dtypes(include='number').columns.tolist()
            # Dinamik olarak attack/defense kolonlarını öner
            attack_suggestions = [col for col in numeric_cols if any(x in col.lower() for x in ['pass', 'shot', 'cross', 'penetration', 'key'])]
            defense_suggestions = [col for col in numeric_cols if any(x in col.lower() for x in ['defensive', 'interception', 'clearance', 'duel', 'gk save', 'block'])]
            st.markdown('#### Attack & Defense Stat Selection')
            attack_stats = st.multiselect('Attack stats (sum)', options=numeric_cols, default=attack_suggestions)
            defense_stats = st.multiselect('Defense stats (sum)', options=numeric_cols, default=defense_suggestions)
            # UNCW stats
            uncw_row = team_df[team_df['teamName'] == uncw_name]
            opp_row = team_df[team_df['teamName'] == opponent_team]
            uncw_avg_shots = uncw_row['Shots'].mean() if 'Shots' in numeric_cols else None
            uncw_avg_goals = uncw_row['Goals'].mean() if 'Goals' in numeric_cols else None
            opp_avg_shots = opp_row['Shots'].mean() if 'Shots' in numeric_cols else None
            opp_avg_goals = opp_row['Goals'].mean() if 'Goals' in numeric_cols else None
            # Attack/defense skorları
            def get_stat_sum(row, stat_list):
                return sum([row[stat] for stat in stat_list if stat in row and not pd.isnull(row[stat])])
            uncw_attack = get_stat_sum(uncw_row.iloc[0], attack_stats)
            uncw_defense = get_stat_sum(uncw_row.iloc[0], defense_stats)
            opp_attack = get_stat_sum(opp_row.iloc[0], attack_stats)
            opp_defense = get_stat_sum(opp_row.iloc[0], defense_stats)
            avg_attack = (uncw_attack + opp_attack) / 2 if (uncw_attack + opp_attack) > 0 else 1
            avg_defense = (uncw_defense + opp_defense) / 2 if (uncw_defense + opp_defense) > 0 else 1
            # --- Takım bazlı Attack & Defense Line Chart ---
            attack_scores = []
            defense_scores = []
            for tname in real_team_names:
                trow = team_df[team_df['teamName'] == tname]
                if not trow.empty:
                    attack_scores.append(get_stat_sum(trow.iloc[0], attack_stats))
                    defense_scores.append(get_stat_sum(trow.iloc[0], defense_stats))
                else:
                    attack_scores.append(0)
                    defense_scores.append(0)
            line_fig = go.Figure()
            line_fig.add_trace(go.Scatter(x=real_team_names, y=attack_scores, mode='lines+markers', name='Attack', line=dict(color='#00b4d8')))
            line_fig.add_trace(go.Scatter(x=real_team_names, y=defense_scores, mode='lines+markers', name='Defense', line=dict(color='#ffb81c')))
            line_fig.update_layout(title='Team Attack & Defense Scores', xaxis_title='Team', yaxis_title='Score', template='plotly_dark', height=350)
            st.plotly_chart(line_fig, use_container_width=True)
            st.markdown("<hr>", unsafe_allow_html=True)
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("### Home")
                st.metric("Attack score", f"{uncw_attack:.1f}", f"rel. avg: {uncw_attack/avg_attack:.2f}")
                st.metric("Defense score", f"{uncw_defense:.1f}", f"rel. avg: {uncw_defense/avg_defense:.2f}")

                uncw_shots = st.number_input("UNCW shots per match", value=float(uncw_avg_shots) if uncw_avg_shots is not None else 10.0, min_value=1.0, max_value=50.0, step=1.0, key="uncw_shots")
                uncw_xg = st.slider("UNCW xG (goal probability per shot)", min_value=0.01, max_value=0.5, value=0.15, step=0.01, key="uncw_xg")
            with col2:
                st.markdown("### Away")
                st.metric("Attack score", f"{opp_attack:.1f}", f"rel. avg: {opp_attack/avg_attack:.2f}")
                st.metric("Defense score", f"{opp_defense:.1f}", f"rel. avg: {opp_defense/avg_defense:.2f}")

                opp_shots = st.number_input("Opponent shots per match", value=float(opp_avg_shots) if opp_avg_shots is not None else 10.0, min_value=1.0, max_value=50.0, step=1.0, key="opp_shots")
                opp_xg = st.slider("Opponent xG (goal probability per shot)", min_value=0.01, max_value=0.5, value=0.15, step=0.01, key="opp_xg")
            n_sim = st.number_input("Number of Monte Carlo simulations", value=1000, min_value=100, max_value=10000, step=100)
            st.markdown("<hr>", unsafe_allow_html=True)
            if st.button("Run Monte Carlo Simulation"):
                uncw_goals = []
                opp_goals = []
                uncw_win = 0
                opp_win = 0
                draw = 0
                # xG'yi attack/defense skorlarıyla modifiye et
                mod_xg_uncw = uncw_xg * (uncw_attack/avg_attack) / (opp_defense/avg_defense + 1e-6)
                mod_xg_opp = opp_xg * (opp_attack/avg_attack) / (uncw_defense/avg_defense + 1e-6)
                # xG değerini 0.01-0.95 aralığında sınırla
                mod_xg_uncw = min(max(mod_xg_uncw, 0.01), 0.95)
                mod_xg_opp = min(max(mod_xg_opp, 0.01), 0.95)
                for _ in range(int(n_sim)):
                    uncw_g = sum([1 if np.random.rand() < mod_xg_uncw else 0 for _ in range(int(uncw_shots))])
                    opp_g = sum([1 if np.random.rand() < mod_xg_opp else 0 for _ in range(int(opp_shots))])
                    uncw_goals.append(uncw_g)
                    opp_goals.append(opp_g)
                    if uncw_g > opp_g:
                        uncw_win += 1
                    elif uncw_g < opp_g:
                        opp_win += 1
                    else:
                        draw += 1
                uncw_goals = np.array(uncw_goals)
                opp_goals = np.array(opp_goals)
                st.subheader(f"Simulated Goal Distribution: {uncw_name} vs {opponent_team}")
                st.write(f"Used xG (UNCW): {mod_xg_uncw:.3f}")
                st.write(f"Used xG (Opponent): {mod_xg_opp:.3f}")
                # --- Plotly Histogram for Both Teams ---
                fig = make_subplots(rows=1, cols=2, subplot_titles=(uncw_name, opponent_team))
                fig.add_trace(go.Histogram(x=uncw_goals, nbinsx=int(uncw_goals.max())+1, name=uncw_name, marker_color="#00b4d8", opacity=0.85), row=1, col=1)
                fig.add_trace(go.Histogram(x=opp_goals, nbinsx=int(opp_goals.max())+1, name=opponent_team, marker_color="#ffb81c", opacity=0.85), row=1, col=2)
                fig.update_layout(barmode='overlay', showlegend=False, height=400, width=950,
                                  xaxis_title="Goals Scored", yaxis_title="Frequency",
                                  xaxis2_title="Goals Scored", yaxis2_title="Frequency",
                                  template="plotly_dark")
                st.plotly_chart(fig, use_container_width=True)
                # --- Probability Table ---
                colA, colB = st.columns(2)
                with colA:
                    st.markdown(f"### Home")
                    st.write(f"Mean goals: {uncw_goals.mean():.2f}")
                    st.write(f"Probability of scoring 0 goals: {(np.mean(uncw_goals==0)):.2%}")
                    st.write(f"Probability of scoring 1 goals: {(np.mean(uncw_goals==1)):.2%}")
                    st.write(f"Probability of scoring 2 goals: {(np.mean(uncw_goals==2)):.2%}")
                    st.write(f"Probability of scoring 3+ goals: {(np.mean(uncw_goals>=3)):.2%}")
                with colB:
                    st.markdown(f"### Away")
                    st.write(f"Mean goals: {opp_goals.mean():.2f}")
                    st.write(f"Probability of scoring 0 goals: {(np.mean(opp_goals==0)):.2%}")
                    st.write(f"Probability of scoring 1 goals: {(np.mean(opp_goals==1)):.2%}")
                    st.write(f"Probability of scoring 2 goals: {(np.mean(opp_goals==2)):.2%}")
                    st.write(f"Probability of scoring 3+ goals: {(np.mean(opp_goals>=3)):.2%}")
                # --- Win/Draw/Loss Bar Chart ---
                st.markdown("---")
                st.markdown(f"### Win/Draw/Loss Probabilities (for {uncw_name}):")
                wdl_labels = ["Win", "Draw", "Loss"]
                wdl_vals = [uncw_win/n_sim, draw/n_sim, opp_win/n_sim]
                wdl_colors = ["#00b4d8", "#adb5bd", "#ffb81c"]
                wdl_fig = go.Figure(data=[go.Bar(x=wdl_labels, y=wdl_vals, marker_color=wdl_colors, text=[f"{v*100:.1f}%" for v in wdl_vals], textposition="auto")])
                wdl_fig.update_layout(yaxis_tickformat=".0%", template="plotly_dark", height=320, width=600,
                                     xaxis_title="Result", yaxis_title="Probability", showlegend=False)
                st.plotly_chart(wdl_fig, use_container_width=True)



st.markdown(":soccer: Prepared by: Your Team!")
