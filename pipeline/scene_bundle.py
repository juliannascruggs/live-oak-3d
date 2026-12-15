"""Build a local editor bundle only from matching placement evidence."""
from copy import deepcopy


def editor_bundle(topo, site, placement):
    if (placement.get('status') not in ('preview','ready') or not placement.get('house')
            or site.get('status') != 'ready' or topo.get('status') != 'ready'
            or topo['generated_at'] != site['topo_generated_at']
            or site['generated_at'] != placement.get('site_generated_at')
            or not topo.get('address') or len({p.get('address') for p in (topo,site,placement)}) != 1):
        return None
    house = deepcopy(placement['house'])
    house['name'] = topo['address'].title()+', Austin, TX'
    grade = placement['checks'].get('terrain_grade',{})
    label = ('LOT PREVIEW · GRADE ESTIMATED FROM TERRAIN' if grade.get('estimated') else
             'PERMIT MODEL · LiDAR LOT' if grade.get('datum_verified') else 'LOT PREVIEW · GRADE UNVERIFIED')
    return dict(house=house, facades={}, site=dict(lot=topo['lot'], terrain=topo['terrain'], lot_src=topo['lot_src'],
                foundation=placement.get('foundation'),
                placement=dict(label=label,status=placement['status'],reason=placement['reason'],
                               foundation_status=placement['foundation_status'],permit=site['permit_number'])))
