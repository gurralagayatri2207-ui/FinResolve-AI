"""Reproducible BANKING77 training, evaluation, and taxonomy provenance."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
import re

ROOT=Path(__file__).resolve().parent.parent/"data"
DATASET="https://huggingface.co/datasets/PolyAI/banking77"
REVISION="8eed2b348ec07d40ffbe91dcc4718e2f0f977714"
SIZE=512
GROUPS={
 "card_dispute":{"card_payment_not_recognised","cash_withdrawal_not_recognised","direct_debit_payment_not_recognised","transaction_charged_twice","compromised_card","lost_or_stolen_card"},
 "transfer":{"balance_not_updated_after_bank_transfer","beneficiary_not_allowed","cancel_transfer","declined_transfer","failed_transfer","pending_transfer","receiving_money","transfer_into_account","transfer_not_received_by_recipient","transfer_timing"},
 "fee_refund":{"card_payment_fee_charged","cash_withdrawal_charge","exchange_charge","extra_charge_on_statement","Refund_not_showing_up","request_refund","top_up_by_bank_transfer_charge","top_up_by_card_charge","transfer_fee_charged"},
 "account_access":{"passcode_forgotten","pin_blocked","lost_or_stolen_phone"},
 "card_delivery":{"card_arrival","card_delivery_estimate","order_physical_card"}
}
def coarse(label):
    return next((k for k,labels in GROUPS.items() if label in labels),"general")

def features(text):
    words=re.findall(r"[a-z]+",text.lower())
    grams=words+[a+"_"+b for a,b in zip(words,words[1:])]
    return Counter(int(hashlib.blake2b(w.encode(),digest_size=8).hexdigest(),16)%SIZE for w in grams)

def predict(text, model):
    f=features(text)
    scores={}
    for label,row in model["classes"].items():
        denominator=sum(row["counts"])+SIZE
        scores[label]=math.log(row["n"]/model["train_rows"])+sum(n*math.log((row["counts"][i]+1)/denominator) for i,n in f.items())
    best=max(scores,key=scores.get)
    maxscore=scores[best]
    posterior=1/sum(math.exp(v-maxscore) for v in scores.values())
    return best,round(posterior,4)

def read_parquet(path):
    import pyarrow.parquet as pq
    table=pq.read_table(path)
    labels=json.loads(table.schema.metadata[b"huggingface"])["info"]["features"]["label"]["names"]
    return [(r["text"],labels[r["label"]]) for r in table.to_pylist()]

def train(train_path,test_path,output=ROOT):
    train_rows=read_parquet(train_path)
    test_rows=read_parquet(test_path)
    classes={}
    taxonomy=Counter()
    for text,label in train_rows:
        taxonomy[label]+=1
        row=classes.setdefault(coarse(label),{"n":0,"counts":[0]*SIZE})
        row["n"]+=1
        for i,n in features(text).items(): row["counts"][i]+=n
    model={"source":DATASET,"revision":REVISION,"train_rows":len(train_rows),"classes":classes}
    matrix=Counter()
    for text,label in test_rows:
        pred,_=predict(text,model)
        matrix[(coarse(label),pred)]+=1
    n=len(test_rows)
    labels=sorted(classes)
    f1=[]
    for l in labels:
        tp=matrix[l,l]; fp=sum(matrix[k,l] for k in labels if k!=l); fn=sum(matrix[l,k] for k in labels if k!=l)
        f1.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    result={"source":DATASET,"revision":REVISION,"license":"CC BY 4.0","train_rows":len(train_rows),"test_rows":n,"original_labels":len(taxonomy),"mapped_labels":labels,"accuracy":round(sum(matrix[l,l] for l in labels)/n,4),"macro_f1":round(sum(f1)/len(f1),4),"confusion_matrix":{l:{k:matrix[l,k] for k in labels} for l in labels},"hashes":{"train_sha256":hashlib.sha256(Path(train_path).read_bytes()).hexdigest(),"test_sha256":hashlib.sha256(Path(test_path).read_bytes()).hexdigest()},"taxonomy_counts":dict(sorted(taxonomy.items())),"note":"Original 77 labels collapsed into six supported routing categories; model is advisory only."}
    output.mkdir(parents=True,exist_ok=True)
    (output/"banking77_model.json").write_text(json.dumps(model,separators=(",",":"))+"\n")
    (output/"banking77_metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("confusion_matrix","taxonomy_counts")},indent=2))
    return result

def advisory(text):
    path=ROOT/"banking77_model.json"
    if not path.exists(): return {"status":"unavailable"}
    label,score=predict(text,json.loads(path.read_text()))
    return {"status":"shadow","category":label,"uncalibrated_score":score}

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("train")
    parser.add_argument("test")
    args=parser.parse_args()
    train(args.train,args.test)
