"""Run inside Unreal Editor (UE 5.5+, Interchange glTF and Python plugins enabled)."""
from pathlib import Path
import json
import unreal


def build():
    path = Path(__file__).resolve().with_name('design.glb')
    if not path.is_file():
        raise RuntimeError(f'Missing GLB beside the script: {path}')
    manifest = json.loads(path.with_name('manifest.json').read_text(encoding='utf-8'))
    target = '/Game/DesignStudio/House'
    editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if unreal.EditorAssetLibrary.does_directory_exist('/Game/DesignStudio'):
        raise RuntimeError('Use a clean project; /Game/DesignStudio already exists.')
    if not editor.new_level(target):
        raise RuntimeError(f'Could not create {target}')
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    source = manager.create_source_data(str(path))
    params = unreal.ImportAssetParameters()
    params.set_editor_property('is_automated', True)
    if not manager.import_scene('/Game/DesignStudio/Assets', source, params):
        raise RuntimeError('Interchange scene import failed. Check that the glTF translator is enabled.')

    def spawn(cls, location, rotation=None):
        actor = actors.spawn_actor_from_class(cls, unreal.Vector(*location), rotation or unreal.Rotator())
        if not actor:
            raise RuntimeError(f'Could not create {cls.__name__}')
        return actor

    # glTF Y-up, -Z forward -> Unreal Z-up, +X forward (centimeters).
    x, y, z = manifest['playerStartFeet']
    spawn(unreal.PlayerStart, (-z*30.48, x*30.48, y*30.48+90))
    spawn(unreal.DirectionalLight, (0, 0, 500), unreal.Rotator(pitch=-39, yaw=-32))
    sky = spawn(unreal.SkyLight, (0, 0, 500))
    sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property('real_time_capture', True)
    spawn(unreal.SkyAtmosphere, (0, 0, 0))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log(f'Design Studio scene imported: {target}. Verify collision and player movement in Play.')


build()
