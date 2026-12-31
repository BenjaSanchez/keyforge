import numpy as np
import pandas as pd


SETS = {
    "CotA": "firebrick",  # Call of the Archons
    "AoA": "mediumblue",  # Age of Ascension
    "WC": "darkviolet",  # Worlds Collide
    "MM": "black",  # Mass Mutation
    "DT": "deepskyblue",  # Dark Tidings
    "WoE": "olivedrab",  # Winds of Exchange
    "GR": "red",  # Grim Reminders
    "AS": "gold",  # Aember Skies
    "PV": "purple",  # Prophetic Visions
    "DM": "darkorange",  # Draconian Measures
}

HOUSES = {
    "brobnar": "darkorange",
    "dis": "magenta",
    "logos": "deepskyblue",
    "mars": "yellowgreen",
    "sanctum": "mediumblue",
    "shadows": "grey",
    "untamed": "darkgreen",
    "star alliance": "gold",
    "saurian": "aquamarine",
    "unfathomable": "blueviolet",
    "ekwidon": "red",
    "geistoid": "black",
    "skyborn": "lightsteelblue",
    "redemption": "silver",
    "ouboros": "darkred",
}


def deck_df(path="data/decks.csv"):
    """Dataframe with all deck information"""
    deck_df = pd.read_csv(path, index_col=0)
    deck_df["entry_date"] = pd.to_datetime(deck_df["entry_date"])
    return deck_df


def match_df(path="data/matches.csv"):
    """Dataframe with all matches' information"""
    match_df = pd.read_csv(path)
    match_df["date"] = pd.to_datetime(match_df["date"])

    # Add new columns to match df:
    for idx in match_df.index:
        cumulative_matches = idx + 1
        match_df.loc[idx, "cumulative_matches"] = int(cumulative_matches)
    
    return match_df


def completion_df(match_df, deck_df):
    """Build cumulative completion points, including deck purchases."""
    entry_dates = deck_df["entry_date"]
    completion_df = match_df[["date", "cumulative_matches"]].groupby("date", as_index=False)["cumulative_matches"].max()
    completion_df["number_decks"] = completion_df["date"].apply(lambda date: sum(entry_dates <= date))

    match_dates = match_df["date"]
    for purchase_date in sorted(entry_dates.unique()):
        num_matches_before = sum(match_dates < purchase_date)
        num_matches_after = sum(match_dates <= purchase_date)
        purchased_before = sum(entry_dates < purchase_date)
        purchased_after = sum(entry_dates <= purchase_date)
        completion_df = completion_df[completion_df["date"] != purchase_date]
        purchase_rows = pd.DataFrame([[purchase_date, num_matches_after, purchased_after]], columns=["date", "cumulative_matches", "number_decks"])
        if purchased_before != 0:
            purchase_rows.loc[1] = [purchase_date, num_matches_before, purchased_before]
        completion_df = pd.concat([completion_df, purchase_rows], ignore_index=True)
    completion_df["possible_matches"] = completion_df["number_decks"] * (completion_df["number_decks"] - 1) / 2
    completion_df["perc_completion"] = np.where(completion_df["possible_matches"] > 0, (completion_df["cumulative_matches"] / completion_df["possible_matches"] * 100).round(1), 0)
    completion_df = completion_df.sort_values(["date", "perc_completion"], ascending=[True, False], kind="stable", ignore_index=True)

    return completion_df


def set_house_df(deck_df):
    """Dataframe counting houses per set"""
    set_house_df = pd.DataFrame(0, index=SETS.keys(), columns=HOUSES.keys())

    for _, row in deck_df.iterrows():
        for house in (row["house1"], row["house2"], row["house3"]):
            set_house_df.loc[row["set"], house] += 1
    
    return set_house_df


def match_hm(deck_df, match_df):
    """Dataframe with match results as a 1v1 grid"""
    match_hm = pd.DataFrame(index=deck_df.index, columns=deck_df.index)

    for _, row in match_df.iterrows():
        match_hm.loc[row["id1"], row["id2"]] = row["k1"]
        match_hm.loc[row["id2"], row["id1"]] = row["k2"]
    match_hm.fillna(-1, inplace=True)
    
    return match_hm


def compute_stats(source_df, idx):
    """Compute statistics for specific deck/group as dictionary"""
    stats = {}
    if idx in source_df.index:
        # Calculate stats (for deck_df):
        stats["plays"] = sum(source_df.loc[idx,:] > -1)
        stats["wins"] = sum(source_df.loc[idx,:] == 3)
        stats["keys_forged"] = sum(source_df.loc[idx, source_df.loc[idx,:] > -1])
        keys_lost = sum(source_df.loc[source_df.loc[:,idx] > -1, idx])
        stats["key_diff"] = stats["keys_forged"] - keys_lost
    else:
        # Compute aggregated stats (for group_df):
        stats["plays"] = sum(source_df["plays"])
        stats["wins"] = sum(source_df["wins"])
        stats["keys_forged"] = sum(source_df["keys_forged"])
        stats["key_diff"] = sum(source_df["key_diff"])

    if stats["plays"] > 0:
        stats["win_rate"] = round(stats["wins"] / stats["plays"] * 100, 1)
        stats["avg_keys_forged"] = round(stats["keys_forged"] / stats["plays"], 1)
        stats["avg_key_diff"] = round(stats["key_diff"] / stats["plays"], 1)

    return stats


def add_deck_stats(deck_df, match_hm):
    """Add statistics to deck dataframe"""
    for idx in deck_df.index:
        for key, value in compute_stats(match_hm, idx).items():
            deck_df.loc[idx, key] = value


def group_df(deck_df, group):
    """Dataframe with group (house or set) statistics"""
    group_df = pd.DataFrame(index=SETS.keys() if group=="set" else HOUSES.keys())

    for idx in group_df.index:
        # Find decks from group:
        if group == "set":
            decks_from_group = deck_df["set"] == idx
        elif group == "house":
            decks_from_group = sum([deck_df[f"house{i}"] == idx for i in [1,2,3]]) == 1
        else:
            raise TypeError("Group should be set or house.")
        
        # Count number of decks from group:
        group_df.loc[idx, "decks"] = sum(decks_from_group)

        # Add aggregated statistics:
        for key, value in compute_stats(deck_df.loc[decks_from_group, :], idx).items():
            group_df.loc[idx, key] = value

        # Compute average deck performance stats:
        group_df.loc[idx, "avg_deck_sas"] = round(np.mean(deck_df.loc[decks_from_group, "SAS"]), 1)
        group_df.loc[idx, "avg_deck_win_rate"] = round(np.mean(deck_df.loc[decks_from_group, "win_rate"]), 1)
        group_df.loc[idx, "std_deck_win_rate"] = round(np.std(deck_df.loc[decks_from_group, "win_rate"]), 1)
        
    return group_df


def group_hms(group_df, deck_df, match_hm, group):
    """Dataframes with number of plays and win rate per group (house or set) against each other"""
    group_plays_hm = pd.DataFrame(0, index=group_df.index, columns=group_df.index)
    group_wins_hm = pd.DataFrame(0, index=group_df.index, columns=group_df.index)
    for group_1 in group_df.index:
        for group_2 in group_df.index:

            if group == "set":
                decks_1 = deck_df.index[deck_df["set"] == group_1]
                decks_2 = deck_df.index[deck_df["set"] == group_2]
            elif group == "house":
                decks_1 = deck_df.index[sum([deck_df[f"house{i}"] == group_1 for i in [1,2,3]]) == 1]
                decks_2 = deck_df.index[sum([deck_df[f"house{i}"] == group_2 for i in [1,2,3]]) == 1]
            else:
                raise TypeError("Group should be set or house.")
            
            plays = (match_hm.loc[decks_1, decks_2] > -1).sum().sum()
            wins = (match_hm.loc[decks_1, decks_2] == 3).sum().sum()
            win_rate = round(wins/plays*100) if plays > 0 else -1
            group_plays_hm.loc[group_1, group_2] = plays
            group_wins_hm.loc[group_1, group_2] = win_rate
    
    return (group_plays_hm, group_wins_hm)
