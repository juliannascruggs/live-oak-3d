"""Initialize the empty disposable render project, never an owner project."""
from pathlib import Path
import unreal

assert Path(unreal.Paths.get_project_file_path()).name == 'DesignEaseStill.uproject'
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert levels.new_level('/Game/DesignStudio/House')
for obj in actors.get_all_level_actors():
    if isinstance(obj, (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere, unreal.StaticMeshActor)):
        actors.destroy_actor(obj)
actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(pitch=-39, yaw=-32))
sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500), unreal.Rotator())
sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property('real_time_capture', True)
actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(), unreal.Rotator())
assert levels.save_current_level()
