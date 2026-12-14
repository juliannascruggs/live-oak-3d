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
    try:
        view = actor.get_component_by_class(unreal.SceneCaptureComponent2D)
        view.set_editor_property('capture_every_frame', False)
        view.set_editor_property('capture_on_movement', False)
        view.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        view.set_editor_property('fov_angle', horizontal_fov)
        # Keep exposure adjustments local to the still, not the owner's editor viewport.
        settings = view.get_editor_property('post_process_settings')
        for name, value in {
            'local_exposure_highlight_contrast_scale': 0.70,
            'local_exposure_shadow_contrast_scale': 0.50,
            'auto_exposure_bias': 0.45,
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
        view.capture_scene()
        dest = Path(filename)
        unreal.RenderingLibrary.export_render_target(world, texture, str(dest.parent), dest.name)
    finally:
        actors.destroy_actor(actor)
