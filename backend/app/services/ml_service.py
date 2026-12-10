"""
Health score (0–100) from the nutrition values per 100 g.

Uses the trained GradientBoosting model in app/ml/models/health_score_model.pkl
(trained by app/ml/train_model.py). If the model file can't be loaded — e.g. a different
scikit-learn version — we fall back to a transparent points formula, so scanning never breaks.
"""
import json
import logging
import warnings
from pathlib import Path

logger = logging.getLogger("auditor.ml")

MODEL_DIR = Path(__file__).resolve().parent.parent / "ml" / "models"
_model = None
_meta: dict = {}
_tried = False


def _load():
    global _model, _meta, _tried
    if _tried:
        return
    _tried = True
    try:
        import joblib
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _model = joblib.load(MODEL_DIR / "health_score_model.pkl")
        _meta = json.loads((MODEL_DIR / "model_metadata.json").read_text())
        logger.info("ML health-score model loaded (%s)", _meta.get("model_type"))
    except Exception as e:  # missing file, version mismatch, missing package...
        _model = None
        logger.warning("ML model not loaded (%s) — using the formula instead.", e)


def _features(n: dict) -> list[float]:
    """The same 24 features the model was trained on (see train_model.engineer_features)."""
    eps = 1e-6
    e, p, f, sf, c, s, fi, na = (float(n.get(k) or 0) for k in
                                 ("energyKcal", "proteinG", "fatG", "saturatedFatG", "carbsG", "sugarsG", "fibreG", "sodiumMg"))
    return [
        e, p, f, sf, c, s, fi, na,
        s / (c + eps), sf / (f + eps), p * 4 / (e + eps), fi / (c + eps),
        f * 9 / (e + eps), s * 4 / (e + eps), p / (e / 100 + eps), na / (e + eps),
        float(p >= 12), float(fi >= 6), float(s <= 0.5), float(f <= 3),
        float(na <= 120), float(e >= 400), float(s >= 15), float(sf >= 5),
    ]


def formula_score(n: dict) -> float:
    """Simple, explainable fallback: start at 50, add for protein/fibre, subtract for sugar/sat-fat/salt."""
    g = lambda k: float(n.get(k) or 0)
    score = 50 + min(g("proteinG") * 1.8, 20) + min(g("fibreG") * 2.5, 18)
    score -= 20 if g("sugarsG") > 25 else 12 if g("sugarsG") > 15 else 6 if g("sugarsG") > 8 else -8 if g("sugarsG") <= 2 else 0
    score -= 14 if g("saturatedFatG") > 10 else 7 if g("saturatedFatG") > 5 else -5 if g("saturatedFatG") <= 1.5 else 0
    score -= 12 if g("sodiumMg") > 700 else 6 if g("sodiumMg") > 400 else -5 if g("sodiumMg") <= 120 else 0
    score -= 8 if g("energyKcal") > 450 else 4 if g("energyKcal") > 350 else 0
    return max(5.0, min(95.0, score))


def health_score(n100: dict, is_liquid: bool = False) -> dict:
    """Drinks: the model was trained on solid foods, and drink limits for sugar/fat are half of food limits
    (UK FSA traffic lights). So we double those values for drinks before scoring — 11 g sugar per 100 ml
    counts like 22 g sugar per 100 g."""
    _load()
    if is_liquid:
        n100 = {**n100, **{k: (n100.get(k) or 0) * 2 for k in ("sugarsG", "fatG", "saturatedFatG", "energyKcal")}}
    if _model is not None:
        try:
            import pandas as pd
            X = pd.DataFrame([_features(n100)], columns=_meta.get("features"))
            value = float(_model.predict(X)[0])
            return {"value": round(max(5.0, min(95.0, value))), "method": "ML model (Gradient Boosting)"}
        except Exception as e:
            logger.warning("ML prediction failed (%s) — using the formula.", e)
    return {"value": round(formula_score(n100)), "method": "Nutrition formula"}


def model_info() -> dict:
    _load()
    return {"loaded": _model is not None, **{k: _meta.get(k) for k in
            ("model_type", "n_features", "training_samples", "test_r2", "test_mae", "dataset_source", "top_features")}}
