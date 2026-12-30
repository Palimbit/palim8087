# SPDX-License-Identifier: GPL-3.0-or-later
"""Byte-oriented Intel 1981 S-41 context fixtures, not hardware observations."""
import random


def pack_environment(cw, sw, tags, instruction, opcode, operand):
    image = bytearray(14)
    for offset, value in [(0, cw), (2, sw), (4, tags), (6, instruction & 65535),
                          (8, ((instruction >> 16) << 12) | opcode),
                          (10, operand & 65535), (12, (operand >> 16) << 12)]:
        image[offset:offset + 2] = value.to_bytes(2, 'little')
    return bytes(image)


def fixtures():
    rng = random.Random(0x808794)
    result = []
    for top in range(8):
        for tags in [0, 0x5555, 0xaaaa, 0xffff, 0xe4e4, 0x1b1b, 0x1234, 0xdead]:
            for sample in range(4):
                sw = (rng.getrandbits(16) & ~0x3800) | (top << 11)
                cw, ip, op, dp = (rng.getrandbits(n) for n in [16, 20, 11, 20])
                env = pack_environment(cw, sw, tags, ip, op, dp)
                # Deliberately arbitrary payloads: no numerical conversion and
                # no skipping empty/zero/special tags is permitted in a save.
                physical = [rng.getrandbits(80).to_bytes(10, 'little') for _ in range(8)]
                logical = physical[top:] + physical[:top]
                result.append((env + b''.join(logical), b''.join(physical)))
    return result
