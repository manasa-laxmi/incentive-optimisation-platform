"""Builds the customer table and splits it into training, validation and test groups."""
import json

import duckdb
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split

from targeting.data import RAW, ROOT, download

TABLE = ROOT / "data" / "customers.parquet"
NOT_FEATURES = ["client_id", "offered", "bought", "split"]
SEED = 7


def build(save=True):
    db = duckdb.connect()
    db.execute("set memory_limit = '5GB'")
    db.execute(f"create table people as select * from read_csv('{RAW}/uplift_train.csv.gz', types = {{'client_id': 'varchar'}})")
    db.execute(f"create table clients as select * from read_csv('{RAW}/clients.csv.gz', types = {{'client_id': 'varchar'}})")
    db.execute(f"set variable purchases = '{RAW}/purchases.csv.gz'")
    db.execute((ROOT / "targeting" / "features.sql").read_text())
    df = db.sql("select * from features").df()
    df[feature_names(df)] = df[feature_names(df)].astype(float)
    lines, cutoff = db.sql("select (select count(*) from receipts), (select t from cutoff)").fetchall()[0]

    # 60% to learn from, 20% to choose between models, 20% kept closed until the end.
    # Every part keeps the same share of offered customers and buyers.
    group = df.offered.astype(str) + df.bought.astype(str)
    rest, test = train_test_split(df.index, test_size=0.2, stratify=group, random_state=SEED)
    train, valid = train_test_split(rest, test_size=0.25, stratify=group[rest], random_state=SEED)
    df["split"] = "train"
    df.loc[valid, "split"], df.loc[test, "split"] = "valid", "test"
    if save:
        df.to_parquet(TABLE, index=False)
    return df, {"customers": len(df), "receipts": lines, "cutoff": str(cutoff), "features": len(feature_names(df)), "split": df.split.value_counts().to_dict()}


def feature_names(df):
    return [c for c in df.columns if c not in NOT_FEATURES]


def folds(df, parts=5):
    """The same five-way division for every model, so all are scored on the same customers."""
    return StratifiedKFold(parts, shuffle=True, random_state=SEED).split(df, 2 * df.offered + df.bought)


def load(*splits):
    df = pd.read_parquet(TABLE)
    return df[df.split.isin(splits)].reset_index(drop=True) if splits else df


if __name__ == "__main__":
    download()
    df, about = build()
    print(json.dumps(about, indent=1))
