# -*- coding: utf-8 -*-
"""Build the machine-readable manifest for the 7-board connector rework handoff.
Reads pre-rework dumps only for pin->net names; geometry/state comes from the
step1 summaries and the already-executed B10A import logs.
"""
import json, os

ROOT = r'D:\Document\tempPrj\74Series-CNN'
WORK = os.path.join(ROOT, '.work_b05r_route_20261202')
BACKUP = os.path.join(WORK, 'backup_pre_rework_20261203')
SPLIT = os.path.join(ROOT, 'tools', 'split_rebuild_20261126', '.work', 'auth', 'split_projects.json')
OUT = os.path.join(ROOT, 'Simulation3', 'verification_20261201', 'REWORK_MANIFEST_7BOARDS_20261203.json')

POWER = {'GND', '+5V', '+VLED', 'VCC', 'VDD', '5V', 'GNDA', 'GNDD'}

def load_dump(path):
    return json.JSONDecoder().raw_decode(open(path, encoding='utf-8', errors='replace').read().lstrip())[0]

def conn_nets(path, des):
    d = load_dump(path)
    for c in d.get('components', []):
        if c.get('designator') != des:
            continue
        out = []
        for p in c.get('pads', []):
            num = str(p.get('padNumber') or p.get('number') or '')
            net = p.get('net') or ''
            if not num.isdigit() or not net or net in POWER or net.startswith('SPARE'):
                continue
            out.append({'designator': des, 'pin': int(num), 'net': net})
        return out
    raise SystemExit('missing %s in %s' % (des, path))

def pin_entry(ref, net, peer=None):
    des, pin = ref.split('.', 1)
    d = {'designator': des, 'pin': int(pin), 'net': net}
    if peer:
        d['peer'] = peer
    return d

split = json.load(open(SPLIT, encoding='utf-8'))

def project(group, board):
    g = split[group]
    b = g['boards'][board]
    return g['uuid'], b['s'], b['p'], b['pg']

boards = []

# --- moving end boards -------------------------------------------------
for name, group, board, dump, targets, count, outname in [
    ('B05A-1', 'B05A_POOL1', 'B05A-1_POOL1', 'B05A-1_POOL1_PCB.json',
     [('J3',1,1968.0,175.5845), ('J4',2,1968.0,235.3464534)], 51, 'B05A-1_POOL1_PCB'),
    ('B07A-1', 'B07A_POOL2', 'B07A-1_POOL2', 'B07A-1_POOL2_PCB.json',
     [('J3',1,1968.0,175.5845), ('J4',2,1968.0,235.3464534)], 51, 'B07A-1_POOL2_PCB'),
    ('B08A-1', 'B08A_FC1', 'B08A-1_FC1', 'B08A-1_FC1_PCB.json',
     [('J3',1,1968.0,175.5845), ('J4',2,1968.0,235.3464534)], 99, 'B08A-1_FC1_PCB'),
]:
    proj, sch, pcb, pg = project(group, board)
    path = os.path.join(BACKUP, dump)
    pins = conn_nets(path, 'J3') + conn_nets(path, 'J4')
    boards.append({
        'board': name, 'group': group, 'project_uuid': proj, 'schematic_uuid': sch,
        'pcb_uuid': pcb, 'page_uuid': pg,
        'action': 'rip_route',
        'connector_moves': [{'designator': d, 'layer': l, 'bbox_center': [x, y], 'status': 'done_verified'}
                            for d, l, x, y in targets],
        'connector_move_summary': os.path.join(WORK, 'out', outname, 'rework_move_summary.json'),
        'affected_pins': pins,
        'affected_nets': sorted({p['net'] for p in pins}),
        'route_count': count,
        'expected_netlist_diff': {'added_pin_memberships': 0, 'removed_pin_memberships': 0,
                                  'unchanged_membership': True},
        'schematic_pin_changes': [], 'pcb_pin_changes': [],
        'current_state': 'connector move executed and 60/60 verified; PCB copper not yet ripped/rerouted',
    })

# B09A-12: J2 moved to top L2, only 3 nets on J2.
proj, sch, pcb, pg = project('B09A_FC2', 'B09A-12_FC2')
pins = conn_nets(os.path.join(BACKUP, 'B09A-12_FC2_PCB.json'), 'J2')
boards.append({
    'board': 'B09A-12', 'group': 'B09A_FC2', 'project_uuid': proj, 'schematic_uuid': sch,
    'pcb_uuid': pcb, 'page_uuid': pg,
    'action': 'rip_route',
    'connector_moves': [{'designator': 'J1', 'layer': 1, 'bbox_center': [1968.0, 2993.0], 'status': 'unchanged'},
                        {'designator': 'J2', 'layer': 2, 'bbox_center': [1968.0, 3052.762], 'status': 'done_verified'}],
    'connector_move_summary': os.path.join(WORK, 'out', 'B09A-12_FC2_PCB', 'rework_move_summary.json'),
    'affected_pins': pins,
    'affected_nets': sorted({p['net'] for p in pins}),
    'route_count': 3,
    'expected_netlist_diff': {'added_pin_memberships': 0, 'removed_pin_memberships': 0,
                              'unchanged_membership': True},
    'schematic_pin_changes': [], 'pcb_pin_changes': [],
    'current_state': 'J2 move executed and 60/60 verified; phase C ripped 3 nets at 04:36; phase C applied 3 nets/43 lines/11 vias at 04:55 then re-ripped the same 43/11; current target nets 0 copper, other copper 1099 lines/200 vias; apply-time DRC Clearance=7; must reroute with --no-rip and require DRC=0',
})

# B10A-1: J3 50 nets + J4.50/51 added.
proj, sch, pcb, pg = project('B10A_ARGMAX', 'B10A-1_ARGMAX')
pins = conn_nets(os.path.join(BACKUP, 'B10A-1_ARGMAX_PCB.json'), 'J3')
pins += [pin_entry('J4.50', 'RESULT_IN2'), pin_entry('J4.51', 'RESULT_IN3')]
boards.append({
    'board': 'B10A-1', 'group': 'B10A_ARGMAX', 'project_uuid': proj, 'schematic_uuid': sch,
    'pcb_uuid': pcb, 'page_uuid': pg,
    'action': 'rip_route',
    'connector_moves': [{'designator': 'J3', 'layer': 1, 'bbox_center': [1968.0, 175.5845], 'status': 'done_verified'},
                        {'designator': 'J4', 'layer': 2, 'bbox_center': [1968.0, 235.3464534], 'status': 'done_verified'}],
    'connector_move_summary': os.path.join(WORK, 'out', 'B10A-1_ARGMAX_PCB', 'rework_move_summary.json'),
    'affected_pins': pins,
    'affected_nets': sorted({p['net'] for p in pins}),
    'route_count': 52,
    'expected_netlist_diff': {'added_pin_memberships': 2, 'removed_pin_memberships': 2,
                              'changed_pins': ['J4.50', 'J4.51']},
    'schematic_pin_changes': [{'pin': 'J4.50', 'from': 'SPARE_50', 'to': 'RESULT_IN2'},
                              {'pin': 'J4.51', 'from': 'SPARE_51', 'to': 'RESULT_IN3'}],
    'pcb_pin_changes': [{'pin': 'J4.50', 'target': 'RESULT_IN2'}, {'pin': 'J4.51', 'target': 'RESULT_IN3'}],
    'current_state': 'connector move, schematic labels and PCB import already executed; PCB copper not yet ripped/rerouted',
})

# B10A-2: 9 unique nets on J3 + J2.50/51.
nine = [('J3.50','RESET_N'),('J3.51','ARGMAX_DONE'),('J3.52','ARGMAX_BUSY_N'),('J3.53','SCORE_RD'),
        ('J3.54','SCORE_ADDR3'),('J3.55','SCORE_ADDR4'),('J3.56','SCORE_ADDR5'),('J3.57','RESULT_IN2'),
        ('J3.58','RESULT_IN3')]
proj, sch, pcb, pg = project('B10A_ARGMAX', 'B10A-2_ARGMAX')
pins = [pin_entry(p, n) for p, n in nine] + [pin_entry('J2.50', 'RESULT_IN2'), pin_entry('J2.51', 'RESULT_IN3')]
boards.append({
    'board': 'B10A-2', 'group': 'B10A_ARGMAX', 'project_uuid': proj, 'schematic_uuid': sch,
    'pcb_uuid': pcb, 'page_uuid': pg,
    'action': 'route_only',
    'connector_moves': [{'designator': 'J1', 'layer': 1, 'bbox_center': [1968.0, 2993.0], 'status': 'unchanged'},
                        {'designator': 'J2', 'layer': 2, 'bbox_center': [1968.0, 3052.762], 'status': 'unchanged'},
                        {'designator': 'J3', 'layer': 1, 'bbox_center': [1968.0, 175.5845], 'status': 'unchanged'},
                        {'designator': 'J4', 'layer': 2, 'bbox_center': [1968.0, 235.3464534], 'status': 'unchanged'}],
    'connector_move_summary': None,
    'affected_pins': pins,
    'affected_nets': sorted({p['net'] for p in pins}),
    'route_count': 9,
    'expected_netlist_diff': {'added_pin_memberships': 11, 'removed_pin_memberships': 11,
                              'changed_pins': [p for p, _ in nine] + ['J2.50', 'J2.51']},
    'schematic_pin_changes': [{'pin': p, 'from': 'SPARE_%s' % p.split('.')[1], 'to': n} for p, n in nine] +
                             [{'pin': 'J2.50', 'from': 'SPARE_50', 'to': 'RESULT_IN2'},
                              {'pin': 'J2.51', 'from': 'SPARE_51', 'to': 'RESULT_IN3'}],
    'pcb_pin_changes': [{'pin': p, 'target': n} for p, n in nine] +
                       [{'pin': 'J2.50', 'target': 'RESULT_IN2'}, {'pin': 'J2.51', 'target': 'RESULT_IN3'}],
    'current_state': 'schematic labels and PCB import already executed; only 9 new nets need routing',
})

# B10A-3: 9 nets on J1.
proj, sch, pcb, pg = project('B10A_ARGMAX', 'B10A-3_ARGMAX')
nine3 = [('J1.50','RESET_N','J20901.39'),('J1.51','ARGMAX_DONE','J20901.26'),
         ('J1.52','ARGMAX_BUSY_N','J20901.25'),('J1.53','SCORE_RD','J20901.57'),
         ('J1.54','SCORE_ADDR3','J20901.47'),('J1.55','SCORE_ADDR4','J20901.48'),
         ('J1.56','SCORE_ADDR5','J20901.49'),('J1.57','RESULT_IN2','J20901.42'),
         ('J1.58','RESULT_IN3','J20901.43')]
pins = [pin_entry(p, n, peer) for p, n, peer in nine3]
boards.append({
    'board': 'B10A-3', 'group': 'B10A_ARGMAX', 'project_uuid': proj, 'schematic_uuid': sch,
    'pcb_uuid': pcb, 'page_uuid': pg,
    'action': 'route_only',
    'connector_moves': [{'designator': 'J1', 'layer': 1, 'bbox_center': [1968.0, 2993.0], 'status': 'unchanged'},
                        {'designator': 'J2', 'layer': 2, 'bbox_center': [1968.0, 3052.762], 'status': 'unchanged'},
                        {'designator': 'J3', 'layer': 1, 'bbox_center': [1968.0, 175.5845], 'status': 'unchanged'},
                        {'designator': 'J4', 'layer': 2, 'bbox_center': [1968.0, 235.3464534], 'status': 'unchanged'}],
    'connector_move_summary': None,
    'affected_pins': pins,
    'affected_nets': sorted({p['net'] for p in pins}),
    'route_count': 9,
    'expected_netlist_diff': {'added_pin_memberships': 9, 'removed_pin_memberships': 9,
                              'changed_pins': [p for p, _, _ in nine3]},
    'schematic_pin_changes': [{'pin': p, 'from': 'SPARE_%s' % p.split('.')[1], 'to': n} for p, n, _ in nine3],
    'pcb_pin_changes': [{'pin': p, 'target': n} for p, n, _ in nine3],
    'current_state': 'schematic labels and PCB import already executed; only 9 new nets need routing',
})

out = {
    'meta': {
        'name': 'REWORK_MANIFEST_7BOARDS_20261203',
        'generated_at': '2026-12-03T04:35+08:00',
        'source_of_truth': 'AGENTS.md + DISPATCH_REWORK_FINAL_20261203.md + live EDA preflight',
        'note': 'Current state as of 04:35; re-read live before executing. Do not re-run completed steps.',
        'board_frame_mil': [3937.008, 3228.3465],
        'layers': {'L1': 1, 'L2': 2, 'L15': 15, 'L16': 16, 'L17': 17, 'L18': 18},
        'connector_constants': {'TOP_L1_Y': 2993.0, 'TOP_L2_Y': 3052.762,
                                'BOT_L1_Y': 175.5845, 'BOT_L2_Y': 235.3464534,
                                'layer_bbox_delta': 59.7619534},
    },
    'boards': boards,
}
json.dump(out, open(OUT, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=2)
print('wrote', OUT, 'boards', len(boards))
for b in boards:
    print(b['board'], 'pins', len(b['affected_pins']), 'unique_nets', len(b['affected_nets']), 'route_count', b['route_count'])
