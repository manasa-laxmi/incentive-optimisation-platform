"""The second experiment: 64,000 customers of a clothing shop, sent one of two e-mails or none at random (Hillstrom, 2008)."""
import hashlib
import urllib.request

import pandas as pd
from sklearn.model_selection import train_test_split

from targeting.build import ROOT, SEED

FILE = ROOT / "data" / "emails" / "hillstrom.csv"
SOURCE = "https://raw.githubusercontent.com/W-Tran/uplift-modelling/master/data/hillstrom/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv"
SHA = "0e5893329d8b93cefecc571777672028290ab69865718020c78c7284f291aece"    # as published by the libuplift library
CHOICES = ["No E-Mail", "Mens E-Mail", "Womens E-Mail"]
FEATURES = ["recency", "history", "mens", "womens", "newbie", "suburban", "urban", "by_phone", "by_web"]


def load_emails(part):
    """part is 'learn' (70%) or 'test' (30%, kept aside until SECOND_TEST_PLAN.md was written)."""
    if not FILE.exists():
        FILE.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(SOURCE, FILE)
    # This copy has plain line endings. With the original Windows ones it matches the published code exactly.
    original = FILE.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    assert hashlib.sha256(original).hexdigest() == SHA, "The e-mail file is damaged. Delete data/emails and try again."
    raw = pd.read_csv(FILE)
    df = raw[["recency", "history", "mens", "womens", "newbie", "visit", "conversion", "spend"]].astype(float)
    df["suburban"], df["urban"] = (raw.zip_code == "Surburban").astype(float), (raw.zip_code == "Urban").astype(float)
    df["by_phone"], df["by_web"] = raw.channel.isin(["Phone", "Multichannel"]).astype(float), raw.channel.isin(["Web", "Multichannel"]).astype(float)
    df["choice"] = raw.segment.map({c: i for i, c in enumerate(CHOICES)})
    df.insert(0, "client_id", range(len(df)))
    learn, test = train_test_split(df.index, test_size=0.3, stratify=df.choice.astype(str) + df.visit.astype(str), random_state=SEED)
    return df.loc[sorted(learn if part == "learn" else test)].reset_index(drop=True)


def against_none(df, choice):
    """One e-mail against no e-mail, in the same shape as the grocery data. The group sizes are again about half and half."""
    d = df[df.choice.isin([0, choice])].reset_index(drop=True)
    return d[["client_id", *FEATURES]].assign(offered=(d.choice == choice).astype(int), bought=d.visit.astype(int))
