"""Run a still in the existing editor. Never import actor scenes or save packages."""
from pathlib import Path
import time
import traceback
import unreal as u

PROJECT = Path('/Users/julianna/AceUnreal/LiveOak/LiveOak.uproject')
WORLD = '/Game/DesignStudio/House.House'


def current_world():
    ed = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world = ed.get_editor_world()
    if (Path(u.Paths.get_project_file_path()).resolve() != PROJECT or not world
            or world.get_path_name() != WORLD or ed.get_game_world()
            or u.EditorLoadingAndSavingUtils.get_dirty_map_packages()):
        return None
    return world


def write_status(root, value):
    tmp = root/'status.tmp'
    tmp.write_text(value)
    tmp.replace(root/'status')


def run(folder, eye, target, fov, width, height):
    root = Path(folder)
    world = current_world()
    if not world:
        return write_status(root, 'busy')
    api = u.get_editor_subsystem(u.EditorActorSubsystem)
    selected = list(api.get_selected_level_actors())
    spawned = []
    prefix = '/Temp/DesignEase_'+root.name
    callback = None
    deadline = time.monotonic() + 120

    def finish_job(state):
        if callback is not None:
            u.unregister_slate_post_tick_callback(callback)
        for actor in reversed(spawned):
            if u.SystemLibrary.is_valid(actor):
                actor.destroy_actor()
        if u.SystemLibrary.is_valid(world) and current_world() == world:
            if list(api.get_selected_level_actors()) != selected:
                api.set_selected_level_actors(selected)
        elif u.SystemLibrary.is_valid(world) and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() == world and u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
            # Do not clear the flag or undo anything: this could be her edit.
            state = 'unsafe'
        elif state == 'ready':
            state = 'busy'
        write_status(root, state)

    try:
        params = u.ImportAssetParameters()
        params.set_editor_property('is_automated', True)
        params.set_editor_property('replace_existing', False)
        pipeline = u.new_object(u.InterchangeGenericAssetsPipeline, name='DesignEase_'+root.name)
        pipeline.common_meshes_properties.set_editor_property('bake_meshes', True)
        pipeline.mesh_pipeline.set_editor_property('combine_static_meshes_behavior', u.InterchangeCombineStaticMeshesBehavior.ALL)
        params.set_editor_property('override_pipelines', [u.SoftObjectPath(pipeline.get_path_name()), u.SoftObjectPath('/Interchange/Pipelines/DefaultGLTFPipeline.DefaultGLTFPipeline')])
        manager = u.InterchangeManager.get_interchange_manager_scripted()
        assets = manager.import_asset(prefix, manager.create_source_data(str(root/'mesh.glb')), params) or []
        meshes = [a for a in assets if isinstance(a, u.StaticMesh)]
        if len(meshes) != 1 or any(not a.get_path_name().startswith(prefix+'/') for a in assets):
            raise RuntimeError('Expected one combined temporary mesh')
        if current_world() != world:
            return finish_job('busy')
        model = api.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), u.Rotator(), transient=True)
        spawned.append(model)
        model.static_mesh_component.set_static_mesh(meshes[0])
        pos, aim = u.Vector(*eye), u.Vector(*target)
        camera = api.spawn_actor_from_class(u.SceneCapture2D, pos, u.MathLibrary.find_look_at_rotation(pos, aim), transient=True)
        spawned.append(camera)
        view = camera.get_component_by_class(u.SceneCaptureComponent2D)
        view.set_editor_property('capture_every_frame', False)
        view.set_editor_property('capture_on_movement', False)
        view.set_editor_property('always_persist_rendering_state', True)
        view.set_editor_property('capture_source', u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        view.set_editor_property('fov_angle', fov)
        view.set_editor_property('primitive_render_mode', u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
        view.show_only_actor_components(model)
        texture = u.RenderingLibrary.create_render_target2d(world, width, height, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        view.set_editor_property('texture_target', texture)
        frame = 0

        def tick(_dt):
            nonlocal frame
            try:
                if time.monotonic() >= deadline or not (root/'mesh.glb').is_file():
                    return finish_job('failed')
                if not u.SystemLibrary.is_valid(camera) or not u.SystemLibrary.is_valid(model) or current_world() != world:
                    return finish_job('busy')
                view.capture_scene()
                frame += 1
                if frame < 32:
                    return
                u.RenderingLibrary.export_render_target(world, texture, folder, 'still.png')
            except Exception:
                u.log_error(traceback.format_exc())
                finish_job('failed')
                return
            finish_job('ready')

        callback = u.register_slate_post_tick_callback(tick)
    except Exception:
        u.log_error(traceback.format_exc())
        finish_job('failed')
