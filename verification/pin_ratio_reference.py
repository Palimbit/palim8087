# SPDX-License-Identifier: GPL-3.0-or-later
"""Own digital clock profiles and a public-signal bus/clock observation model.

These are service-enable pulse schedules, not FPGA timing constraints or
original-chip clocks. The full pin bench supplies the functional oracle.
"""
from collections import Counter
from fractions import Fraction

PROFILES={
    'legacy8':((3,5),), 'twelve':((4,8),), 'six':((2,4),), 'five':((2,3),),
    'four-low3':((1,3),), 'four-balanced':((2,2),), 'four-high3':((3,1),),
    'three':((1,2),), 'two':((1,1),),
    'fractional48over10':((2,3),(1,4),(2,3),(1,4),(2,2)),
}
SIGNALS=('clk initialize step_enable cpu_rise cpu_fall ready_pin ad_out ad_oe '
         'a_status_out bhe_out status_out status_oe controller_ale controller_mrdc_n '
         'controller_mwtc_n rq0_drive_low cpu_gt commands response_valid response_ready')


def pattern_parameters(pattern,start):
    assert 1<=len(pattern)<=8 and 0<=start<len(pattern)
    assert all(1<=n<=255 for pair in pattern for n in pair)
    return [f'-Ppin_slice_tb.PHASE_COUNT={len(pattern)}',f'-Ppin_slice_tb.START_PHASE={start}',
            f'-Ppin_slice_tb.HIGH_PATTERN=64\'h{sum(h<<(8*i) for i,(h,_) in enumerate(pattern)):016x}',
            f'-Ppin_slice_tb.LOW_PATTERN=64\'h{sum(l<<(8*i) for i,(_,l) in enumerate(pattern)):016x}']


def decode_events(events,pattern,start=0,exact_clock_spacing=True):
    previous={};service=0;falls=0;phase=None;phase_service=None;index=start
    cycles=[];releases=[];announcements=[];granted=False;lease_cycles=[];gaps=[];stalled=False
    last_ready=None;phase_pairs=0;ready_low_rises=0;changed_after_sample=0
    for timestamp,row in events:
        changed=lambda name:row.get(name)!=previous.get(name)
        edge=row.get('clk')==1 and previous.get('clk')==0
        if edge:service+=1
        rise=edge and row.get('cpu_rise')==1
        fall=edge and row.get('cpu_fall')==1
        if not row.get('initialize'):
            assert not(rise and fall),'overlapping CPU phase enables'
            if rise:
                if phase is not None:
                    assert phase=='fall','CPU phase order'
                    assert (service-phase_service==pattern[index][1] if exact_clock_spacing else service-phase_service>=pattern[index][1]),'low phase spacing'
                    index=(index+1)%len(pattern);phase_pairs+=1
                phase='rise';phase_service=service;last_ready=row.get('ready_pin')
                if last_ready==0 and (row.get('controller_mrdc_n')==0 or row.get('controller_mwtc_n')==0):ready_low_rises+=1
            if fall:
                assert phase=='rise','CPU phase order'
                assert (service-phase_service==pattern[index][0] if exact_clock_spacing else service-phase_service>=pattern[index][0]),'high phase spacing'
                phase='fall';phase_service=service;falls+=1
            if row.get('cpu_gt')==1 and previous.get('cpu_gt')==0:
                assert not granted,'duplicate grant';granted=True;lease_cycles=[]
            if row.get('step_enable')==0 or row.get('ready_pin')==0:stalled=True
            if changed('status_out') and row.get('status_out') in (5,6):
                assert row.get('cpu_rise')==1,'announcement not on CPU rise'
                announcements.append(dict(time=timestamp,fall=falls,status=row['status_out']))
            if row.get('controller_ale')==1 and previous.get('controller_ale')==0:
                assert row.get('cpu_fall')==1 and row.get('ad_oe')==65535,'T1 phase/address ownership'
                assert granted and announcements and announcements[-1]['fall']==falls-1,'T1 requires grant and prior announcement'
                if cycles:
                    assert 't4_start' in cycles[-1] and falls>=cycles[-1]['t4_start']+1,'T1 overlaps preceding T4'
                    if cycles[-1]['command']==row['commands']:
                        distance=falls-cycles[-1]['t1'];assert distance>=4,'early next bus cycle'
                        gaps.append(dict(command=row['commands'],clocks=distance,externally_stalled=stalled,
                            previous_address=cycles[-1]['address'],address=row['a_status_out']<<16|row['ad_out']))
                cycle=dict(command=row['commands'],t1=falls,address=row['a_status_out']<<16|row['ad_out'],
                    direction=announcements[-1]['status'],bhe=row.get('bhe_out'))
                cycles.append(cycle);lease_cycles.append(cycle);stalled=False
            for strobe in ('controller_mrdc_n','controller_mwtc_n'):
                if row.get(strobe)==1 and previous.get(strobe)==0:
                    assert cycles and row.get('cpu_fall')==1 and 't4_start' not in cycles[-1],'terminal phase'
                    assert falls-cycles[-1]['t1']>=3 and last_ready==1,'terminal duration/READY sample'
                    if row.get('ready_pin')==0:changed_after_sample+=1
                    cycles[-1]['t4_start']=falls
            if row.get('rq0_drive_low')==1 and previous.get('rq0_drive_low')==0 and granted:
                assert lease_cycles and 't4_start' in cycles[-1],'return requires completed physical word'
                gap=falls-cycles[-1]['t4_start']-1;assert gap>=1,'early physical return'
                releases.append(dict(command=row['commands'],gap_clocks=gap,physical_cycles=len(lease_cycles)))
                granted=False;lease_cycles=[]
        previous=row
    assert cycles and releases and not granted and all('t4_start' in c for c in cycles),'incomplete bus observation'
    histogram=lambda values:dict(sorted(Counter(values).items()))
    unstalled=[g['clocks'] for g in gaps if not g['externally_stalled']]
    ratio=Fraction(sum(h+l for h,l in pattern),len(pattern))
    return dict(physical_cycles=len(cycles),leases=len(releases),clock_pairs_checked=phase_pairs,
        requested_average_service_edges_per_CPU_clock=f'{ratio.numerator}/{ratio.denominator}',continuous_clock_spacing_checked=exact_clock_spacing,
        all_intercycle_clocks=histogram(g['clocks'] for g in gaps),unstalled_intercycle_clocks=histogram(unstalled),
        return_after_T4_end_clocks=histogram(r['gap_clocks'] for r in releases),
        four_clock_unstalled_cadence=all(g==4 for g in unstalled) if unstalled else None,
        active_strobe_READY_low_rises=ready_low_rises,terminal_READY_low_after_valid_sample=changed_after_sample,
        cycles=cycles,releases=releases,
        gaps=gaps,signature=[[c['command'],c['address'],c['direction'],c['bhe']] for c in cycles])


def synthetic_decoder_controls():
    """Two explicit four-clock reads followed by a one-clock return."""
    base=[];state=dict(initialize=0,step_enable=1,cpu_rise=0,cpu_fall=0,ready_pin=1,
        ad_out=0x1000,ad_oe=65535,a_status_out=0,bhe_out=0,status_out=7,status_oe=1,
        controller_ale=0,controller_mrdc_n=1,controller_mwtc_n=1,rq0_drive_low=0,cpu_gt=0,commands=1)
    for service in range(80):
        old_state=dict(state)
        clock,within=divmod(service,8);state['cpu_rise']=int(within==0);state['cpu_fall']=int(within==3)
        if within==0:
            state['controller_ale']=0;state['cpu_gt']=int(clock==0)
            if clock in [0,4]:state['status_out']=5
            elif clock in [1,5]:state['status_out']=7
        if within==3:
            state['cpu_gt']=0
            if clock in [0,4]:state['controller_ale']=1;state['ad_out']=0x1000+(2 if clock==4 else 0)
            if clock in [1,5]:state['controller_mrdc_n']=0
            if clock in [3,7]:state['controller_mrdc_n']=1
            if clock==9:state['rq0_drive_low']=1
        base.append((service*2,{**old_state,'clk':0,'cpu_rise':state['cpu_rise'],'cpu_fall':state['cpu_fall']}))
        base.append((service*2+1,{**state,'clk':1}))
    good=decode_events(base,((3,5),));assert good['physical_cycles']==2 and good['leases']==1 and good['unstalled_intercycle_clocks']=={4:1} and good['return_after_T4_end_clocks']=={1:1}
    controls=['missing-announcement','early-T4','ignored-READY','early-return','overlapping-phase','wrong-phase-spacing']
    for name in controls:
        bad=[(t,dict(r)) for t,r in base]
        for t,r in bad:
            service=t//2;clock,within=divmod(service,8)
            if name=='missing-announcement' and service<8:r['status_out']=7
            if name=='early-T4' and 19<=service<27:r['controller_mrdc_n']=1
            if name=='ignored-READY' and 24<=service<27:r['ready_pin']=0
            if name=='early-return' and service>=59:r['rq0_drive_low']=1
            if name=='overlapping-phase' and service==3:r['cpu_rise']=1
        try:decode_events(bad,((2,6),) if name=='wrong-phase-spacing' else ((3,5),))
        except AssertionError:pass
        else:raise AssertionError('undetected '+name)
    return controls
