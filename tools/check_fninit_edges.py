# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure the synthetic FNINIT campaign using public pins and case markers only."""
from check_pin_cadence import frames


def analyze(path):
    previous, active, half_edge, rows = {}, None, 0, []
    for time, row in frames(path):
        sampling = row.get('clk') == 1 and previous.get('clk') == 0
        if sampling and (row.get('cpu_rise') or row.get('cpu_fall')):
            half_edge += 1
        if row.get('monitor') and not previous.get('monitor') and row['scenario'] in range(1, 9):
            active = dict(scenario=row['scenario'], write=bool(row['direction']), odd=bool(row['alignment']),
                          t1_half_edges=[], strobe_end_half_edges=[], grant_seen=False)
        if active and row.get('monitor'):
            if row.get('cpu_gt') and not previous.get('cpu_gt'):
                active['grant_seen'] = True
            # The first subsequent-byte QS consumed in this marked window is
            # prefetched E3. Later QS belongs to the preserved following FLD1.
            if sampling and row.get('cpu_fall') and row.get('qs_in') == 3 and 'init_qs_half_edge' not in active:
                active.update(init_qs_half_edge=half_edge, ready_at_init_qs=bool(row['ready_pin']),
                              busy_at_init_qs=bool(row['busy']),
                              peer_grant_at_init_qs=bool(row['rq1_drive_low']))
            if row.get('controller_ale') and not previous.get('controller_ale'):
                active['t1_half_edges'].append(half_edge)
            if any(row.get(pin) == 1 and previous.get(pin) == 0
                   for pin in ('controller_mrdc_n', 'controller_mwtc_n')):
                active['strobe_end_half_edges'].append(half_edge)
            if 'init_qs_half_edge' in active and row.get('busy') == 0 and previous.get('busy') == 1 and 'busy_clear_half_edge' not in active:
                active['busy_clear_half_edge'] = half_edge
            if row.get('rq0_drive_low') and not previous.get('rq0_drive_low') and active['grant_seen']:
                assert 'return_half_edge' not in active, 'one upstream return per cancelled lease'
                active['return_half_edge'] = half_edge
        if active and not row.get('monitor'):
            rows.append(active)
            active = None
        previous = row
    if active:
        rows.append(active)
    assert len(rows) == 32, 'eight FNINIT scenarios, both directions and alignments'
    for result in rows:
        qs = result['init_qs_half_edge']
        assert result.pop('grant_seen') and result['return_half_edge'] >= qs
        assert 'busy_clear_half_edge' in result and result['busy_clear_half_edge'] > qs
        result['busy_clear_after_qs_half_edges'] = result['busy_clear_half_edge']-qs
        result['return_after_qs_half_edges'] = result['return_half_edge']-qs
        result['strobe_ends_after_qs_half_edges'] = [edge-qs for edge in result['strobe_end_half_edges'] if edge >= qs]
        if result['scenario'] in (1, 8):
            assert not result['t1_half_edges']
        if result['scenario'] == 3:
            assert not result['ready_at_init_qs'] and result['strobe_ends_after_qs_half_edges']
            assert result['busy_clear_after_qs_half_edges'] < result['strobe_ends_after_qs_half_edges'][-1], 'INIT pad recovery before stalled physical drain'
    return dict(cases=rows, unit='CPU half edges; rise and fall counted separately',
                qualification='Own synthetic VCD; public pins plus stimulus window/case markers. QS E3 consumption is not silicon internal acceptance. No native latency bound is asserted.')
