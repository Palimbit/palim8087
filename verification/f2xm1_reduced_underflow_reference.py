# SPDX-License-Identifier: GPL-3.0-or-later
"""Admission for the additional reduced-precision F2XM1 subnormal cases."""
from f2xm1_reference import PRECISIONS
from f2xm1_masked_underflow_reference import INTEGER_BIT, admission as full_admission, software_bounds
from f2xm1_tiny_interval_reference import UPPER


def admission(raw, pc, rc):
    if pc not in (0, 2) or rc != 3:
        return full_admission(raw, pc, rc)
    lower, upper = software_bounds(raw, pc, rc)
    product = (raw & ((1 << 64) - 1)) * UPPER
    quantum = 1 << (136 - PRECISIONS[pc])
    # The software upper endpoint is below ln(2). One further coefficient
    # unit encloses the mathematical value here. Its product is < 2**64.
    if product % quantum >= quantum - (1 << 64):
        return None
    return lower if 0 < lower == upper < INTEGER_BIT else None
