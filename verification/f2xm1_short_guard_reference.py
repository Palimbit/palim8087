# SPDX-License-Identifier: GPL-3.0-or-later
"""Admission and C1 for the experimental short F2XM1 instruction."""
from f2xm1_division_exact_reference import potentially_exact
from f2xm1_full_directed_reference import endpoints as full_endpoints, QUANTUM as FULL_QUANTUM
from f2xm1_full_masked_reference import admission as previous_full_masked_admission
from f2xm1_endpoint_reference import selection
from f2xm1_nearest_underflow_reference import nearest_units
from f2xm1_masked_grid_reference import admission as masked_admission
from f2xm1_masked_grid_reference import uncertain_range as reduced_uncertain_range
from f2xm1_tiny_precision_reference import evaluate as software_tiny
from f2xm1_tiny_precision_reference import evaluate_minimum as software_minimum


def evaluate(raw, rc=0, pc=3):
    model = software_tiny(raw, rc, pc)
    if model['cycles'] and potentially_exact(raw):
        return dict(model, data=0, unsupported=1, ambiguous=1)
    return model


def evaluate_minimum(raw, cw):
    if potentially_exact(raw):
        return 0, 0, 'short-exact-divisor-guard'
    return software_minimum(raw, cw)


def uncertain_range(raw, pc, cw):
    if pc == 3 and cw & 16:
        return previous_full_masked_admission(raw, (cw >> 10) & 3)[1] == 'range-boundary'
    return reduced_uncertain_range(raw, pc, cw)


def admission(raw, pc, rc):
    if potentially_exact(raw):
        return None
    if raw >> 64 == 1 and pc in (0,2,3):
        return selection(raw, rc, pc)[0]
    return masked_admission(raw, pc, rc)


def rounding_direction(raw, pc, rc, result):
    if result is None or raw >> 64 != 1 or pc not in (0,2,3):
        return None
    word, direction = selection(raw, rc, pc)
    return direction if word == result else None


def full_masked_regression_rows(rows):
    """Select settled and ambiguous PC64 observations across PM and IEM."""
    for rc in (0, 1, 2, 3):
        selected = {}
        for classification in ('bounded', 'unit-boundary'):
            group = [r for r in rows if r['rc'] == rc and r['classification'] == classification]
            if not group:
                continue
            candidates = group[-4:]
            for pm in (0, 1):
                for iem in (0, 1):
                    candidates += [r for r in group if (r['pm'], r['iem']) == (pm, iem)][:3]
            selected.update((r['raw'], r) for r in candidates)
        if rc == 0:
            witnesses=[]
            for row in rows:
                if row['rc']!=rc or row['classification']!='unit-boundary':
                    continue
                low,high=full_endpoints(int(row['raw'],16))
                if nearest_units(low,FULL_QUANTUM)==nearest_units(high,FULL_QUANTUM):
                    witnesses.append(row)
            selected.update((row['raw'],row) for row in witnesses[:8])
        yield from selected.values()
