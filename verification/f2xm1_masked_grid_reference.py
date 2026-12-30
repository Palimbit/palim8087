# SPDX-License-Identifier: GPL-3.0-or-later
"""Common masked F2XM1 grid for PC24 and PC53 in all rounding modes."""
from f2xm1_nearest_divisor_reference import admission as nearest
from f2xm1_nearest_divisor_reference import product_bounds
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS


def uncertain_range(raw, pc, cw):
    if pc not in (0, 2) or not cw & 16:
        return False
    low, high, _ = product_bounds(raw, pc)
    return low < NORMAL_PRODUCT <= high


def admission(raw, pc, rc):
    if pc not in (0, 2) or rc == 0:
        return nearest(raw, pc, rc)
    low, high, quantum = product_bounds(raw, pc)
    if high >= NORMAL_PRODUCT:
        return None
    if rc == 2:
        # The coarsest possible early ceiling must stay subnormal.
        # Equality at the previous half-grid point is still below the
        # minimum normal, and any finer ceiling stays below it too.
        if high > NORMAL_PRODUCT - quantum // 2:
            return None
        first = (low + quantum - 1) // quantum
        last = (high + quantum - 1) // quantum
    else:
        first = low // quantum
        last = high // quantum
    if first != last or first == 0:
        return None
    return first << (64 - PRECISIONS[pc])


def directed_regression_rows(rows):
    """Select observed masked cases that distinguish each admission rule."""
    selected = []
    for pc in (0, 2):
        for rc in (1, 2):
            group = [r for r in rows if (r['pc'], r['rc']) == (pc, rc)]
            if not group:
                continue
            words = {r['raw']: admission(int(r['raw'], 16), pc, rc) for r in group}
            for pm in (0, 1):
                for iem in (0, 1):
                    selected.append(next(r for r in group if r['family'] == 'interior'
                                         and words[r['raw']] is not None
                                         and (r['pm'], r['iem']) == (pm, iem)))
            selected.extend([r for r in group if r['family'] == 'unit-boundary'
                             and words[r['raw']] is None][:3])
            selected.extend([r for r in group if r['family'] == 'normal-boundary'
                             and uncertain_range(int(r['raw'], 16), pc, int(r['cw'], 16))][:2])
            if rc == 2:
                selected.extend([r for r in group if words[r['raw']] == 1 << 63][-3:])
                selected.extend([r for r in group if r['family'] == 'early-carry'
                                 and words[r['raw']] is None][:3])
    return selected
