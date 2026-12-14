"""Install a complete Design Studio snapshot in the live House editor."""
from pathlib import Path
import json
import re
import traceback
import unreal

WORLD = '/Game/DesignStudio/House.House'
STATE_TAG = 'ace:mirror-revision:'
OWNER = 'ace:mirror-managed'


def obsolete_revisions(refs, keep):
    """A retained package (including any outside Mirror) protects its dependencies."""
    roots = {name for name in refs if re.fullmatch(r'R[0-9a-f]{20}', name)}
    candidates = roots - set(keep)
    while True:
        removable = {name for name in candidates if refs[name] <= candidates}
        if removable == candidates:
            return removable
        candidates = removable


MIRROR = '/Game/DesignStudio/Mirror'


def revision(path):
    match = re.match(re.escape(MIRROR)+r'/(R[0-9a-f]{20})(?:/|$)', str(path))
    return match[1] if match else None


def prune_plan(folder, keep):
    """Only consider generated roots; fail closed on disk/registry disagreement."""
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    reg.wait_for_completion()
    reg.scan_paths_synchronous(['/Game'], force_rescan=False)
    options = unreal.AssetRegistryDependencyOptions(
        include_hard_package_references=True, include_soft_package_references=True,
        include_hard_management_references=True, include_soft_management_references=True,
        include_searchable_names=True)
    refs = {}
    packages = set()
    for data in reg.get_assets_by_path(MIRROR, recursive=True, include_only_on_disk_assets=True):
        package = str(data.package_name)
        root = revision(package)
        if root and package not in packages:
            packages.add(package)
            refs.setdefault(root, set()).update(revision(r) or '@outside' for r in reg.get_referencers(package, options) or [])
    for root in refs:
        f = folder/root
        if f.is_symlink() or not f.is_dir():
            refs[root].add('@unverified')
            continue
        for asset in f.rglob('*'):
            if asset.is_symlink() or (asset.is_file() and (
                asset.suffix not in ('.umap', '.uasset') or
                MIRROR+'/'+asset.relative_to(folder).with_suffix('').as_posix() not in packages)):
                refs[f.name].add('@unverified')
    return obsolete_revisions(refs, keep)


KEY = 'ace:mirror-mesh:'


def tags(actor):
    return list(map(str, actor.tags))


def revision_assets(actors):
    return {revision(c.static_mesh.get_path_name()) for a in actors
            for c in a.get_components_by_class(unreal.StaticMeshComponent) if c.static_mesh} - {None}


def import_meshes(folder, api, before, raw, mapping, dest):
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    stem = 'mirror'+folder.name[:12]
    scene_file = folder/(stem+'.glb')
    scene_file.write_bytes(raw)
    source = manager.create_source_data(str(scene_file))
    params = unreal.ImportAssetParameters()
    params.set_editor_property('is_automated', True)
    names = {a.get_name() for a in before}
    try:
        success = manager.import_scene(dest, source, params)
        fresh = [a for a in api.get_all_level_actors() if a.get_name() not in names]
        if not success or not fresh:
            raise RuntimeError('Interchange did not create a scene')
        matched = {}
        for a in fresh:
            m = re.fullmatch(stem+r'_node_(\d+)(?:_\d+)?', a.get_name())
            if m and int(m[1]) in mapping:
                key = mapping[int(m[1])]
                if key in matched:
                    raise RuntimeError('Duplicate Interchange mesh node')
                component = a.get_component_by_class(unreal.StaticMeshComponent)
                if not component or not component.static_mesh:
                    raise RuntimeError(f'No mesh on imported node {m[1]}')
                matched[key] = a
        if set(matched) != set(mapping.values()):
            raise RuntimeError(f'Interchange mapped {len(matched)} of {len(mapping)} mesh nodes')
        rule = unreal.DetachmentRule.KEEP_WORLD
        for a in matched.values():
            if a.get_attach_parent_actor():
                a.detach_from_actor(rule, rule, rule)
        scaffolding = set(fresh) - set(matched.values())
        if scaffolding and not api.destroy_actors(list(scaffolding)):
            raise RuntimeError('Could not remove temporary import hierarchy')
        if not unreal.EditorAssetLibrary.save_directory(dest, False, True):
            raise RuntimeError('Could not save imported mirror assets')
        return matched
    except Exception:
        leftover = [a for a in api.get_all_level_actors() if a.get_name() not in names]
        if leftover:
            api.destroy_actors(leftover)
        raise


def actor_tags(key, row):
    return [OWNER, KEY+key] + (['ace:'+row['stable']] if row['stable'] else []) + (['ace:label:'+row['label']] if row['label'] else [])


def state_path():
    return Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))/'ace-mirror-state.json'


def apply(folder, render=False):
    design = json.loads((folder/'design.json').read_text())
    raw = (folder/'design.glb').read_bytes()
    incoming = Scene(raw)
    extras = incoming.nodes[incoming.roots[0]]['extras']
    if design.get('version') != 1 or extras.get('house') != design.get('house') or extras.get('exportUnits') != 'meters' or not incoming.rows:
        raise ValueError('Design and meter-scale scene do not match')
    api = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if editor.get_editor_world().get_path_name() != WORLD or editor.get_game_world():
        raise RuntimeError('Open DesignStudio/House and stop Play before syncing')
    before = api.get_all_level_actors()
    old = [a for a in before if OWNER in tags(a)]
    if not old:
        root = next((a for a in before if a.get_name() == 'AuxScene'), None)
        imported = set(a for a in before if re.fullmatch(r'design_node_\d+', a.get_name()))
        if root is None or not any(a.get_actor_label() == '900_W_Live_Oak' for a in imported):
            raise RuntimeError('Cannot identify the original Live Oak import safely')
        for a in imported:
            parent = a.get_attach_parent_actor()
            for _ in range(100):
                if parent not in imported:
                    break
                parent = parent.get_attach_parent_actor()
            if parent != root:
                raise RuntimeError('Original imported actor is no longer under AuxScene')
        old = [*imported, root]
    mapped = {}
    for a in old:
        keys = [t[len(KEY):] for t in tags(a) if t.startswith(KEY)]
        if len(keys) == 1 and keys[0] not in mapped:
            mapped[keys[0]] = a
    markers = [t[len(STATE_TAG):] for a in old for t in tags(a) if t.startswith(STATE_TAG)]
    path = state_path()
    try:
        prior = json.loads(path.read_text())
    except (OSError, ValueError):
        prior = {}
    rows = incoming.rows
    rev = digest([design.get('house'), rows])
    verified = (markers == [prior.get('revision')] and prior.get('house') == design['house']
                and len(mapped) == len(old) and set(mapped) == prior.get('rows', {}).keys())
    delta = plan(prior['rows'], rows) if verified else None
    full = delta is None or delta['full']
    replace = set(rows) if full else delta['replace']
    move = set() if full else delta['move']
    retag = set() if full else delta['retag']
    stale = old if full else [mapped[k] for k in delta['remove'] | replace if k in mapped]
    changes = len(replace)+len(move)+len(retag)+len(stale)
    mode = 'full' if full else 'delta' if changes else 'noop'
    live = old
    if changes or markers != [rev]:
        dest = MIRROR + '/R' + folder.name[:20]
        current_assets = revision_assets(old)
        staging = {}
        if replace:
            selection, index = (raw, incoming.keys) if full else incoming.subset(replace)
            staging = import_meshes(folder, api, before, selection, index, dest)
        survivors = {} if full else {k:a for k,a in mapped.items() if k in rows and k not in replace}
        with unreal.ScopedEditorTransaction('Sync Studio mirror') as transaction:
            try:
                for k in move:
                    a = mapped[k]
                    a.modify()
                    loc = a.get_actor_location()
                    diff = [rows[k]['pos'][i] - prior['rows'][k]['pos'][i] for i in range(3)]
                    expected = loc + unreal.Vector(diff[0]*100, diff[2]*100, diff[1]*100)
                    a.set_actor_location(expected, False, True)
                    error = a.get_actor_location()-expected
                    if error.x**2 + error.y**2 + error.z**2 > .05**2:
                        raise RuntimeError('Could not move actor to the requested location')
                actors = {**survivors, **staging}
                if set(actors) != set(rows):
                    raise RuntimeError('Mirror mesh inventory mismatch')
                marker = min(rows)
                for k, actor in actors.items():
                    wanted = actor_tags(k, rows[k]) + ([STATE_TAG+rev] if k == marker else [])
                    if tags(actor) != wanted:
                        actor.modify()
                        actor.tags = wanted
                if stale and not api.destroy_actors(stale):
                    raise RuntimeError('Could not remove superseded mirror actors')
                if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
                    raise RuntimeError('Could not save the mirrored Unreal level')
            except Exception:
                transaction.cancel()
                unreal.EditorLoadingAndSavingUtils.load_map(WORLD.split('.')[0])
                raise
        active = revision_assets(actors.values())
        previous = current_assets if current_assets != active else set(prior.get('previous', []))
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps({'revision':rev, 'house':design['house'], 'rows':rows,
                                   'active':sorted(active), 'previous':sorted(previous)}))
        tmp.replace(path)
        unreal.SystemLibrary.collect_garbage()
        live = list(actors.values())
    verified_ids = {t[4:] for a in live for t in tags(a) if t.startswith('ace:object:')}
    stable = {r['stable'] for r in rows.values() if r['stable']}
    if verified_ids != {s for s in stable if s.startswith('object:')}:
        raise RuntimeError('Placed-object tag readback disagrees with snapshot')
    return {'revision':rev, 'changes':changes, 'mode':mode, 'imported_meshes':len(replace),
            'moved':len(move), 'removed':len(stale), 'actors':len(rows), 'stable_ids':len(stable),
            'verified_ids':sorted(verified_ids) if render else []}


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
