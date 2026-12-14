"""Install a complete Design Studio snapshot in the live House editor."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import struct
import traceback
import unreal

WORLD = '/Game/DesignStudio/House.House'
STATE_TAG = 'ace:mirror-revision:'
OWNER = 'ace:mirror-managed'


def snapshot(folder):
    design = json.loads((folder/'design.json').read_text())
    glb = (folder/'design.glb').read_bytes()
    model = json.loads(glb[20:20+struct.unpack_from('<I', glb, 12)[0]])
    extras = model['nodes'][model['scenes'][model.get('scene', 0)]['nodes'][0]]['extras']
    if design.get('version') != 1 or extras.get('house') != design.get('house') or extras.get('exportUnits') != 'meters':
        raise ValueError('Design and meter-scale scene do not match')
    digest = hashlib.sha256(json.dumps(design, sort_keys=True).encode()+glb).hexdigest()
    return digest, model['nodes']


def apply(folder, render=False):
    digest, nodes = snapshot(folder)
    api = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if editor.get_editor_world().get_path_name() != WORLD or editor.get_game_world():
        raise RuntimeError('Open DesignStudio/House and stop Play before syncing')
    before = api.get_all_level_actors()
    old = [a for a in before if OWNER in [str(t) for t in a.tags]]
    if not old:
        # Bootstrap only the known original Interchange hierarchy, not every actor.
        root = next((a for a in before if a.get_name() == 'AuxScene'), None)
        imported = set(a for a in before if re.fullmatch(r'design_node_\d+', a.get_name()))
        if root is None or not any(a.get_actor_label() == '900_W_Live_Oak' for a in imported):
            raise RuntimeError('Cannot identify the original Live Oak import safely')
        for a in imported:
            p = a.get_attach_parent_actor()
            for _ in range(100):
                if p not in imported:
                    break
                p = p.get_attach_parent_actor()
            if p != root:
                raise RuntimeError('Original imported actor is no longer under AuxScene')
        old = [*imported, root]
    if any(STATE_TAG+digest in [str(t) for t in a.tags] for a in old):
        ids = {str(t)[4:] for a in old for t in a.tags if str(t).startswith('ace:object:')}
        return {'revision': digest, 'changes': 0, 'actors': len(old), 'stable_ids': len(ids), 'verified_ids': sorted(ids) if render else []}

    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    # Namespace object names so the new scene can coexist with the old during validation.
    stem = 'mirror'+folder.name[:12]
    scene_file = folder/(stem+'.glb')
    (folder/'design.glb').replace(scene_file)
    source = manager.create_source_data(str(scene_file))
    params = unreal.ImportAssetParameters()
    params.set_editor_property('is_automated', True)
    params.set_editor_property('replace_existing', True)
    dest = '/Game/DesignStudio/Mirror/R'+digest[:20]
    names = {a.get_name() for a in before}
    fresh = []
    try:
        success = manager.import_scene(dest, source, params)
        fresh = [a for a in api.get_all_level_actors() if a.get_name() not in names]
        if not success or not fresh:
            raise RuntimeError('Interchange did not create a scene')
        matched = {}; tagged = Counter()
        parents = {child:i for i,n in enumerate(nodes) for child in n.get('children', [])}
        for a in fresh:
            m = re.fullmatch(stem+r'_node_(\d+)(?:_\d+)?', a.get_name())
            if not m:
                a.tags = [OWNER, STATE_TAG+digest]
                continue
            i = int(m[1])
            if i in matched or i >= len(nodes):
                raise RuntimeError('Ambiguous Interchange node mapping')
            matched[i] = a
            tags = [OWNER]
            meta = {}
            for _ in range(100):
                meta = {**nodes[i].get('extras', {}), **meta}
                if i not in parents:
                    break
                i = parents[i]
            stable = meta.get('surfaceId') or ('object:'+meta['objectId'] if meta.get('objectId') else None)
            if stable:
                tags.append('ace:'+stable)
                tagged[stable] += 1
            if meta.get('semanticLabel'):
                tags.append('ace:label:'+meta['semanticLabel'])
            a.tags = tags
        # Check that the import really materialized the promised scene, not just assets.
        missing = [i for i,n in enumerate(nodes) if 'mesh' in n and i not in matched]
        if missing:
            raise RuntimeError(f'Interchange did not instantiate {len(missing)} mesh nodes; first: {missing[:8]}')
        for i,a in matched.items():
            if 'mesh' in nodes[i]:
                component = a.get_component_by_class(unreal.StaticMeshComponent)
                if not component or not component.static_mesh:
                    raise RuntimeError(f'No mesh on imported node {i}')
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
    except Exception:
        if fresh:
            api.destroy_actors(fresh)
        raise
    api.destroy_actors(old)
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError('Could not save the mirrored Unreal level')
    return {'revision': digest, 'changes': len(fresh)+len(old), 'actors': len(fresh), 'stable_ids': len(tagged),
            'verified_ids': sorted(k for k in tagged if k.startswith('object:')) if render else []}


def run(folder, render=False):
    folder = Path(folder)
    try:
        report = {'ok': True, **apply(folder, render)}
    except Exception:
        report = {'ok': False, 'error': traceback.format_exc()}
    tmp = folder/'result.tmp'
    tmp.write_text(json.dumps(report))
    tmp.replace(folder/'result.json')
    unreal.log(str(report))
