"""Render a still without depending on the level editor viewport or focus."""
import unreal
from pathlib import Path


def render(filename, eye, target, horizontal_fov, width, height):
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    if world.get_path_name() != '/Game/DesignStudio/House.House' or editor.get_game_world():
        raise RuntimeError('Open DesignStudio/House and stop Play before rendering')
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    eye, target = unreal.Vector(*eye), unreal.Vector(*target)
    actor = actors.spawn_actor_from_class(unreal.SceneCapture2D, eye, unreal.MathLibrary.find_look_at_rotation(eye, target), transient=True)
    callback = None
    dest = Path(filename)
    try:
        view = actor.get_component_by_class(unreal.SceneCaptureComponent2D)
        view.set_editor_property('capture_every_frame', False)
        view.set_editor_property('capture_on_movement', False)
        view.set_editor_property('always_persist_rendering_state', True)
        view.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        view.set_editor_property('fov_angle', horizontal_fov)
        # Keep exposure adjustments local to the still, not the owner's editor viewport.
        settings = view.get_editor_property('post_process_settings')
        for name, value in {
            'local_exposure_highlight_contrast_scale': 0.62,
            'local_exposure_shadow_contrast_scale': 0.90,
            'auto_exposure_bias': -0.35,
            # Add midtone separation without crushing the shadows or tinting whites.
            'color_contrast_midtones': unreal.Vector4(1.12, 1.12, 1.12, 1.0),
            'color_gain': unreal.Vector4(1.06, 1.015, .94, 1.0),
            'dynamic_global_illumination_method': unreal.DynamicGlobalIlluminationMethod.LUMEN,
            'reflection_method': unreal.ReflectionMethod.LUMEN,
            'lumen_final_gather_quality': 2.0,
            'lumen_reflection_quality': 2.0,
        }.items():
            settings.set_editor_property('override_'+name, True)
            settings.set_editor_property(name, value)
        view.set_editor_property('post_process_settings', settings)
        view.set_editor_property('post_process_blend_weight', 1.0)
        texture = unreal.RenderingLibrary.create_render_target2d(world,width,height,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        view.set_editor_property('texture_target', texture)
        frame = 0

        def finish(_dt):
            nonlocal frame
            frame += 1
            try:
                # A non-realtime level editor does not tick SceneCapture every frame.
                view.capture_scene()
                if frame < 32:
                    return
                tmp = dest.with_name(dest.stem+'.part.png')
                unreal.RenderingLibrary.export_render_target(world, texture, str(tmp.parent), tmp.name)
                tmp.replace(dest)
            except Exception:
                cleanup()
                raise
            cleanup()

        def cleanup():
            unreal.unregister_slate_post_tick_callback(callback)
            actors.destroy_actor(actor)

        callback = unreal.register_slate_post_tick_callback(finish)
    except Exception:
        actors.destroy_actor(actor)
        raise
