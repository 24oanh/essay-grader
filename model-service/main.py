import json
import os
import threading

import numpy as np
import torch
import torch.nn as nn
from fastapi import FastAPI, HTTPException
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from pydantic import BaseModel
from safetensors.torch import load_file
from transformers import AutoModel, AutoTokenizer
from huggingface_hub import snapshot_download

# ====== Cấu hình các mô hình có thể chọn (admin chọn ở giao diện) ======
# Có thể ghi đè bằng biến môi trường. Với deberta: chỉnh DEBERTA_REPO / DEBERTA_TAG cho đúng repo của bạn.
MODEL_CONFIGS = {
    "roberta-base": {
        "repo": os.environ.get("MODEL_REPO", "Oanhoanh/roberta-base"),
        "hf_name": "roberta-base",
        "tag": "roberta_base_aug_dec",
        "target_modules": ["query", "key", "value"],
    },
    "deberta-v3-large": {
        "repo": os.environ.get("DEBERTA_REPO", "Oanhoanh/deberta-large"),
        "hf_name": "microsoft/deberta-v3-large",
        "tag": os.environ.get("DEBERTA_TAG", "deberta_v3_large_syn_pair"),
        "target_modules": ["query_proj", "key_proj", "value_proj"],
        "kind": "pool",  # kiến trúc mean+attn pooling (khác roberta), xem notebook deberta
    },
}
DEFAULT_MODEL = "roberta-base"
N_FOLDS = 5
MAX_LEN = 512
LORA_R, LORA_ALPHA, LORA_DROPOUT = 16, 32, 0.1
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

CRIT = [
    "Intelligibility (Language)", "Complexity (Language)", "Accuracy (Language)", "Fluency (Language)",
    "Comprehensibility (Content)", "Logicality (Content)", "Sophistication (Content)", "Purposefulness (Content)",
    "Willingness (Attitude)", "Involvement (Attitude)",
]
HOL = "Holistic Score (/100)"

tokenizers = {}


class ConceptBottleneckAES(nn.Module):
    """Copy nguyên từ notebook: encoder (LoRA) -> 10 điểm tiêu chí -> điểm tổng."""

    def __init__(self, cfg):
        super().__init__()
        enc = AutoModel.from_pretrained(cfg["hf_name"])
        lcfg = LoraConfig(r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=LORA_DROPOUT,
                          target_modules=cfg["target_modules"])
        self.encoder = get_peft_model(enc, lcfg)
        h = enc.config.hidden_size
        self.drop = nn.Dropout(0.1)
        self.concept_head = nn.Linear(h, len(CRIT))
        self.holistic_head = nn.Linear(len(CRIT), 1)

    def forward(self, ids, mask):
        hs = self.encoder(input_ids=ids, attention_mask=mask).last_hidden_state
        m = mask.unsqueeze(-1).to(hs.dtype)
        pooled = (hs * m).sum(1) / m.sum(1).clamp(min=1)
        concepts = self.concept_head(self.drop(pooled).float())
        hol = self.holistic_head(concepts).squeeze(-1)
        return concepts, hol


def load_fold_model(cfg, base_dir, f):
    m = ConceptBottleneckAES(cfg)
    lora_path = os.path.join(base_dir, f"lora_{cfg['tag']}_fold{f}", "adapter_model.safetensors")
    set_peft_model_state_dict(m.encoder, load_file(lora_path))
    hd = torch.load(os.path.join(base_dir, f"heads_{cfg['tag']}_fold{f}.pt"), map_location="cpu")
    m.concept_head.load_state_dict(hd["concept_head"])
    m.holistic_head.load_state_dict(hd["holistic_head"])
    return m.to(DEVICE).eval()


def apply_cal(cal, f, concepts, hol):
    """concepts: mảng 10 phần tử (thang 0-10), hol: số (thang 0-100)."""
    if cal is None:
        return np.clip(concepts, 0, 10), float(np.clip(hol, 0, 100))
    c = cal.get(f"fold{f}") or cal.get(str(f))
    if c is None:
        raise KeyError(f"calibration.json thiếu fold {f} (các key hiện có: {list(cal)[:6]})")
    cc = np.array([np.clip(c[t][0] * concepts[k] + c[t][1], 0, 10) for k, t in enumerate(CRIT)])
    hc = float(np.clip(c[HOL][0] * hol + c[HOL][1], 0, 100))
    return cc, hc


# Nạp lười từng mô hình (lần đầu được dùng) rồi giữ trong bộ nhớ, không nạp lại mỗi request
LOADED = {}
_load_lock = threading.Lock()


def get_bundle(name):
    if name not in MODEL_CONFIGS:
        raise HTTPException(status_code=400, detail=f"Mô hình không hợp lệ: {name}")
    with _load_lock:
        if name not in LOADED:
            try:
                LOADED[name] = _load_bundle(name)
            except Exception as e:
                import traceback
                traceback.print_exc()
                raise HTTPException(status_code=500, detail=f"Không nạp được mô hình '{name}': {type(e).__name__}: {e}")
        return LOADED[name]


def _load_pool_bundle(name, cfg, base_dir, tok):
    """DeBERTa: encoder(LoRA) -> [mean-pool, attn-pool] -> head(2H->10) -> c = z*sd+mu; h = a*sum(c)+b.
    Dùng CHUNG một base model, mỗi fold là một adapter LoRA (tiết kiệm RAM so với nạp 5 bản)."""
    with open(os.path.join(base_dir, "calibration.json"), encoding="utf-8") as fp:
        cal = json.load(fp)
    lora = cal.get("lora", {})
    lcfg = LoraConfig(r=lora.get("r", LORA_R), lora_alpha=lora.get("alpha", LORA_ALPHA), lora_dropout=0.0,
                      target_modules=cfg["target_modules"])
    enc = AutoModel.from_pretrained(cfg["hf_name"])
    H = enc.config.hidden_size
    peft = get_peft_model(enc, lcfg, adapter_name="f0")
    for f in range(1, N_FOLDS):
        peft.add_adapter(f"f{f}", lcfg)

    heads = []
    for f in range(N_FOLDS):
        lora_path = os.path.join(base_dir, f"lora_{cfg['tag']}_fold{f}", "adapter_model.safetensors")
        set_peft_model_state_dict(peft, load_file(lora_path), adapter_name=f"f{f}")
        hd = torch.load(os.path.join(base_dir, f"heads_{cfg['tag']}_fold{f}.pt"), map_location="cpu")
        att = nn.Linear(H, 1)
        att.load_state_dict({"weight": hd["att.weight"], "bias": hd["att.bias"]})
        head = nn.Linear(2 * H, len(CRIT))
        head.load_state_dict({"weight": hd["head.weight"], "bias": hd["head.bias"]})
        fc = cal["folds"][str(f)]
        heads.append({
            "att": att.to(DEVICE).eval(), "head": head.to(DEVICE).eval(),
            "mu": hd["stat_mu"].float().to(DEVICE),
            "sd": hd["stat_sd"].float().to(DEVICE),
            "a": float(hd["stat_a"]), "b": float(hd["stat_b"]),
            "bias": np.append(np.array(fc["bias_c"], dtype=np.float64), float(fc["bias_h"])),
        })
    peft.to(DEVICE).eval()
    print(f"[{name}] Đã nạp {N_FOLDS} fold (1 base + {N_FOLDS} adapter) trên {DEVICE}, "
          f"stretch={'có' if cal.get('stretch') else 'không'}")
    return {"kind": "pool", "tokenizer": tok, "cal": cal, "peft": peft, "heads": heads,
            "lock": threading.Lock()}


def _load_pool_bundle(name, cfg, base_dir, tok):
    """DeBERTa: encoder(LoRA) -> [mean-pool, attn-pool] -> head(2H->10) -> c = z*sd+mu; h = a*sum(c)+b.
    Dùng CHUNG một base model, mỗi fold là một adapter LoRA (tiết kiệm RAM so với nạp 5 bản)."""
    with open(os.path.join(base_dir, "calibration.json"), encoding="utf-8") as fp:
        cal = json.load(fp)
    lora = cal.get("lora", {})
    lcfg = LoraConfig(r=lora.get("r", LORA_R), lora_alpha=lora.get("alpha", LORA_ALPHA), lora_dropout=0.0,
                      target_modules=cfg["target_modules"])
    enc = AutoModel.from_pretrained(cfg["hf_name"])
    H = enc.config.hidden_size
    peft = get_peft_model(enc, lcfg, adapter_name="f0")
    for f in range(1, N_FOLDS):
        peft.add_adapter(f"f{f}", lcfg)

    heads = []
    for f in range(N_FOLDS):
        lora_path = os.path.join(base_dir, f"lora_{cfg['tag']}_fold{f}", "adapter_model.safetensors")
        set_peft_model_state_dict(peft, load_file(lora_path), adapter_name=f"f{f}")
        hd = torch.load(os.path.join(base_dir, f"heads_{cfg['tag']}_fold{f}.pt"), map_location="cpu")
        att = nn.Linear(H, 1)
        att.load_state_dict({"weight": hd["att.weight"], "bias": hd["att.bias"]})
        head = nn.Linear(2 * H, len(CRIT))
        head.load_state_dict({"weight": hd["head.weight"], "bias": hd["head.bias"]})
        fc = cal["folds"][str(f)]
        heads.append({
            "att": att.to(DEVICE).eval(), "head": head.to(DEVICE).eval(),
            "mu": torch.tensor(hd["stat_mu"], dtype=torch.float32, device=DEVICE),
            "sd": torch.tensor(hd["stat_sd"], dtype=torch.float32, device=DEVICE),
            "a": float(hd["stat_a"]), "b": float(hd["stat_b"]),
            "bias": np.append(np.array(fc["bias_c"], dtype=np.float64), float(fc["bias_h"])),
        })
    peft.to(DEVICE).eval()
    print(f"[{name}] Đã nạp {N_FOLDS} fold (1 base + {N_FOLDS} adapter) trên {DEVICE}, "
          f"stretch={'có' if cal.get('stretch') else 'không'}")
    return {"kind": "pool", "tokenizer": tok, "cal": cal, "peft": peft, "heads": heads,
            "lock": threading.Lock()}


def _load_bundle(name):
    cfg = MODEL_CONFIGS[name]
    base_dir = snapshot_download(repo_id=cfg["repo"], token=os.environ.get("HF_TOKEN"))
    tok = AutoTokenizer.from_pretrained(os.path.join(base_dir, "tokenizer"))
    if cfg.get("kind") == "pool":
        return _load_pool_bundle(name, cfg, base_dir, tok)

    cal = None
    cal_path = os.path.join(base_dir, "calibration.json")
    if os.path.exists(cal_path):
        with open(cal_path, encoding="utf-8") as fp:
            cal = json.load(fp)
        print(f"[{name}] Đã nạp calibration.json")
    else:
        print(f"[{name}] CẢNH BÁO: không thấy calibration.json -> dùng điểm thô, chưa hiệu chỉnh.")

    models = [load_fold_model(cfg, base_dir, f) for f in range(N_FOLDS)]
    print(f"[{name}] Đã nạp {len(models)} fold trên {DEVICE}")
    return {"tokenizer": tok, "cal": cal, "models": models}


# Nạp sẵn mô hình mặc định khi khởi động
get_bundle(DEFAULT_MODEL)

app = FastAPI()


class EssayRequest(BaseModel):
    essay: str
    model: str | None = None


@torch.no_grad()
def score_pool(bundle, ids, mask):
    """Suy luận DeBERTa đúng như notebook: ensemble 5 fold (đã trừ bias) rồi áp hệ số stretch."""
    outs = []
    with bundle["lock"]:  # set_adapter là trạng thái chung -> không cho chạy song song
        for f, hd in enumerate(bundle["heads"]):
            bundle["peft"].set_adapter(f"f{f}")
            hs = bundle["peft"](input_ids=ids, attention_mask=mask).last_hidden_state.float()
            m = mask.unsqueeze(-1).float()
            mean = (hs * m).sum(1) / m.sum(1).clamp(min=1)
            sc = hd["att"](hs).squeeze(-1).masked_fill(mask == 0, -1e4)
            attn = (hs * torch.softmax(sc, -1).unsqueeze(-1)).sum(1)
            z = hd["head"](torch.cat([mean, attn], -1))
            c = z * hd["sd"] + hd["mu"]
            h = hd["a"] * c.sum(-1) + hd["b"]
            v = np.append(c[0].cpu().numpy(), float(h[0].cpu()))
            outs.append(v - hd["bias"])
    v = np.mean(outs, axis=0)
    stretch = bundle["cal"].get("stretch")
    if stretch:
        for j, t in enumerate(CRIT + [HOL]):
            if t in stretch:
                v[j] = stretch[t]["a"] * v[j] + stretch[t]["b"]
    return np.clip(v[:10], 0, 10), float(np.clip(v[10], 0, 100)), True


@torch.no_grad()
def score_essay(text, name):
    bundle = get_bundle(name)
    enc = bundle["tokenizer"](text, truncation=True, max_length=MAX_LEN, return_tensors="pt")
    ids, mask = enc["input_ids"].to(DEVICE), enc["attention_mask"].to(DEVICE)
    if bundle.get("kind") == "pool":
        return score_pool(bundle, ids, mask)

    all_c, all_h = [], []
    for f, model in enumerate(bundle["models"]):
        c, h = model(ids, mask)
        c = c[0].float().cpu().numpy() * 10.0      # về thang gốc 0-10
        h = float(h[0].float().cpu()) * 100.0       # về thang gốc 0-100
        cc, hc = apply_cal(bundle["cal"], f, c, h)
        all_c.append(cc)
        all_h.append(hc)

    return np.mean(all_c, axis=0), float(np.mean(all_h)), bundle["cal"] is not None


@app.get("/health")
def health():
    return {"status": "ok", "available": list(MODEL_CONFIGS), "loaded": list(LOADED), "device": DEVICE}


@app.get("/models")
def list_models():
    return {"available": list(MODEL_CONFIGS), "default": DEFAULT_MODEL}


@app.post("/predict")
def predict(req: EssayRequest):
    text = req.essay.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Bài luận trống")
    name = req.model or DEFAULT_MODEL
    criteria, holistic, calibrated = score_essay(text, name)
    return {
        "score": round(holistic, 2),  # điểm tổng, thang 0-100
        "criteria": {t: round(float(criteria[k]), 2) for k, t in enumerate(CRIT)},  # mỗi tiêu chí thang 0-10
        "calibrated": calibrated,
        "model": name,
    }
