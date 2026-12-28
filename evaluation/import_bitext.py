"""Take a small, fixed sample from the Bitext customer support dataset.

Usage: python evaluation/import_bitext.py <downloaded csv>
Dataset: https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset
"""
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

# Only the Bitext topics that clearly match one of this app's categories.
CATEGORY = {
    "recover_password": "login",
    "payment_issue": "payment", "get_refund": "payment", "track_refund": "payment", "get_invoice": "payment",
    "delivery_period": "question", "delivery_options": "question", "contact_human_agent": "question",
    "newsletter_subscription": "question",
}
PER_TOPIC = 24

texts = defaultdict(set)
with open(sys.argv[1], encoding="utf-8", newline="") as file:
    for row in csv.DictReader(file):
        if row["intent"] in CATEGORY and "{{" not in row["instruction"]:
            texts[row["intent"]].add(row["instruction"].strip())

pick = random.Random(1)
tickets = [{"subject": text, "description": "", "category": CATEGORY[topic], "topic": topic}
           for topic in CATEGORY for text in pick.sample(sorted(texts[topic]), PER_TOPIC)]
Path(__file__).with_name("bitext_tickets.json").write_text(json.dumps(tickets, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"Wrote {len(tickets)} tickets")
