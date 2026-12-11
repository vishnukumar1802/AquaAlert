"""
Automatic interpretation of water test values.

Limits follow the Indian drinking-water standard IS 10500:2012
(acceptable limit / permissible limit in the absence of an alternate source).
The result is only a *suggestion*: the Health Officer confirms the final result.
"""
from decimal import Decimal

SAFE, ATTENTION, UNSAFE = "safe", "attention", "unsafe"

# (field, label, check function returning None / ATTENTION / UNSAFE and a message)


def _ph(v):
    if v < Decimal("6.5") or v > Decimal("8.5"):
        return UNSAFE, f"pH {v} is outside 6.5–8.5"
    return None


def _turbidity(v):
    if v > 5:
        return UNSAFE, f"Turbidity {v} NTU is above the permissible limit of 5 NTU"
    if v > 1:
        return ATTENTION, f"Turbidity {v} NTU is above the acceptable limit of 1 NTU"
    return None


def _tds(v):
    if v > 2000:
        return UNSAFE, f"TDS {v} mg/L is above the permissible limit of 2000 mg/L"
    if v > 500:
        return ATTENTION, f"TDS {v} mg/L is above the acceptable limit of 500 mg/L"
    return None


def _chlorine(v):
    if v < Decimal("0.2"):
        return ATTENTION, f"Free residual chlorine {v} mg/L is below the minimum of 0.2 mg/L (not disinfected)"
    if v > 1:
        return ATTENTION, f"Free residual chlorine {v} mg/L is above the permissible limit of 1 mg/L"
    return None


def _nitrate(v):
    if v > 45:
        return UNSAFE, f"Nitrate {v} mg/L is above the limit of 45 mg/L"
    return None


def _coliform(v):
    if v > 0:
        return UNSAFE, f"Total coliform detected ({v} per 100 mL); must be absent"
    return None


def _ecoli(v):
    if v > 0:
        return UNSAFE, f"E. coli detected ({v} per 100 mL); must be absent – faecal contamination likely"
    return None


CHECKS = [
    ("ph", _ph),
    ("turbidity", _turbidity),
    ("tds", _tds),
    ("residual_chlorine", _chlorine),
    ("nitrate", _nitrate),
    ("total_coliform", _coliform),
    ("e_coli", _ecoli),
]


def evaluate(values):
    """
    `values` is a dict (or object with attributes) of measured parameters.
    Returns (suggested_result, [findings]). Missing values are skipped.
    """
    get = values.get if isinstance(values, dict) else lambda k: getattr(values, k, None)
    rank = {SAFE: 0, ATTENTION: 1, UNSAFE: 2}
    findings, worst = [], SAFE
    for field, check in CHECKS:
        v = get(field)
        if v is None or v == "":
            continue
        outcome = check(Decimal(str(v)))
        if outcome:
            level, message = outcome
            findings.append(message)
            if rank[level] > rank[worst]:
                worst = level
    return worst, findings
